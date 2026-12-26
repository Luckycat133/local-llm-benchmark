#!/usr/bin/env python3
"""Explicit-execute sequential driver; owns only the servers it starts.

Default plan performs no network requests, file writes, or process launches.
The caller must first finish existing model work and empty Ollama residency.
Never pauses/resumes/unloads user processes or registers any model.
"""
from __future__ import annotations
import argparse
import contextlib
import hashlib
import json
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import urllib.error

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from dflash_common import acquire_nonblocking_flock
import ollama_dflash_pair as pair

DEFAULT_STREAM_TIMEOUT = 600.0


def safe(value):
    """Retain argv/log evidence without recording the local account's home path."""
    return value.replace(str(Path.home()), "<HOME>")


def guard(args, owned_pid=None):
    if pair.http(args.ollama_url, "/api/ps").get("models"):
        raise ValueError("Ollama still has resident models; driver will not unload them")
    for line in pair.command(["ps", "-axo", "pid=,args="]).splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) < 2:
            continue
        pid, text = parts
        try:
            argv = shlex.split(text)
        except ValueError:
            continue
        if not argv:
            continue
        executable = Path(argv[0]).name
        worker = executable in ("llama-server", "ollama_llama_server") or (executable == "ollama" and "runner" in argv[1:3])
        if worker and int(pid) != owned_pid:
            raise ValueError("Another model worker exists; driver will not touch it")
    if owned_pid is None:
        result = subprocess.run(["lsof", "-t", "-iTCP:" + str(args.port), "-sTCP:LISTEN"], capture_output=True, text=True)
        if result.stdout.strip() or result.returncode not in (0, 1):
            raise ValueError("Dedicated driver port is occupied or cannot be checked")


def server_argv(args, mode):
    argv = [str(args.runtime_binary), "--host", "127.0.0.1", "--port", str(args.port),
            "-m", str(args.main_gguf), "--mmproj", str(args.projector),
            "-c", "262144", "-np", "1", "-b", "2048", "-ub", "2048",
            "-ngl", "999", "-fa", "auto", "--cache-ram", "32768", "--slots",
            "--spec-type", "draft-dflash" if mode == "on" else "none"]
    if mode == "on":
        argv += ["--spec-draft-model", str(args.draft), "--spec-draft-n-max", "5"]
    return argv


class OwnedServer:
    def __init__(self, args, directory, mode):
        guard(args)
        self.args, self.directory, self.mode = args, directory, mode
        self.stop_sampling = threading.Event()
        directory.mkdir()
        argv = server_argv(args, mode)
        pair.atomic(directory / "argv.json", {"argv": [safe(v) for v in argv], "mode": mode, "time": pair.now()})
        self.log_thread = None
        self.resource_thread = None
        self.proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        try:
            pair.atomic(directory / "process.json", {"pid": self.proc.pid, "mode": mode, "started_at": pair.now()})
            def logs():
                stream = self.proc.stdout
                if stream is None:
                    return
                with (directory / "server.log").open("x") as output:
                    try:
                        for line in stream:
                            output.write(safe(line))
                            output.flush()
                    except (ValueError, OSError):
                        pass
            def resources():
                while not self.stop_sampling.is_set():
                    pair.append(directory / "resources.jsonl", pair.resource_snapshot(self.proc.pid))
                    self.stop_sampling.wait(2)
            self.log_thread = threading.Thread(target=logs, daemon=True)
            self.resource_thread = threading.Thread(target=resources, daemon=True)
            self.log_thread.start()
            self.resource_thread.start()
        except BaseException:
            # Constructor failures must not orphan a model we already launched.
            self._shutdown_process_and_streams()
            raise

    def ready(self):
        # Startup polling only; no repeated inference and no load retries.
        deadline = time.monotonic() + self.args.startup_timeout
        base = "http://127.0.0.1:" + str(self.args.port)
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError("Owned server exited during startup")
            try:
                health = pair.http(base, "/health")
                slots = pair.http(base, "/slots")
                if health.get("status") == "ok" and len(slots) == 1 and slots[0].get("is_processing") is False:
                    pair.atomic(self.directory / "ready.json", {"time": pair.now(), "health": health, "slot_idle": True})
                    return
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                pass
            time.sleep(1)
        raise TimeoutError("Owned server startup timed out; no automatic retry")

    def _shutdown_process_and_streams(self):
        if self.proc.poll() is None:
            with contextlib.suppress(ProcessLookupError):
                self.proc.terminate()
            try:
                self.proc.wait(timeout=60)
            except subprocess.TimeoutExpired:
                with contextlib.suppress(ProcessLookupError):
                    self.proc.kill()
                with contextlib.suppress(subprocess.TimeoutExpired):
                    self.proc.wait(timeout=30)
        self.stop_sampling.set()
        if self.resource_thread is not None and self.resource_thread.is_alive():
            self.resource_thread.join(timeout=10)
        if self.proc.stdout is not None:
            with contextlib.suppress(OSError, ValueError):
                self.proc.stdout.close()
        if self.log_thread is not None and self.log_thread.is_alive():
            self.log_thread.join(timeout=10)

    def close(self):
        # Popen retains exact ownership; never look up and signal arbitrary PIDs.
        self._shutdown_process_and_streams()
        pair.atomic(self.directory / "exit.json", {"pid": self.proc.pid, "returncode": self.proc.returncode, "time": pair.now()})


def harness_args(args, run_dir, server, identity, arm):
    return argparse.Namespace(plan=False, resume=(run_dir / "pair").exists(),
        run_dir=run_dir / "pair", arm=arm, base_url="http://127.0.0.1:" + str(args.port),
        ollama_url=args.ollama_url, server_pid=server.proc.pid, model_file=args.main_gguf,
        model_sha256=identity["model_sha256"], draft_file=args.draft,
        draft_sha256=identity["draft_sha256"], template_sha256=args.template_sha256,
        runtime_version=args.runtime_version, prompt_file=args.input_dir / ("pair.%d.prompt.txt" % args.target),
        expected_file=args.input_dir / "pair.expected.txt", seed=20261011,
        output_tokens=512, draft_tokens=5, target_prompt_tokens=args.target)


def warmup(args, run_dir, server, identity, arm):
    hargs = harness_args(args, run_dir, server, identity, arm)
    proof = pair.preflight(hargs)
    mode = server.mode
    body = {"prompt": "<|im_start|>user\nReply exactly WARMUP_READY and nothing else.<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n",
            "stream": True, "temperature": 0, "seed": 20261011, "n_predict": 64,
            "cache_prompt": False, "return_tokens": True, "timings_per_token": True}
    prefix = server.directory / "warmup"
    pair.atomic(prefix.with_suffix(".request.json"), body)
    pair.append(run_dir / "events.jsonl", {"event": "warmup_started", "mode": mode, "server_pid": server.proc.pid, "launch": server.directory.name, "time": pair.now()})
    started = time.monotonic()
    req = urllib.request.Request(hargs.base_url + "/completion", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    response = None
    raw = None
    try:
        response = urllib.request.urlopen(req, timeout=DEFAULT_STREAM_TIMEOUT)
        raw = prefix.with_suffix(".sse").open("xb")
        content, tokens, terminal, ttft = pair.parse_stream(pair.record_stream(response, raw), started)
    finally:
        if raw is not None:
            raw.close()
        if response is not None:
            response.close()
    measured = pair.metrics(terminal)
    passed = content.strip() == "WARMUP_READY" and terminal.get("stop_type") in ("eos", "word") and measured["cached_tokens"] == 0
    result = {"scope": "64-token-cap startup sanity only, excluded from paired results", "passed": passed,
              "mode": mode, "server_pid": server.proc.pid, "launch": server.directory.name,
              "proof": proof, "output": content, "terminal": terminal,
              "tokens": tokens, "ttft_seconds": ttft, "wall_seconds": time.monotonic() - started}
    pair.atomic(prefix.with_suffix(".result.json"), result)
    if not passed:
        raise ValueError("Warmup ended but failed exact canary/cold-cache/natural-stop checks")
    pair.append(run_dir / "events.jsonl", {"event": "warmup_passed", "mode": mode, "server_pid": server.proc.pid, "launch": server.directory.name, "time": pair.now()})


def completed_arms(run_dir):
    result_path = run_dir / "pair" / "results.jsonl"
    rows = []
    if result_path.exists():
        for line in result_path.read_text().splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            try:
                rows.append(json.loads(stripped))
            except json.JSONDecodeError:
                continue
    completed = [r["arm"] for r in rows if r.get("event") == "independently_scored"]
    if completed != list(pair.ARMS[:len(completed)]):
        raise ValueError("Pair history is not the expected OFF ON ON OFF prefix")
    state_path = run_dir / "pair" / "state.json"
    if state_path.exists() and json.loads(state_path.read_text())["status"] not in ("planned", "between_arms", "complete"):
        raise ValueError("Pair request outcome unresolved; refusing automatic retry")
    return completed


def run(args):
    run_dir = args.run_root / ("dflash-pair-driver-%d" % args.target)
    prompt = args.input_dir / ("pair.%d.prompt.txt" % args.target)
    expected = args.input_dir / "pair.expected.txt"
    if not args.execute:
        print(json.dumps({"execute": False, "network_requests": 0, "writes": 0,
            "run_dir": safe(str(run_dir)), "input_prompt": safe(str(prompt)), "expected": safe(str(expected)),
            "order": pair.ARMS, "warmups": "64-token cap once per newly launched process: OFF1, shared ON1/ON2, OFF2; excluded from results",
            "off_argv": [safe(v) for v in server_argv(args, "off")],
            "on_argv": [safe(v) for v in server_argv(args, "on")],
            "lifecycle": "Only driver-owned Popen servers are stopped; no client/Ollama lifecycle actions"}, indent=2))
        return
    if run_dir.exists() and not args.resume:
        raise ValueError("Existing driver run requires --resume")
    if args.resume and not run_dir.exists():
        raise ValueError("Cannot resume a missing driver run")
    guard(args)
    identity = {"model_sha256": pair.sha(args.main_gguf), "draft_sha256": pair.sha(args.draft),
                "projector_sha256": pair.sha(args.projector), "runtime_binary_sha256": pair.sha(args.runtime_binary),
                "prompt_sha256": pair.sha(prompt), "expected_sha256": pair.sha(expected),
                "template_sha256": args.template_sha256, "runtime_version": args.runtime_version,
                "target": args.target, "port": args.port, "ctx": 262144, "batch": 2048, "ubatch": 2048,
                "concurrency": 1, "flash_attention": "auto", "cache_ram_mib": 32768}
    if args.resume:
        if json.loads((run_dir / "config.json").read_text()) != identity:
            raise ValueError("Immutable driver identity/config changed")
        state = json.loads((run_dir / "state.json").read_text())
        if state["status"] not in ("between_arms", "complete", "planned"):
            raise ValueError("Driver outcome unresolved; inspect retained evidence before any retry")
    else:
        run_dir.mkdir(parents=True)
        (run_dir / "launches").mkdir()
        pair.atomic(run_dir / "config.json", identity)
        pair.atomic(run_dir / "state.json", {"status": "planned", "time": pair.now()})
    completed = completed_arms(run_dir)
    if len(completed) == 4:
        print(json.dumps({"status": "already_complete", "scorecard": safe(str(run_dir / "pair" / "scorecard.json"))}))
        return
    server = None
    try:
        for arm in pair.ARMS[len(completed):]:
            mode = arm.split("_")[0]
            guard(args, server.proc.pid if server else None)
            if server is None or server.mode != mode:
                if server is not None:
                    server.close()
                    server = None
                pair.atomic(run_dir / "state.json", {"status": "starting_server", "arm": arm, "time": pair.now()})
                serial = len(list((run_dir / "launches").iterdir())) + 1
                server = OwnedServer(args, run_dir / "launches" / ("%03d-%s" % (serial, mode)), mode)
                server.ready()
            warmup_result = server.directory / "warmup.result.json"
            if not warmup_result.exists():
                pair.atomic(run_dir / "state.json", {"status": "warmup_started", "arm": arm, "time": pair.now()})
                warmup(args, run_dir, server, identity, arm)
            else:
                warmed = json.loads(warmup_result.read_text())
                if not warmed["passed"] or warmed.get("server_pid") != server.proc.pid:
                    raise ValueError("Warmup is failed or belongs to a different process; do not retry automatically")
            guard(args, server.proc.pid)
            pair.atomic(run_dir / "state.json", {"status": "running_arm", "arm": arm, "time": pair.now()})
            pair.run(harness_args(args, run_dir, server, identity, arm))
            pair.append(run_dir / "events.jsonl", {"event": "arm_finished", "arm": arm, "time": pair.now()})
            pair.atomic(run_dir / "state.json", {"status": "complete" if arm == "off_2" else "between_arms", "last_arm": arm, "time": pair.now()})
    except BaseException as exc:
        pair.append(run_dir / "events.jsonl", {"event": "halted", "error_type": type(exc).__name__, "time": pair.now()})
        pair.atomic(run_dir / "state.json", {"status": "needs_reconciliation", "error_type": type(exc).__name__, "time": pair.now()})
        raise
    finally:
        if server is not None:
            server.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("runtime-binary", "main-gguf", "draft", "projector", "run-root", "input-dir"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--template-sha256", required=True)
    parser.add_argument("--runtime-version", default="631109b34")
    parser.add_argument("--target", type=int, choices=(8192, 65536), default=8192)
    parser.add_argument("--port", type=int, default=11438)
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    parser.add_argument("--startup-timeout", type=float, default=600)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute:
        run(args)
        return
    def interrupted(signum, frame):
        raise KeyboardInterrupt("Driver interrupted; only its owned server will be stopped")
    signal.signal(signal.SIGTERM, interrupted)
    worktree_hash = hashlib.sha256(str(SCRIPT_DIR.parents[1].resolve()).encode("utf-8")).hexdigest()[:12]
    lock_path = Path(tempfile.gettempdir()) / f"ollama-dflash-pair-harness-{worktree_hash}.lock"
    with lock_path.open("a") as lock:
        acquire_nonblocking_flock(lock)
        run(args)


if __name__ == "__main__":
    main()
