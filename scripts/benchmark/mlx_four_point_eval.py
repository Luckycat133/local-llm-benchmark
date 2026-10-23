#!/usr/bin/env python3
"""Resume-safe four-point MLX context and decode-decay benchmark.

The MLX OpenAI-compatible server does not expose its internal prefill duration.
This runner therefore records TTFT and an explicitly named client-side prefill
proxy, while deriving decode throughput and 256-token rolling windows from the
stream. Actual token counts come from the server's terminal usage event.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import gzip
import hashlib
import http.client
import json
import os
import platform
import re
import signal
import socket
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "configs" / "qwen38_mlx_8bit_four_point.json"
RUNS_DIR = ROOT / "runs"
CONTROL_DIR = RUNS_DIR / "_qwen38-mlx-four-point"
FILLER_WORDS = (
    "system config analysis module process implementation runtime interface "
    "protocol benchmark validation review deployment optimization compilation "
    "debugging monitoring logging tracing routing balancing scaling distribution "
    "scheduler storage transaction request response worker queue service database "
    "network memory context token cache inference output input security migration"
).split()


class SuiteError(RuntimeError):
    pass


class Interrupted(SuiteError):
    pass


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def read_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)


def append_jsonl(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def stable_hash(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def write_gzip(path: Path, text: str) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = text.encode()
    with gzip.open(path, "wb", compresslevel=6) as handle:
        handle.write(payload)
    return {
        "path": str(path),
        "sha256": hashlib.sha256(payload).hexdigest(),
        "bytes": len(payload),
        "compressed_bytes": path.stat().st_size,
    }


def command(command: list[str], timeout: int = 30) -> dict[str, Any]:
    try:
        result = subprocess.run(command, text=True, capture_output=True, timeout=timeout, check=False)
        return {
            "command": command,
            "returncode": result.returncode,
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
        }
    except Exception as exc:
        return {"command": command, "error": f"{type(exc).__name__}: {exc}"}


def parse_swap_gib() -> float | None:
    result = command(["sysctl", "vm.swapusage"])
    match = re.search(r"used\s*=\s*([0-9.]+)([MG])", result.get("stdout", ""))
    if not match:
        return None
    value = float(match.group(1))
    return value if match.group(2) == "G" else value / 1024


def memory_free_percent() -> float | None:
    result = command(["memory_pressure", "-Q"], timeout=15)
    match = re.search(r"free percentage:\s*([0-9.]+)%", result.get("stdout", ""))
    return float(match.group(1)) if match else None


def pressure_level() -> int | None:
    result = command(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"])
    try:
        return int(result.get("stdout", ""))
    except ValueError:
        return None


def rss_gib(pid: int) -> float | None:
    result = command(["ps", "-p", str(pid), "-o", "rss="])
    try:
        return int(result.get("stdout", "")) / 1024**2
    except ValueError:
        return None


def system_sample(server_pid: int) -> dict[str, Any]:
    return {
        "timestamp": utc_now(),
        "server_pid": server_pid,
        "server_rss_gib": rss_gib(server_pid),
        "swap_used_gib": parse_swap_gib(),
        "memory_free_percent": memory_free_percent(),
        "memory_pressure_level": pressure_level(),
    }


class ResourceSampler:
    def __init__(self, path: Path, server_pid: int, interval: int, grace: int, abort: Any):
        self.path = path
        self.server_pid = server_pid
        self.interval = max(5, interval)
        self.grace = grace
        self.abort = abort
        self.stop_event = threading.Event()
        self.safety_event = threading.Event()
        self.reason: str | None = None
        self.samples: list[dict[str, Any]] = []
        self.thread: threading.Thread | None = None
        self.critical_since: float | None = None

    def start(self) -> "ResourceSampler":
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        return self

    def _run(self) -> None:
        while not self.stop_event.is_set():
            sample = system_sample(self.server_pid)
            self.samples.append(sample)
            append_jsonl(self.path, sample)
            level = sample.get("memory_pressure_level")
            if level is not None and level >= 4:
                self.critical_since = self.critical_since or time.monotonic()
                if time.monotonic() - self.critical_since >= self.grace:
                    self.reason = f"memory pressure remained critical for {self.grace}s"
                    self.safety_event.set()
                    self.abort()
                    return
            else:
                self.critical_since = None
            self.stop_event.wait(self.interval)

    def stop(self) -> dict[str, Any]:
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=15)
        sample = system_sample(self.server_pid)
        self.samples.append(sample)
        append_jsonl(self.path, sample)
        values = lambda key: [x[key] for x in self.samples if x.get(key) is not None]
        return {
            "sample_count": len(self.samples),
            "server_rss_peak_gib": max(values("server_rss_gib"), default=None),
            "swap_start_gib": values("swap_used_gib")[0] if values("swap_used_gib") else None,
            "swap_peak_gib": max(values("swap_used_gib"), default=None),
            "memory_free_min_percent": min(values("memory_free_percent"), default=None),
            "pressure_peak": max(values("memory_pressure_level"), default=None),
            "safety_reason": self.reason,
        }


class MactopRecorder:
    def __init__(self, run_dir: Path):
        self.path = run_dir / "raw" / "mactop.json"
        self.error_path = run_dir / "raw" / "mactop.stderr.log"
        self.state_dir = run_dir / "raw" / "mactop-state"
        self.process: subprocess.Popen[Any] | None = None
        self.stdout: Any = None
        self.stderr: Any = None

    def start(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        executable = command(["sh", "-lc", "command -v mactop"]).get("stdout")
        if not executable:
            return
        environment = os.environ.copy()
        environment["XDG_STATE_HOME"] = str(self.state_dir)
        self.stdout = self.path.open("ab")
        self.stderr = self.error_path.open("ab")
        self.process = subprocess.Popen(
            [executable, "--headless", "--format", "json", "--count", "0", "-i", "1000"],
            stdout=self.stdout,
            stderr=self.stderr,
            env=environment,
        )

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.send_signal(signal.SIGINT)
            with contextlib.suppress(subprocess.TimeoutExpired):
                self.process.wait(timeout=20)
            if self.process.poll() is None:
                self.process.terminate()
        if self.stdout:
            self.stdout.close()
        if self.stderr:
            self.stderr.close()


class MLXClient:
    def __init__(self, host: str, port: int, timeout: int):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.lock = threading.Lock()
        self.connection: http.client.HTTPConnection | None = None
        self.response_socket: socket.socket | None = None

    def abort(self) -> None:
        with self.lock:
            connection = self.connection
            active_socket = self.response_socket or (connection.sock if connection else None)
        if connection:
            if active_socket is not None:
                with contextlib.suppress(OSError):
                    active_socket.shutdown(socket.SHUT_RDWR)
            with contextlib.suppress(Exception):
                connection.close()

    def models(self) -> dict[str, Any]:
        connection = http.client.HTTPConnection(self.host, self.port, timeout=10)
        try:
            connection.request("GET", "/v1/models")
            response = connection.getresponse()
            payload = response.read()
            if response.status >= 400:
                raise SuiteError(f"models endpoint returned HTTP {response.status}: {payload[:300]!r}")
            return json.loads(payload)
        finally:
            connection.close()

    def health(self) -> dict[str, Any]:
        connection = http.client.HTTPConnection(self.host, self.port, timeout=10)
        try:
            connection.request("GET", "/health")
            response = connection.getresponse()
            payload = response.read()
            if response.status >= 400:
                raise SuiteError(f"health endpoint returned HTTP {response.status}: {payload[:300]!r}")
            return json.loads(payload)
        finally:
            connection.close()

    def stream(
        self,
        body: dict[str, Any],
        sampler: ResourceSampler,
        stall_timeout_seconds: int = 300,
    ) -> dict[str, Any]:
        connection = http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)
        with self.lock:
            self.connection = connection
        started = time.monotonic()
        first_token_elapsed: float | None = None
        token_times: list[float] = []
        content: list[str] = []
        reasoning: list[str] = []
        usage: dict[str, Any] = {}
        finish_reason: str | None = None
        prefill_progress: list[dict[str, Any]] = []
        last_progress_count = -1
        last_progress_at = started
        watchdog_stop = threading.Event()
        watchdog_reason: list[str] = []
        watchdog_thread: threading.Thread | None = None
        try:
            connection.request(
                "POST",
                "/v1/chat/completions",
                body=json.dumps(body).encode(),
                headers={"Content-Type": "application/json"},
            )
            response = connection.getresponse()
            response_socket = connection.sock
            if response_socket is None:
                with contextlib.suppress(AttributeError):
                    response_socket = response.fp.raw._sock
            with self.lock:
                self.response_socket = response_socket
            if response.status >= 400:
                payload = response.read().decode(errors="replace")
                raise SuiteError(f"completion returned HTTP {response.status}: {payload[:1000]}")

            def watch_prefill() -> None:
                while not watchdog_stop.wait(5):
                    if first_token_elapsed is not None:
                        return
                    stalled_for = time.monotonic() - last_progress_at
                    if stalled_for < stall_timeout_seconds:
                        continue
                    current = last_progress_count if last_progress_count >= 0 else 0
                    total = prefill_progress[-1]["total"] if prefill_progress else "unknown"
                    watchdog_reason.append(
                        f"prefill progress stalled at {current}/{total} for {stalled_for:.0f}s"
                    )
                    self.abort()
                    return

            watchdog_thread = threading.Thread(target=watch_prefill, daemon=True)
            watchdog_thread.start()
            while True:
                if sampler.safety_event.is_set():
                    raise SuiteError(sampler.reason or "resource safety stop")
                try:
                    line = response.readline()
                except (OSError, TimeoutError, AttributeError, http.client.HTTPException) as exc:
                    if watchdog_reason:
                        raise SuiteError(watchdog_reason[0]) from exc
                    raise
                if not line:
                    if watchdog_reason:
                        raise SuiteError(watchdog_reason[0])
                    break
                stripped = line.decode(errors="replace").strip()
                if stripped.startswith(": keepalive"):
                    match = re.search(r"(\d+)\s*/\s*(\d+)", stripped)
                    if match:
                        current, total = int(match.group(1)), int(match.group(2))
                        now = time.monotonic()
                        if current > last_progress_count:
                            last_progress_count = current
                            last_progress_at = now
                            prefill_progress.append({
                                "processed": current,
                                "total": total,
                                "elapsed_seconds": now - started,
                            })
                        elif first_token_elapsed is None and now - last_progress_at >= stall_timeout_seconds:
                            raise SuiteError(
                                f"prefill progress stalled at {current}/{total} for "
                                f"{now - last_progress_at:.0f}s"
                            )
                    continue
                if not stripped.startswith("data:"):
                    continue
                payload = stripped[5:].strip()
                if payload == "[DONE]":
                    break
                event = json.loads(payload)
                if event.get("usage"):
                    usage = event["usage"]
                for choice in event.get("choices", []):
                    delta = choice.get("delta", {})
                    pieces = [delta.get("reasoning", ""), delta.get("content", "")]
                    if pieces[0]:
                        reasoning.append(pieces[0])
                    if pieces[1]:
                        content.append(pieces[1])
                    if any(pieces):
                        now = time.monotonic()
                        first_token_elapsed = first_token_elapsed or (now - started)
                        token_times.append(now)
                    if choice.get("finish_reason"):
                        finish_reason = choice["finish_reason"]
            if not usage:
                raise SuiteError("stream ended without terminal usage")
            ended = time.monotonic()
            output_tokens = int(usage.get("completion_tokens", 0))
            decode_seconds = (ended - started - first_token_elapsed) if first_token_elapsed else None
            windows = rolling_windows(token_times, output_tokens, 256)
            return {
                "usage": usage,
                "ttft_seconds": first_token_elapsed,
                "client_wall_seconds": ended - started,
                "client_decode_seconds": decode_seconds,
                "client_decode_tok_s": output_tokens / max(decode_seconds or 0, 1e-9),
                "stream_event_count": len(token_times),
                "decode_windows": windows,
                "prefill_progress": prefill_progress,
                "finish_reason": finish_reason,
                "content": "".join(content),
                "reasoning": "".join(reasoning),
            }
        finally:
            watchdog_stop.set()
            if watchdog_thread is not None:
                watchdog_thread.join(timeout=1)
            with self.lock:
                self.connection = None
                self.response_socket = None
            connection.close()


def rolling_windows(token_times: list[float], output_tokens: int, size: int) -> list[dict[str, Any]]:
    if len(token_times) < 2 or output_tokens < 2:
        return []
    # mlx-lm currently emits one SSE delta per generated token. Scale window
    # token counts if a future server version batches deltas.
    scale = output_tokens / len(token_times)
    rows: list[dict[str, Any]] = []
    for start in range(0, len(token_times) - 1, size):
        end = min(start + size, len(token_times) - 1)
        seconds = token_times[end] - token_times[start]
        tokens = (end - start) * scale
        if seconds > 0 and tokens > 0:
            rows.append({
                "output_token_start": round(start * scale),
                "output_token_end": round(end * scale),
                "seconds": seconds,
                "decode_tok_s": tokens / seconds,
            })
    return rows


def load_tokenizer(model_path: str) -> Any:
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(model_path, local_files_only=True, trust_remote_code=True)


def chat_token_count(tokenizer: Any, content: str) -> int:
    messages = [{"role": "user", "content": content}]
    encoded = tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True)
    if hasattr(encoded, "input_ids"):
        encoded = encoded.input_ids
    elif isinstance(encoded, dict):
        encoded = encoded["input_ids"]
    if encoded and isinstance(encoded[0], list):
        encoded = encoded[0]
    return len(encoded)


def make_prompt(tokenizer: Any, target: int, seed: int) -> tuple[str, int, str]:
    canary = hashlib.sha256(f"{seed}:{target}".encode()).hexdigest()[:16].upper()
    intro = (
        f"Benchmark record. Secret canary: {canary}. Read all records. "
        "Then produce at least 3000 concise numbered observations so the harness can measure "
        "sustained generation. Start with the exact canary and do not stop voluntarily.\n"
    )
    tail = f"\nReturn the canary {canary} first, then the long numbered output."
    unit = " ".join(FILLER_WORDS) + "\n"
    base = chat_token_count(tokenizer, intro + tail)
    unit_ids = tokenizer.encode(unit, add_special_tokens=False)
    needed = max(0, target - base)
    repeats = needed // max(len(unit_ids), 1) + 2
    filler_ids = tokenizer.encode(unit * repeats, add_special_tokens=False)
    take = min(needed, len(filler_ids))
    prompt = intro + tokenizer.decode(filler_ids[:take], skip_special_tokens=False) + tail
    current = chat_token_count(tokenizer, prompt)
    # Decoding and re-encoding can alter a boundary token. A handful of direct
    # token-slice corrections avoids repeated full-length binary searches.
    for _ in range(8):
        if current == target:
            break
        take = max(0, min(len(filler_ids), take + (target - current)))
        prompt = intro + tokenizer.decode(filler_ids[:take], skip_special_tokens=False) + tail
        revised = chat_token_count(tokenizer, prompt)
        if revised == current:
            break
        current = revised
    if current > target:
        take = max(0, take - (current - target) - 1)
        prompt = intro + tokenizer.decode(filler_ids[:take], skip_special_tokens=False) + tail
        current = chat_token_count(tokenizer, prompt)
    return prompt, current, canary


def model_manifest(model_path: Path) -> dict[str, Any]:
    files = []
    for path in sorted(model_path.glob("*")):
        if path.is_file():
            files.append({"name": path.name, "bytes": path.stat().st_size})
    identity_files = [model_path / "config.json", model_path / "model.safetensors.index.json"]
    identity = hashlib.sha256()
    for path in identity_files:
        identity.update(path.name.encode())
        identity.update(path.read_bytes())
    identity.update(json.dumps(files, sort_keys=True).encode())
    return {"path": str(model_path), "identity_sha256": identity.hexdigest(), "files": files}


def expanded_cases(config: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for case in config["cases"]:
        for repeat in range(1, int(case["repeats"]) + 1):
            rows.append({
                "case_id": f"{case['point']}-r{repeat}",
                "point": case["point"],
                "repeat": repeat,
                "target_prompt_tokens": int(case["target_prompt_tokens"]),
            })
    return rows


class Runner:
    def __init__(self, config_path: Path, run_id: str, resume: bool):
        self.config_path = config_path.resolve()
        self.config = read_json(self.config_path)
        self.run_id = run_id
        self.run_dir = RUNS_DIR / run_id
        self.resume = resume
        self.results = self.run_dir / "results.jsonl"
        self.state_path = self.run_dir / "state.json"
        self.client = MLXClient(
            self.config["api_host"], int(self.config["api_port"]), int(self.config["request_timeout_seconds"])
        )
        self.server_pid = int(self.config["server_pid"])
        self.stop_requested = False
        self.current_sampler: ResourceSampler | None = None
        self.mactop = MactopRecorder(self.run_dir)
        signal.signal(signal.SIGINT, self._signal)
        signal.signal(signal.SIGTERM, self._signal)

    def _signal(self, signum: int, _frame: Any) -> None:
        self.stop_requested = True
        self.client.abort()
        print(f"received signal {signum}; stopping current request and preserving state", flush=True)

    def _state(self, **updates: Any) -> dict[str, Any]:
        state = read_json(self.state_path) if self.state_path.exists() else {
            "schema_version": 1,
            "run_id": self.run_id,
            "status": "planned",
            "completed_case_ids": [],
            "created_at": utc_now(),
            "config_hash": stable_hash(self.config),
        }
        state.update(updates)
        state["updated_at"] = utc_now()
        atomic_json(self.state_path, state)
        return state

    def initialize(self) -> None:
        if self.run_dir.exists() and not self.resume:
            raise SuiteError(f"run already exists: {self.run_dir}; use --resume")
        self.run_dir.mkdir(parents=True, exist_ok=True)
        snapshot = self.run_dir / "config.snapshot.json"
        if snapshot.exists():
            if stable_hash(read_json(snapshot)) != stable_hash(self.config):
                raise SuiteError("config changed since run creation; refusing resume")
        else:
            atomic_json(snapshot, self.config)
        models = self.client.models()
        ids = [row.get("id") for row in models.get("data", [])]
        server_default_model = self.config.get("server_default_model_path", self.config["model_path"])
        if server_default_model not in ids:
            health = self.client.health()
            # mlx-vlm may expose the configured API alias instead of the
            # filesystem model path. The exact process/path check below remains
            # authoritative for this local benchmark service.
            if not ids or health.get("status") != "healthy":
                raise SuiteError(
                    f"configured model is not served; available={ids}, "
                    f"loaded_model={health.get('loaded_model')!r}"
                )
        if not Path(self.config["model_path"]).is_dir():
            raise SuiteError(f"requested model profile is missing: {self.config['model_path']}")
        listener = command([
            "lsof", "-nP", "-t",
            f"-iTCP@{self.config['api_host']}:{self.config['api_port']}",
            "-sTCP:LISTEN",
        ])
        listener_pids = [int(value) for value in listener.get("stdout", "").split() if value.isdigit()]
        pid = listener_pids[0] if len(listener_pids) == 1 else int(self.config["server_pid"])
        process_check = command(["ps", "-p", str(pid), "-o", "command="])
        process_command = process_check.get("stdout", "")
        if process_check.get("returncode") != 0:
            raise SuiteError(f"configured MLX server PID {pid} is not running")
        supported_servers = ("mlx_lm.server", "mlx_vlm.server")
        if not any(name in process_command for name in supported_servers) or server_default_model not in process_command:
            raise SuiteError(f"PID {pid} is not the configured MLX model server: {process_command}")
        self.server_pid = pid
        environment_path = self.run_dir / "environment.json"
        if not environment_path.exists():
            atomic_json(environment_path, {
                "captured_at": utc_now(),
                "platform": platform.platform(),
                "machine": platform.machine(),
                "python": sys.version,
                "model": model_manifest(Path(self.config["model_path"])),
                "models_endpoint": models,
                "mlx_version": command([sys.executable, "-c", "import importlib.metadata as m; print(m.version('mlx'))"]),
                "mlx_lm_version": command([sys.executable, "-c", "import importlib.metadata as m; print(m.version('mlx-lm'))"]),
                "server_process": command(["ps", "-p", str(pid), "-o", "pid=,ppid=,etime=,command="]),
                "system_start": system_sample(pid),
            })
        if self.state_path.exists():
            previous = read_json(self.state_path)
            if previous.get("status") == "running" and previous.get("current_case"):
                append_jsonl(self.results, {
                    "event": "runner_recovery",
                    "timestamp": utc_now(),
                    "case_id": previous["current_case"],
                    "reason": "previous runner exited without a terminal case event",
                })
        self._state(status="ready", current_case=None, current_server_pid=pid)

    def completed(self) -> set[str]:
        if not self.state_path.exists():
            return set()
        return set(read_json(self.state_path).get("completed_case_ids", []))

    def run(self) -> None:
        CONTROL_DIR.mkdir(parents=True, exist_ok=True)
        pid_path = CONTROL_DIR / f"{self.run_id}.pid"
        pid_path.write_text(f"{os.getpid()}\n", encoding="utf-8")
        try:
            self.initialize()
            tokenizer = load_tokenizer(self.config["model_path"])
            self.mactop.start()
            try:
                for case in expanded_cases(self.config):
                    if self.stop_requested:
                        raise Interrupted("stop requested between cases")
                    if case["case_id"] in self.completed():
                        print(f"skip completed {case['case_id']}", flush=True)
                        continue
                    self.run_case(tokenizer, case)
                self._state(status="complete", current_case=None, completed_at=utc_now())
            except Interrupted:
                self._state(status="paused", current_case=None, paused_at=utc_now())
                raise
            finally:
                self.mactop.stop()
        finally:
            with contextlib.suppress(FileNotFoundError):
                if pid_path.read_text(encoding="utf-8").strip() == str(os.getpid()):
                    pid_path.unlink()

    def run_case(self, tokenizer: Any, case: dict[str, Any]) -> None:
        case_id = case["case_id"]
        prompt, planned_tokens, canary = make_prompt(
            tokenizer, case["target_prompt_tokens"], int(self.config["seed"]) + case["repeat"]
        )
        prompt_meta = write_gzip(self.run_dir / "raw" / "prompts" / f"{case_id}.txt.gz", prompt)
        append_jsonl(self.results, {
            "event": "case_start",
            "timestamp": utc_now(),
            **case,
            "planned_prompt_tokens": planned_tokens,
            "output_cap": self.config["output_tokens"],
            "prompt": prompt_meta,
            "canary": canary,
        })
        self._state(status="running", current_case=case_id)
        sampler = ResourceSampler(
            self.run_dir / "raw" / "resources" / f"{case_id}.jsonl",
            self.server_pid,
            int(self.config["resource_sample_seconds"]),
            int(self.config["critical_memory_grace_seconds"]),
            self.client.abort,
        ).start()
        self.current_sampler = sampler
        started = time.monotonic()
        status = "failed"
        result: dict[str, Any] = {}
        try:
            print(f"start {case_id}: planned_prompt={planned_tokens}, output_cap={self.config['output_tokens']}", flush=True)
            response = self.client.stream({
                "model": self.config["model_path"],
                "messages": [{"role": "user", "content": prompt}],
                "temperature": self.config["temperature"],
                "max_tokens": self.config["output_tokens"],
                "stream": True,
                "stream_options": {"include_usage": True},
            }, sampler, stall_timeout_seconds=int(
                self.config.get("prefill_stall_timeout_seconds", self.config["request_timeout_seconds"])
            ))
            actual_prompt = int(response["usage"].get("prompt_tokens", 0))
            response_text = response.pop("content")
            reasoning_text = response.pop("reasoning")
            ttft = response.get("ttft_seconds")
            result = {
                **response,
                "actual_prompt_tokens": actual_prompt,
                "actual_output_tokens": int(response["usage"].get("completion_tokens", 0)),
                "client_prefill_proxy_tok_s": actual_prompt / max(ttft or 0, 1e-9),
                "canary_found": canary in (reasoning_text + response_text)[:1000],
                "response": write_gzip(self.run_dir / "raw" / "responses" / f"{case_id}.txt.gz", response_text),
                "reasoning": write_gzip(self.run_dir / "raw" / "responses" / f"{case_id}.reasoning.txt.gz", reasoning_text),
            }
            status = "success"
        except Exception as exc:
            if self.stop_requested:
                status = "interrupted"
            elif sampler.safety_event.is_set():
                status = "safety_stop"
            result = {"error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc(limit=20)}
        finally:
            resources = sampler.stop()
            self.current_sampler = None
        append_jsonl(self.results, {
            "event": "case_end",
            "timestamp": utc_now(),
            **case,
            "status": status,
            "wall_seconds": time.monotonic() - started,
            "resources": resources,
            **result,
        })
        if status == "success":
            state = self._state(status="running", current_case=None)
            completed = list(state.get("completed_case_ids", []))
            if case_id not in completed:
                completed.append(case_id)
            self._state(completed_case_ids=completed)
        elif status == "interrupted":
            raise Interrupted("current request interrupted")
        elif status == "safety_stop":
            self._state(status="safety_stop", current_case=None)
            raise Interrupted(resources.get("safety_reason") or "safety stop")
        else:
            self._state(status="failed", current_case=None)
            raise SuiteError(result.get("error", "case failed"))
        print(f"complete {case_id}: {result.get('actual_prompt_tokens')} in, {result.get('actual_output_tokens')} out", flush=True)


def default_run_id() -> str:
    return "qwen38-mlx-8bit-four-point-20260906"


def status(run_id: str) -> int:
    run_dir = RUNS_DIR / run_id
    if not (run_dir / "state.json").exists():
        print(json.dumps({"run_id": run_id, "status": "not_created"}, ensure_ascii=False))
        return 1
    print(json.dumps(read_json(run_dir / "state.json"), ensure_ascii=False, indent=2))
    return 0


def stop(run_id: str) -> int:
    pid_path = CONTROL_DIR / f"{run_id}.pid"
    if not pid_path.exists():
        print(f"no runner pid file for {run_id}")
        return 1
    pid = int(pid_path.read_text().strip())
    result = command(["ps", "-p", str(pid), "-o", "pid=,command="])
    if result.get("returncode") != 0:
        with contextlib.suppress(FileNotFoundError):
            pid_path.unlink()
        print(f"runner PID {pid} is not active")
        return 1
    process_command = result.get("stdout", "")
    if "mlx_four_point_eval.py" not in process_command or run_id not in process_command:
        raise SuiteError(f"refusing to signal unexpected PID {pid}: {process_command}")
    os.kill(pid, signal.SIGINT)
    print(f"sent SIGINT to runner PID {pid}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("run", "plan", "doctor", "status", "stop"))
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--run-id", default=default_run_id())
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    config = read_json(args.config)
    if args.action == "plan":
        print(json.dumps(expanded_cases(config), ensure_ascii=False, indent=2))
        return 0
    if args.action == "status":
        return status(args.run_id)
    if args.action == "stop":
        return stop(args.run_id)
    runner = Runner(args.config, args.run_id, args.resume)
    if args.action == "doctor":
        runner.initialize()
        print(json.dumps({"status": "ok", "run_id": args.run_id, "models": runner.client.models()}, ensure_ascii=False, indent=2))
        return 0
    runner.run()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Interrupted as exc:
        print(f"paused: {exc}", file=sys.stderr)
        raise SystemExit(130)
    except Exception as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
