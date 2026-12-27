"""Extracted helper module for mlx_four_point_eval."""

from __future__ import annotations

import hashlib
import http.client
import contextlib
import json
import re
import math
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Any

try:
    from . import benchmark_io, benchmark_memory, benchmark_prompts, benchmark_telemetry
except ImportError:
    import benchmark_io, benchmark_memory, benchmark_prompts, benchmark_telemetry

utc_now = benchmark_io.utc_now
write_gzip = benchmark_io.write_gzip
read_json = benchmark_io.read_json
atomic_json = benchmark_io.atomic_json
append_jsonl = benchmark_io.append_jsonl
command = benchmark_io.run_command
stable_hash = benchmark_io.stable_hash
FILLER_WORDS = benchmark_prompts.FILLER_WORDS
ResourceSampler = benchmark_telemetry.ResourceSampler
MactopRecorder = benchmark_telemetry.MactopRecorder
rolling_windows = benchmark_telemetry.rolling_windows

class SuiteError(RuntimeError): pass


def _resolve_suite_error():
    for mod in sys.modules.values():
        mod_file = getattr(mod, "__file__", None) or ""
        if mod_file.endswith("mlx_four_point_eval.py") and hasattr(mod, "SuiteError"):
            return mod.SuiteError
    return SuiteError

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "configs" / "qwen38_mlx_8bit_four_point.json"
RUNS_DIR = ROOT / "runs"
CONTROL_DIR = RUNS_DIR / "_qwen38-mlx-four-point"

def parse_swap_gib(): return benchmark_memory.swap_gib(command)
def memory_free_percent(): return benchmark_memory.free_percent(command)
def pressure_level(): return benchmark_memory.pressure_level(command)
def rss_gib(pid): return benchmark_memory.process_rss_gib(command, pid)
def system_sample(server_pid): return benchmark_telemetry.system_sample(server_pid, command_fn=command, root=ROOT)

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
            suite_error = _resolve_suite_error()
            while True:
                if sampler.safety_event.is_set():
                    raise suite_error(sampler.reason or "resource safety stop")
                try:
                    line = response.readline()
                except (OSError, TimeoutError, AttributeError, http.client.HTTPException) as exc:
                    if watchdog_reason:
                        raise suite_error(watchdog_reason[0]) from exc
                    raise
                if not line:
                    if watchdog_reason:
                        raise suite_error(watchdog_reason[0])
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
                            raise suite_error(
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
                raise suite_error("stream ended without terminal usage")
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
