#!/usr/bin/env python3
"""Clean native Claude Code frontend evaluation with local HTTP evidence capture."""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import http.client
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    from . import benchmark_io as io
    from . import benchmark_telemetry as telemetry
    from .mlx_profile_runner import stop_process_group
except ImportError:
    import benchmark_io as io
    import benchmark_telemetry as telemetry
    from mlx_profile_runner import stop_process_group

ROOT = Path(__file__).resolve().parents[2]
PROJECTS = [
    "01-threejs-ocean",
    "02-product-landing",
    "04-one-take-worlds",
    "05-mechanical-life-museum",
    "06-digital-life-lab",
    "07-droplet-city",
    "08-dreaming-planet",
]
TOOLS = ROOT / "frontend-comparison/scripts/tools"


def clean_environment(config_dir, base_url, model):
    keep = ("PATH", "HOME", "TMPDIR", "LANG", "LC_ALL", "SHELL")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env.update(
        CLAUDE_CONFIG_DIR=str(config_dir),
        ANTHROPIC_BASE_URL=base_url,
        ANTHROPIC_AUTH_TOKEN="local-benchmark",
        ANTHROPIC_MODEL=model,
        ANTHROPIC_DEFAULT_OPUS_MODEL=model,
        ANTHROPIC_DEFAULT_SONNET_MODEL=model,
        ANTHROPIC_DEFAULT_HAIKU_MODEL=model,
        CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
        DISABLE_TELEMETRY="1",
        DISABLE_ERROR_REPORTING="1",
        CLAUDE_CODE_SAFE_MODE="1",
    )
    return env


class CaptureProxy:
    def __init__(self, upstream, root, required_tools=(), full_context_output=False):
        parsed = urllib.parse.urlsplit(upstream)
        if (
            parsed.hostname not in ("127.0.0.1", "localhost", "::1")
            or parsed.scheme != "http"
        ):
            raise ValueError("Only a local HTTP model endpoint is permitted")
        self.parsed, self.root = parsed, root
        self.required_tools = set(required_tools)
        self.full_context_output = full_context_output
        self.core_tools_verified = False
        self.lock = threading.Lock()
        request_numbers = [
            p.name.split(".", 1)[0].removeprefix("request-")
            for p in root.glob("request-*.*")
        ]
        self.counter = max((int(n) for n in request_numbers if n.isdigit()), default=0)
        proxy = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                self.forward()

            def do_POST(self):
                self.forward()

            def forward(self):
                with proxy.lock:
                    proxy.counter += 1
                    index = proxy.counter
                case = f"request-{index:05d}"
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                # Store only this evaluation's request, never authorization headers.
                if body:
                    suffix = "client-request" if proxy.full_context_output else "request"
                    (proxy.root / f"{case}.{suffix}.json").write_bytes(body)
                if self.path.split("?")[0] == "/v1/messages" and proxy.required_tools:
                    payload = json.loads(body)
                    names = {
                        tool["name"]
                        for tool in payload.get("tools", [])
                        if isinstance(tool, dict) and isinstance(tool.get("name"), str)
                    }
                    missing = sorted(proxy.required_tools - names)
                    with proxy.lock:
                        enforced = not proxy.core_tools_verified
                        if not missing:
                            proxy.core_tools_verified = True
                    io.atomic_json(
                        proxy.root / f"{case}.tool-gate.json",
                        {
                            "passed": not missing,
                            "enforced": enforced,
                            "observed_tools": sorted(names),
                            "missing_tools": missing,
                        },
                    )
                    if missing and enforced:
                        self.send_error(
                            422, "Native tool gate failed: " + ", ".join(missing)
                        )
                        self.close_connection = True
                        return
                start = time.time()
                first = None
                terminal = False
                metrics = {}
                timings = {}
                usage = {}
                connection = http.client.HTTPConnection(
                    proxy.parsed.hostname, proxy.parsed.port or 80, timeout=None
                )
                before = None
                try:
                    if self.path.split("?")[0] == "/v1/messages":
                        with (
                            contextlib.suppress(Exception),
                            urllib.request.urlopen(
                                proxy.parsed.geturl().rstrip("/") + "/status", timeout=5
                            ) as status,
                        ):
                            before = json.load(status)
                    if proxy.full_context_output and self.path.split("?")[0] == "/v1/messages":
                        context = (before or {}).get("capabilities", {}).get("max_context_tokens")
                        if type(context) is not int or context <= 0:
                            self.send_error(502, "Full-context output requires the local server's context capability")
                            self.close_connection = True
                            return
                        payload = json.loads(body)
                        original = payload.get("max_tokens")
                        # Splash Messages requires a positive budget and clamps
                        # it to context minus the tokenized prompt. Naming the
                        # actual model window removes the client's smaller cap.
                        payload["max_tokens"] = context
                        body = json.dumps(payload, ensure_ascii=False).encode()
                        (proxy.root / f"{case}.request.json").write_bytes(body)
                        io.atomic_json(proxy.root / f"{case}.output-policy.json", {
                            "policy": "full_remaining_model_context",
                            "client_max_tokens": original,
                            "forwarded_max_tokens": context,
                            "source": "local /status capabilities.max_context_tokens",
                            "backend_clamps_to_remaining_context": True,
                        })
                    headers = {
                        k: v
                        for k, v in self.headers.items()
                        if k.lower()
                        not in (
                            "host",
                            "authorization",
                            "x-api-key",
                            "connection",
                            "transfer-encoding",
                            "content-length",
                        )
                    }
                    headers["Content-Length"] = str(len(body))
                    connection.request(
                        self.command,
                        proxy.parsed.path.rstrip("/") + self.path,
                        body,
                        headers,
                    )
                    response = connection.getresponse()
                    self.send_response(response.status)
                    self.send_header(
                        "Content-Type",
                        response.getheader("Content-Type", "application/json"),
                    )
                    self.send_header("Connection", "close")
                    self.end_headers()
                    stream = "text/event-stream" in response.getheader(
                        "Content-Type", ""
                    )
                    with (proxy.root / f"{case}.response.raw").open("ab") as raw:
                        while True:
                            chunk = (
                                response.readline() if stream else response.read(65536)
                            )
                            if not chunk:
                                break
                            raw.write(chunk)
                            raw.flush()
                            if chunk.startswith(b"data:"):
                                with contextlib.suppress(json.JSONDecodeError):
                                    event = json.loads(chunk[5:])
                                    if (
                                        event.get("type") == "content_block_delta"
                                        and first is None
                                        and any(
                                            event.get("delta", {}).get(k)
                                            for k in (
                                                "text",
                                                "thinking",
                                                "partial_json",
                                            )
                                        )
                                    ):
                                        first = time.time() - start
                                    if event.get("type") == "message_stop":
                                        terminal = True
                                    metrics.update(event.get("metrics") or {})
                                    timings.update(event.get("timings") or {})
                                    usage.update(event.get("usage") or {})
                                    if event.get("type") == "message_start":
                                        usage.update(
                                            event.get("message", {}).get("usage") or {}
                                        )
                            self.wfile.write(chunk)
                            self.wfile.flush()
                    after = None
                    if before is not None:
                        with (
                            contextlib.suppress(Exception),
                            urllib.request.urlopen(
                                proxy.parsed.geturl().rstrip("/") + "/status", timeout=5
                            ) as status,
                        ):
                            after = json.load(status)
                        io.atomic_json(
                            proxy.root / f"{case}.status.json",
                            {"before": before, "after": after},
                        )
                    native = {}
                    if after is not None:
                        for key in (
                            "prefill_input_tokens",
                            "prefill_wall_ms",
                            "decode_output_tokens",
                            "decode_wall_ms",
                            "decode_cycle_ms",
                            "drafted_tokens",
                            "accepted_draft_tokens",
                        ):
                            a, b = (
                                before.get("metrics", {}).get(key),
                                after.get("metrics", {}).get(key),
                            )
                            if isinstance(a, (int, float)) and isinstance(
                                b, (int, float)
                            ):
                                native[key] = b - a
                        for phase, count_key in [
                            ("prefill", "prefill_input_tokens"),
                            ("decode", "decode_output_tokens"),
                        ]:
                            ms = native.get(phase + "_wall_ms", 0)
                            if ms > 0:
                                native[phase + "_tok_s"] = (
                                    native.get(count_key, 0) * 1000 / ms
                                )
                    io.append_jsonl(
                        proxy.root / "requests.jsonl",
                        {
                            "request_id": case,
                            "path": self.path,
                            "http_status": response.status,
                            "start_epoch": start,
                            "end_epoch": time.time(),
                            "ttft_seconds": first,
                            "terminal": terminal if stream else response.status == 200,
                            "metrics": metrics,
                            "timings": timings,
                            "usage": usage,
                            "native_counter_delta": native,
                        },
                    )
                except Exception as exc:  # noqa: BLE001 - preserve request/render failure evidence at the process boundary
                    io.append_jsonl(
                        proxy.root / "requests.jsonl",
                        {
                            "request_id": case,
                            "error": f"{type(exc).__name__}: {exc}",
                            "terminal": False,
                        },
                    )
                finally:
                    connection.close()
                    self.close_connection = True

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def start(self):
        self.thread.start()
        return f"http://127.0.0.1:{self.server.server_port}"

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(5)


def command(argv, cwd, log, env=None):
    with log.open("wb") as output:
        return subprocess.run(
            argv, cwd=cwd, stdout=output, stderr=subprocess.STDOUT, env=env, check=False
        ).returncode


def cleanup_preview_processes(workspace, artifacts):
    """Stop Vite children retained by a completed native case, only in its CWD."""
    records = []
    try:
        listing = subprocess.run(
            ["ps", "-axo", "pid=,args="], capture_output=True, text=True, check=False
        )
        for line in listing.stdout.splitlines():
            if "vite" not in line.lower():
                continue
            fields = line.strip().split(maxsplit=1)
            if len(fields) != 2 or not fields[0].isdigit():
                continue
            pid = int(fields[0])
            identity_args = ["ps", "-p", str(pid), "-o", "pid=,lstart=,comm="]
            identity = subprocess.run(
                identity_args, capture_output=True, text=True, check=False
            ).stdout.strip()
            paths = subprocess.run(
                ["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"],
                capture_output=True,
                text=True,
                check=False,
            )
            cwd = next(
                (row[1:] for row in paths.stdout.splitlines() if row.startswith("n")),
                None,
            )
            if not identity or not cwd or Path(cwd).resolve() != workspace.resolve():
                continue
            current = subprocess.run(
                identity_args, capture_output=True, text=True, check=False
            ).stdout.strip()
            if current != identity:
                continue
            try:
                os.kill(pid, signal.SIGTERM)
                records.append(
                    {
                        "pid": pid,
                        "identity": identity,
                        "action": "SIGTERM",
                        "ownership": "completed isolated case CWD and Vite command",
                    }
                )
            except ProcessLookupError:
                pass
    except OSError as exc:
        records.append({"action": "cleanup_unavailable", "error": type(exc).__name__})
    io.atomic_json(artifacts / "preview-cleanup.json", records)
    return records


def capture_browser(workspace, artifacts, port):
    from playwright.sync_api import sync_playwright

    log = (artifacts / "preview.log").open("ab")
    preview = subprocess.Popen(
        [
            "npm",
            "run",
            "preview",
            "--",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--strictPort",
        ],
        cwd=workspace,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    try:
        ready = False
        for _ in range(100):
            if preview.poll() is not None:
                raise RuntimeError("Preview exited before readiness")
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}", timeout=1):
                    ready = True
                break
            except OSError:
                time.sleep(0.1)
        if not ready:
            raise RuntimeError("Preview did not become ready")
        errors = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chromium", headless=True)
            io.atomic_json(
                artifacts / "browser-runtime.json",
                {
                    "channel": "chromium",
                    "headless": True,
                    "version": browser.version,
                    "note": "Full Chromium new headless mode; actual canvas renderer recorded separately",
                },
            )
            try:
                for name, width, height in [
                    ("desktop", 1440, 900),
                    ("mobile", 390, 844),
                ]:
                    page = browser.new_page(viewport={"width": width, "height": height})
                    page.on("pageerror", lambda err: errors.append("ERROR " + str(err)))
                    page.on(
                        "console",
                        lambda msg: (
                            errors.append("ERROR " + msg.text)
                            if msg.type == "error"
                            else None
                        ),
                    )
                    page.goto(f"http://127.0.0.1:{port}", wait_until="networkidle")
                    page.wait_for_timeout(1500)
                    page.screenshot(
                        path=str(artifacts / f"{name}-{width}x{height}.png")
                    )
                    facts = page.evaluate(
                        """() => ({title:document.title,viewport:{width:innerWidth,height:innerHeight},canvasRects:[...document.querySelectorAll('canvas')].map(x=>{const r=x.getBoundingClientRect();return {left:r.left,top:r.top,right:r.right,bottom:r.bottom}}),buttons:[...document.querySelectorAll('button')].map(x=>x.innerText),text:document.body.innerText.slice(0,12000)})"""
                    )
                    facts["webgl_renderers"] = (
                        page.evaluate("""() => [...document.querySelectorAll('canvas')].map(canvas => {
                        const gl = canvas.getContext('webgl2') || canvas.getContext('webgl');
                        if (!gl) return {webgl:false};
                        const ext = gl.getExtension('WEBGL_debug_renderer_info');
                        return {webgl:true, vendor:gl.getParameter(ext ? ext.UNMASKED_VENDOR_WEBGL : gl.VENDOR), renderer:gl.getParameter(ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER)};
                    })""")
                    )
                    io.atomic_json(artifacts / f"{name}-page-facts.json", facts)
                    page.evaluate(
                        "scrollTo(0,(document.documentElement.scrollHeight-innerHeight)/2)"
                    )
                    page.wait_for_timeout(500)
                    page.screenshot(path=str(artifacts / f"{name}-mid-scroll.png"))
                    if name == "desktop":
                        page.evaluate(
                            "scrollTo(0,document.documentElement.scrollHeight)"
                        )
                        page.wait_for_timeout(500)
                        page.screenshot(path=str(artifacts / "desktop-end-scroll.png"))
                    page.close()
            finally:
                browser.close()
        io.atomic_text(artifacts / "console.txt", "\n".join(errors) or "0 errors\n")
    finally:
        stop_process_group(preview)
        log.close()


def resolve_seed_dir(task, seed_root, project):
    """Return the initial source directory copied into the isolated workspace."""
    if seed_root is None:
        return task / "starter"
    base = Path(seed_root).expanduser().resolve()
    exported = base / project / "源码"
    if exported.is_dir():
        return exported
    direct = base / project
    if direct.is_dir():
        return direct
    raise FileNotFoundError(f"Seed directory not found for {project} under {base}")


def build_project_prompt(task, feedback_root, project):
    """Return the original task prompt, optionally augmented with Round 1 review feedback."""
    prompt = (task / "prompt.txt").read_text().strip()
    if feedback_root is None:
        return prompt
    base = Path(feedback_root).expanduser().resolve()
    review_json = base / project / "独立验收.json"
    feedback_txt = base / project / "feedback.txt"
    if review_json.is_file():
        review = io.read_json(review_json)
        observations = "\n".join(
            f"- {item}" for item in review.get("observations", []) if str(item).strip()
        )
        interactions = "\n".join(
            f"- {item}" for item in review.get("interactions", []) if str(item).strip()
        )
        status = review.get("acceptance_status") or "部分"
        return (
            f"这是基于第 1 轮成品源码的第 2 轮迭代。\n\n"
            f"原任务要求：{prompt}\n\n"
            f"当前工作区已包含第 1 轮实现的完整代码。第 1 轮独立渲染与交互验收评级为「{status}」，具体观察结论如下：\n"
            f"{observations}\n\n"
            f"第 1 轮实测交互记录：\n{interactions}\n\n"
            f"请先阅读现有代码并实际运行检查，保留已正常运行的功能与交互，针对上述未满足或薄弱之处完成第 2 轮迭代优化，并确保 `npm run build` 通过、桌面端与移动端页面无报错且效果完整。"
        )
    if feedback_txt.is_file():
        extra = feedback_txt.read_text().strip()
        return f"原任务要求：{prompt}\n\n第 2 轮迭代要求：\n{extra}"
    raise FileNotFoundError(f"Feedback file not found for {project} under {base}")


def _run_project(
    run,
    project,
    model,
    base,
    server_pid,
    claude,
    workspace_root,
    seed_root=None,
    feedback_root=None,
    full_context_output=False,
):
    task = ROOT / "frontend-comparison" / project
    seed_dir = resolve_seed_dir(task, seed_root, project)
    evidence = run / "cases" / project
    workspace = workspace_root / run.name / project
    recovering = (evidence / "launch.json").exists()
    evidence.mkdir(parents=True, exist_ok=True)
    if not recovering:
        if workspace.exists():
            raise ValueError("Unowned existing workspace")
        shutil.copytree(
            seed_dir,
            workspace,
            ignore=shutil.ignore_patterns(
                "node_modules",
                "dist",
                ".git",
                "TASK.md",
                "CLAUDE.md",
                ".claude",
                ".agents",
                ".codex",
            ),
        )
        before = {
            str(p.relative_to(workspace)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in workspace.rglob("*")
            if p.is_file()
        }
        io.atomic_json(evidence / "starter-manifest.json", before)
    git_check = subprocess.run(
        ["git", "-C", str(workspace), "rev-parse", "--is-inside-work-tree"],
        capture_output=True,
        check=False,
    )
    io.atomic_json(
        evidence / "workspace-isolation.json",
        {
            "outside_git": git_check.returncode != 0,
            "workspace": str(workspace),
        },
    )
    if git_check.returncode == 0:
        raise RuntimeError("Native workspace must be outside every Git checkout")
    links = run / "workspaces"
    links.mkdir(exist_ok=True)
    if not (links / project).exists():
        (links / project).symlink_to(workspace, target_is_directory=True)
    prompt = build_project_prompt(task, feedback_root, project)
    io.atomic_text(evidence / "prompt.txt", prompt + "\n")
    install = (
        0
        if recovering
        else command(
            ["npm", "ci", "--no-audit", "--no-fund"], workspace, evidence / "npm-ci.log"
        )
    )
    if install:
        raise RuntimeError(f"npm ci exited {install}")
    config = evidence / "claude-config"
    config.mkdir(exist_ok=True)
    io.atomic_json(evidence / "empty-mcp.json", {"mcpServers": {}})
    session = (
        io.read_json(evidence / "launch.json")["session_id"]
        if recovering
        else str(uuid.uuid4())
    )
    proxy = CaptureProxy(
        base, evidence, required_tools=("Bash", "Read", "Write", "Edit", "Glob", "Grep"),
        full_context_output=full_context_output,
    )
    endpoint = proxy.start()
    env = clean_environment(config, endpoint, model)
    tools = "Bash,Read,Write,Edit,Glob,Grep"
    argv = [
        claude,
        "--safe-mode",
        "--setting-sources",
        "",
        "--strict-mcp-config",
        "--mcp-config",
        str(evidence / "empty-mcp.json"),
        "--model",
        model,
        "--effort",
        "max",
        "--tools",
        tools,
        "--allowedTools",
        tools,
        "--permission-mode",
        "bypassPermissions",
        "--resume" if recovering else "--session-id",
        session,
        "--output-format",
        "stream-json",
        "--include-partial-messages",
        "--verbose",
        "--system-prompt-snapshot",
        "on",
        "-p",
        prompt,
    ]
    launch = {
        "argv": argv,
        "session_id": session,
        "cwd": str(workspace),
        "environment_keys": sorted(env),
        "native_system_prompt": True,
    }
    if recovering:
        io.append_jsonl(evidence / "resume-launches.jsonl", launch)
    else:
        io.atomic_json(evidence / "launch.json", launch)
    agent = None
    sampler = None
    agent_sampler = None
    start = time.time()
    try:
        with (
            (evidence / "claude.stream.jsonl").open("ab") as output,
            (evidence / "claude.stderr.log").open("ab") as error,
        ):
            agent = subprocess.Popen(
                argv,
                cwd=workspace,
                env=env,
                stdout=output,
                stderr=error,
                start_new_session=True,
            )
            sampler = telemetry.ResourceSampler(
                evidence / "resources.jsonl",
                server_pid or os.getpid(),
                5,
                90,
                lambda: stop_process_group(agent),
            ).start()
            agent_sampler = telemetry.ResourceSampler(
                evidence / "agent-resources.jsonl",
                agent.pid,
                5,
                90,
                lambda: stop_process_group(agent),
            ).start()
            code = agent.wait()
    finally:
        stop_process_group(agent)
        end = time.time()
        resources = sampler.stop() if sampler else None
        agent_resources = agent_sampler.stop() if agent_sampler else None
        proxy.stop()
        cleanup_preview_processes(workspace, evidence)
        io.append_jsonl(
            evidence / "agent-intervals.jsonl",
            {
                "start_epoch": start,
                "end_epoch": end,
                "wall_seconds": end - start,
                "exit_code": agent.returncode if agent is not None else None,
            },
        )
    io.atomic_text(evidence / "agent.exit-code", str(code) + "\n")
    inits = []
    for line in (
        (evidence / "claude.stream.jsonl").read_text(errors="replace").splitlines()
    ):
        with contextlib.suppress(json.JSONDecodeError):
            row = json.loads(line)
            if row.get("type") == "system" and row.get("subtype") == "init":
                inits.append(row)
    isolation = {
        "safe_mode_requested": True,
        "private_config_directory": str(config),
        "requested_tools": tools.split(","),
        "initializations": [
            {
                k: row.get(k)
                for k in (
                    "model",
                    "tools",
                    "mcp_servers",
                    "plugins",
                    "skills",
                    "agents",
                    "claude_code_version",
                    "permissionMode",
                )
            }
            for row in inits
        ],
        "no_mcp_servers": bool(inits)
        and all(not row.get("mcp_servers") for row in inits),
        "no_custom_plugins": bool(inits)
        and all(
            all(
                isinstance(plugin, dict)
                and plugin.get("path") == "builtin"
                and str(plugin.get("source", "")).endswith("@builtin")
                for plugin in row.get("plugins", [])
            )
            for row in inits
        ),
        "custom_skills_disabled_by_safe_mode": True,
        "native_bundled_skill_catalog_retained": [row.get("skills") for row in inits],
        "skill_isolation_evidence": "Native --safe-mode contract, private config directory and empty setting sources; bundled native catalogs remain enabled",
        "explicit_isolation_fields": bool(inits)
        and all(
            all(key in row for key in ("mcp_servers", "plugins", "skills"))
            for row in inits
        ),
    }
    isolation["passed"] = all(
        isolation[k]
        for k in (
            "no_mcp_servers",
            "no_custom_plugins",
            "custom_skills_disabled_by_safe_mode",
            "explicit_isolation_fields",
        )
    )
    io.atomic_json(evidence / "native-isolation.json", isolation)
    valid = command(
        [
            sys.executable,
            str(TOOLS / "validate_agent_run.py"),
            "--stream",
            str(evidence / "claude.stream.jsonl"),
            "--starter",
            str(seed_dir),
            "--workspace",
            str(workspace),
            "--model",
            model,
            "--output",
            str(evidence / "agent-validation.json"),
        ],
        ROOT,
        evidence / "validation.log",
    )
    build = command(["npm", "run", "build"], workspace, evidence / "build.log")
    io.atomic_text(evidence / "build.exit-code", str(build) + "\n")
    render_start = time.time()
    if build == 0:
        try:
            capture_browser(workspace, evidence, 14173)
        except Exception as exc:  # noqa: BLE001 - preserve request/render failure evidence at the process boundary
            io.atomic_text(
                evidence / "render-error.txt", f"{type(exc).__name__}: {exc}"
            )
    command(
        [
            sys.executable,
            str(TOOLS / "evaluate_submission.py"),
            "--workspace",
            str(workspace),
            "--artifacts",
            str(evidence),
            "--rubric",
            str(task / "rubric.json"),
        ],
        ROOT,
        evidence / "scoring.log",
    )
    result = {
        "event": "project_end",
        "project": project,
        "session_id": session,
        "agent_exit_code": code,
        "agent_valid": valid == 0,
        "native_isolation_passed": isolation["passed"],
        "build_exit_code": build,
        "start_epoch": start,
        "end_epoch": end,
        "wall_seconds": end - start,
        "resources": resources,
        "agent_resources": agent_resources,
        "scorecard": io.read_json(evidence / "scorecard.json"),
        "render_start_epoch": render_start,
        "render_end_epoch": time.time(),
        "workspace": str(workspace),
        "evidence": str(evidence),
    }
    io.atomic_json(evidence / "summary.json", result)
    return result


def run_project(
    run,
    project,
    model,
    base,
    server_pid,
    claude,
    workspace_root,
    seed_root=None,
    feedback_root=None,
    full_context_output=False,
):
    evidence = run / "cases" / project
    evidence.mkdir(parents=True, exist_ok=True)
    recorder = telemetry.MacmonRecorder(evidence)
    pipeline_start = time.time()
    recorder.start()
    result = None
    try:
        recorder.wait_ready()
        result = _run_project(
            run,
            project,
            model,
            base,
            server_pid,
            claude,
            workspace_root,
            seed_root=seed_root,
            feedback_root=feedback_root,
            full_context_output=full_context_output,
        )
    finally:
        pipeline_end = time.time()
        power_state = recorder.stop()
        io.atomic_json(evidence / "power-recorder.json", power_state)
        io.append_jsonl(
            evidence / "pipeline-intervals.jsonl",
            {
                "start_epoch": pipeline_start,
                "end_epoch": pipeline_end,
                "completed": result is not None,
                "power_recorder": power_state,
            },
        )
    samples = telemetry.read_mactop_samples(recorder.raw_path)
    result.update(
        power_recorder=power_state,
        power=telemetry.power_summary(
            samples, result["start_epoch"], result["end_epoch"]
        ),
        pipeline_start_epoch=pipeline_start,
        pipeline_end_epoch=pipeline_end,
        pipeline_power=telemetry.power_summary(samples, pipeline_start, pipeline_end),
        render_power=telemetry.power_summary(
            samples, result["render_start_epoch"], result["render_end_epoch"]
        ),
    )
    agent_intervals = io.read_jsonl(evidence / "agent-intervals.jsonl")
    pipeline_intervals = io.read_jsonl(evidence / "pipeline-intervals.jsonl")
    result["agent_intervals"] = agent_intervals
    result["pipeline_intervals"] = pipeline_intervals
    result["latest_attempt_wall_seconds"] = result["wall_seconds"]
    result["wall_seconds"] = sum(x["wall_seconds"] for x in agent_intervals)

    def interval_power(interval):
        return telemetry.power_summary(
            samples, interval["start_epoch"], interval["end_epoch"]
        ) or {
            "wall_seconds": interval["end_epoch"] - interval["start_epoch"],
            "coverage_seconds": 0,
            "sample_count": 0,
            "error": "No power samples for this attempt",
        }

    result["power"] = telemetry.combine_power_intervals(
        [interval_power(x) for x in agent_intervals]
    )
    result["pipeline_power"] = telemetry.combine_power_intervals(
        [interval_power(x) for x in pipeline_intervals]
    )
    io.atomic_json(evidence / "summary.json", result)
    return result


def client_path(directory=None):
    # A pinned directory must never fall back to a different PATH entry.
    path = shutil.which("claude", path=str(directory.absolute()) if directory else None)
    if not path:
        raise RuntimeError("Claude Code not installed in the selected location")
    return path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-id", required=True)
    p.add_argument("--base-url", required=True)
    p.add_argument("--claude-bin-dir", type=Path, help="Use only the native client in this directory")
    p.add_argument("--model", required=True)
    p.add_argument("--server-pid", type=int)
    p.add_argument(
        "--workspace-root",
        type=Path,
        default=Path.home() / ".cache/local-llm-benchmark/native-evals",
    )
    p.add_argument("--projects", nargs="+", default=PROJECTS)
    p.add_argument("--seed-root", type=Path)
    p.add_argument("--feedback-root", type=Path)
    p.add_argument("--full-context-output", action="store_true",
                   help="Replace the native Messages output cap with the local server's full remaining model context")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--plan", action="store_true")
    args = p.parse_args()
    if (
        args.run_id in ("", ".", "..")
        or Path(args.run_id).name != args.run_id
        or any(x not in PROJECTS for x in args.projects)
        or len(set(args.projects)) != len(args.projects)
    ):
        p.error("Invalid run ID or projects")
    config = {
        "model": args.model,
        "base_url": args.base_url,
        "projects": args.projects,
        "native_safe_mode": True,
        "effort": "max",
        "workspace_root": str(args.workspace_root.expanduser().resolve()),
    }
    if args.seed_root is not None:
        config["seed_root"] = str(args.seed_root.expanduser().resolve())
    if args.feedback_root is not None:
        config["feedback_root"] = str(args.feedback_root.expanduser().resolve())
    if args.full_context_output:
        config["output_policy"] = "full_remaining_model_context"
    if args.claude_bin_dir:
        config["claude_bin_dir"] = str(args.claude_bin_dir.expanduser().absolute())
    if args.plan:
        print(json.dumps(config, indent=2))
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Run with the evaluation virtualenv Python (preserve its symlink path); Playwright is required before generation"
        ) from exc
    with sync_playwright() as pw:
        if not Path(pw.chromium.executable_path).is_file():
            raise RuntimeError(
                "Install the evaluation environment's Chromium before generation: python -m playwright install chromium"
            )
    claude = client_path(args.claude_bin_dir.expanduser() if args.claude_bin_dir else None)
    run = ROOT / "runs" / args.run_id
    snapshot = run / "config.json"
    if snapshot.exists():
        if not args.resume or io.read_json(snapshot) != config:
            raise ValueError("Existing run requires --resume with identical config")
    elif args.resume:
        raise ValueError("Cannot resume nonexistent run")
    run.mkdir(parents=True, exist_ok=True)
    if not snapshot.exists():
        io.atomic_json(snapshot, config)
    previous = (
        io.read_jsonl(run / "results.jsonl") if (run / "results.jsonl").exists() else []
    )
    done = {r["project"] for r in previous if r.get("event") == "project_end"}
    for project in args.projects:
        if project in done:
            continue
        io.atomic_json(
            run / "state.json",
            {"status": "running", "project": project, "pid": os.getpid()},
        )
        try:
            result = run_project(
                run,
                project,
                args.model,
                args.base_url,
                args.server_pid,
                claude,
                args.workspace_root.expanduser().resolve(),
                seed_root=args.seed_root,
                feedback_root=args.feedback_root,
                full_context_output=args.full_context_output,
            )
            io.append_jsonl(run / "results.jsonl", result)
            print(json.dumps(result, ensure_ascii=False), flush=True)
        except BaseException as exc:
            io.atomic_json(
                run / "state.json",
                {
                    "status": "interrupted"
                    if isinstance(exc, KeyboardInterrupt)
                    else "failed",
                    "project": project,
                    "error": f"{type(exc).__name__}: {exc}",
                },
            )
            raise
    io.atomic_json(
        run / "state.json",
        {
            "status": "completed_pending_visual_and_interaction_review",
            "projects": args.projects,
        },
    )


if __name__ == "__main__":
    main()
