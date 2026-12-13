"""One isolated full paper per preconfigured local backend. No model management."""

from __future__ import annotations

import hashlib
import http.client
import json
import re
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from .. import benchmark_io as io
from .. import native_frontend_eval as native
from .audit import LEVELS, audit, digest, require, rows

SYSTEM = (
    "You are sitting a mathematics examination. Solve the supplied paper independently, "
    "in order. No external resources are available."
)


def grade(text, key):
    """Only grade an explicit AIME-style answer sheet, never grade proofs."""
    require(
        key
        and set(key) == {str(i + 1) for i in range(len(key))}
        and all(type(v) is int and 0 <= v <= 999 for v in key.values()),
        "Invalid answer key",
    )
    sheets = re.findall(r"(?m)^\s*FINAL_ANSWERS\s*:?\s*(\[[^\[\]]*\])\s*$", text)
    try:
        answers = json.loads(sheets[0]) if len(sheets) == 1 else []
    except ValueError:
        answers = []
    if len(answers) != len(key) or any(
        v is not None and (type(v) is not int or not 0 <= v <= 999) for v in answers
    ):
        return {"correct": None, "review_required": True}
    hits = [v == key[str(i + 1)] for i, v in enumerate(answers)]
    return {"correct": sum(hits), "count": len(hits), "hits": hits}


def preflight(url, effort, model, pid):
    endpoint = urlsplit(url)
    require(
        endpoint.scheme == "http"
        and endpoint.hostname == "127.0.0.1"
        and endpoint.port
        and endpoint.netloc == "127.0.0.1:" + str(endpoint.port)
        and not (endpoint.path or endpoint.query or endpoint.fragment),
        "Need a local HTTP origin",
    )
    connection = http.client.HTTPConnection("127.0.0.1", endpoint.port, timeout=5)
    try:
        connection.request("GET", "/status")
        response = connection.getresponse()
        require(response.status == 200, "Backend status unavailable")
        status = json.load(response)
    finally:
        connection.close()
    require(
        status["ready"]
        and status["instance"]["model"] == model
        and status["instance"]["pid"] == pid
        and status["reasoning_effort"] == effort
        and status["capabilities"]["max_context_tokens"] > 0,
        "Wrong local instance, model, effort or context",
    )
    return status["instance"]["id"]


def execute(args, prompt):
    require(args.effort in LEVELS and prompt and not args.model.startswith("-"), "Invalid paper settings")
    client = (args.claude_bin_dir / "claude").absolute()
    client_sha = hashlib.sha256(client.read_bytes()).hexdigest()
    instance = preflight(args.base_url, args.effort, args.model, args.server_pid)
    case = args.output
    case.mkdir(mode=0o700, parents=True, exist_ok=False)
    sid = str(uuid.uuid4())
    io.atomic_text(case / "paper.txt", prompt)
    with tempfile.TemporaryDirectory(prefix="native-paper-") as tmp:
        home, work, config, cache = [Path(tmp).resolve() / n for n in ("home", "exam", "config", "tmp")]
        for folder in (home, work, config, cache):
            folder.mkdir(mode=0o700)
        require(not any((p / ".git").exists() for p in work.parents), "Temporary workspace inside Git")
        argv = [
            str(client),
            "--bare",
            "--setting-sources",
            "",
            "--strict-mcp-config",
            "--tools",
            "",
            "--disallowedTools",
            "*",
            "--no-session-persistence",
            "--session-id",
            sid,
            "--model",
            args.model,
            "--system-prompt",
            SYSTEM,
            "--output-format",
            "stream-json",
            "--verbose",
        ]
        if args.effort == "none":
            argv += ["--settings", '{"alwaysThinkingEnabled":false}']
        else:
            argv += ["--effort", args.effort]
        io.atomic_json(
            case / "launch.json",
            {
                "session_id": sid,
                "argv": ["claude", *argv[1:], "-p"],
                "prompt_sha256": digest(prompt),
                "client": client_sha,
                "instance": instance,
                "effort": args.effort,
            },
        )
        proxy = native.CaptureProxy(args.base_url, case, full_context_output=True)
        recorder = native.telemetry.MacmonRecorder(case)
        endpoint = proxy.start()
        try:
            env = native.clean_environment(config, endpoint, args.model)
            env.update(
                HOME=str(home),
                TMPDIR=str(cache),
                ANTHROPIC_API_KEY="local-benchmark",
                CLAUDE_CODE_DISABLE_AUTO_MEMORY="1",
            )
            env.pop("ANTHROPIC_AUTH_TOKEN", None)
            with (
                (case / "claude.stream.jsonl").open("xb") as stdout,
                (case / "claude.stderr.log").open("xb") as stderr,
            ):
                recorder.start()
                try:
                    recorder.wait_ready()
                    start = time.time()
                    proc = subprocess.Popen(
                        argv + ["-p", prompt],
                        cwd=work,
                        env=env,
                        stdin=subprocess.DEVNULL,
                        stdout=stdout,
                        stderr=stderr,
                        start_new_session=True,
                    )
                    try:
                        code = proc.wait()
                    finally:
                        if proc.poll() is None:
                            native.stop_process_group(proc)
                    io.atomic_json(
                        case / "interval.json",
                        {"start_epoch": start, "end_epoch": time.time(), "exit_code": code},
                    )
                finally:
                    io.atomic_json(case / "power-recorder.json", recorder.stop())
        finally:
            proxy.stop()
        require(code == 0 and not any(work.iterdir()), "Client failed or modified the exam directory")
    terminals = [e for e in rows(case / "claude.stream.jsonl") if e.get("type") == "result"]
    require(len(terminals) == 1, "Inspect missing or extra submissions")
    io.atomic_text(case / "answer.txt", terminals[0]["result"])
    report = audit(case, prompt, args.effort, paper=True, expected_session=sid)
    io.atomic_json(case / "receipt.json", report)
    return report
