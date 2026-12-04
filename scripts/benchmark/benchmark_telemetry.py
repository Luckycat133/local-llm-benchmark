"""Shared telemetry sampling, mactop power recording, and rolling decode windows."""
from __future__ import annotations

import contextlib
import datetime as dt
import json
import os
import re
import shutil
import signal
import statistics
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

if __package__:
    from . import benchmark_io, benchmark_memory
else:
    import benchmark_io
    import benchmark_memory


def system_process_sample(
    server_pid: int,
    *,
    command_fn: Callable[..., dict[str, Any]] = benchmark_io.run_command,
) -> dict[str, Any]:
    return {
        "timestamp": benchmark_io.utc_now(),
        "epoch": time.time(),
        "server_pid": server_pid,
        "server_rss_gib": benchmark_memory.process_rss_gib(command_fn, server_pid),
        "swap_used_gib": benchmark_memory.swap_gib(command_fn),
        "memory_free_percent": benchmark_memory.free_percent(command_fn),
        "memory_pressure_level": benchmark_memory.pressure_level(command_fn),
    }


class ResourceSampler:
    """Background memory/swap/RSS sampler with critical memory-pressure abort gate."""

    def __init__(
        self,
        path: Path,
        server_pid: int,
        interval_seconds: int,
        critical_grace_seconds: int,
        abort_callback: Callable[[], Any],
        *,
        command_fn: Callable[..., dict[str, Any]] = benchmark_io.run_command,
    ):
        self.path = path
        self.server_pid = server_pid
        self.interval = max(5, int(interval_seconds))
        self.critical_grace = int(critical_grace_seconds)
        self.abort_callback = abort_callback
        self.command_fn = command_fn
        self.stop_event = threading.Event()
        self.safety_event = threading.Event()
        self.reason: str | None = None
        self.samples: list[dict[str, Any]] = []
        self.thread: threading.Thread | None = None
        self._critical_since: float | None = None

    def start(self) -> "ResourceSampler":
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        return self

    def _sample(self) -> dict[str, Any]:
        return system_process_sample(self.server_pid, command_fn=self.command_fn)

    def _run(self) -> None:
        while not self.stop_event.is_set():
            started = time.monotonic()
            sample = self._sample()
            self.samples.append(sample)
            benchmark_io.append_jsonl(self.path, sample)
            level = sample.get("memory_pressure_level")
            if level is not None and level >= 4:
                if self._critical_since is None:
                    self._critical_since = time.monotonic()
                elif time.monotonic() - self._critical_since >= self.critical_grace:
                    self.reason = (
                        f"memory pressure stayed critical for {self.critical_grace}s"
                    )
                    self.safety_event.set()
                    self.abort_callback()
                    return
            else:
                self._critical_since = None
            self.stop_event.wait(max(0.1, self.interval - (time.monotonic() - started)))

    def stop(self) -> dict[str, Any]:
        self.stop_event.set()
        if self.thread is not None:
            self.thread.join(timeout=20)
        with contextlib.suppress(Exception):
            sample = self._sample()
            self.samples.append(sample)
            benchmark_io.append_jsonl(self.path, sample)
        values = lambda key: [row[key] for row in self.samples if row.get(key) is not None]
        swaps = values("swap_used_gib")
        min_free = min(values("memory_free_percent"), default=None)
        return {
            "sample_count": len(self.samples),
            "server_rss_peak_gib": max(values("server_rss_gib"), default=None),
            "swap_start_gib": swaps[0] if swaps else None,
            "swap_peak_gib": max(swaps, default=None),
            "memory_free_min_percent": min_free,
            "free_memory_min_percent": min_free,
            "pressure_peak": max(values("memory_pressure_level"), default=None),
            "safety_stop": self.safety_event.is_set(),
            "safety_reason": self.reason,
        }


class MactopRecorder:
    """Headless mactop JSON power/thermal recorder with deterministic process reaping."""

    def __init__(
        self,
        run_dir: Path,
        interval_ms: int = 1000,
        *,
        sigint_timeout: float = 20.0,
        term_timeout: float = 10.0,
    ):
        self.raw_path = run_dir / "raw" / "mactop.json"
        self.path = self.raw_path
        self.error_path = run_dir / "raw" / "mactop.stderr.log"
        self.state_dir = run_dir / "raw" / "mactop-state"
        self.interval_ms = int(interval_ms)
        self.sigint_timeout = sigint_timeout
        self.term_timeout = term_timeout
        self.process: subprocess.Popen[Any] | None = None
        self.stdout: Any = None
        self.stderr: Any = None
        self.error: str | None = None

    def start(self) -> None:
        executable = shutil.which("mactop")
        if not executable:
            self.error = "mactop is not installed"
            return
        self.raw_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        environment = os.environ.copy()
        environment["XDG_STATE_HOME"] = str(self.state_dir)
        self.stdout = self.raw_path.open("ab")
        self.stderr = self.error_path.open("ab")
        cmd = [
            executable,
            "--headless",
            "--format",
            "json",
            "--count",
            "0",
            "--interval",
            str(self.interval_ms),
        ]
        try:
            self.process = subprocess.Popen(
                cmd,
                stdout=self.stdout,
                stderr=self.stderr,
                env=environment,
            )
        except Exception as exc:
            self.error = f"{type(exc).__name__}: {exc}"
            self._close_handles()

    def _close_handles(self) -> None:
        for attr in ("stdout", "stderr"):
            handle = getattr(self, attr, None)
            if handle is not None:
                with contextlib.suppress(Exception):
                    handle.close()
                setattr(self, attr, None)

    def stop(self) -> dict[str, Any]:
        try:
            if self.process is not None and self.process.poll() is None:
                with contextlib.suppress(ProcessLookupError):
                    self.process.send_signal(signal.SIGINT)
                try:
                    self.process.wait(timeout=self.sigint_timeout)
                except subprocess.TimeoutExpired:
                    with contextlib.suppress(ProcessLookupError):
                        self.process.terminate()
                    try:
                        self.process.wait(timeout=self.term_timeout)
                    except subprocess.TimeoutExpired:
                        with contextlib.suppress(ProcessLookupError):
                            self.process.kill()
                        with contextlib.suppress(subprocess.TimeoutExpired):
                            self.process.wait(timeout=5.0)
        finally:
            self._close_handles()
        samples = read_mactop_samples(self.raw_path)
        return {
            "available": self.error is None,
            "error": self.error,
            "path": str(self.raw_path),
            "sample_count": len(samples),
            "returncode": self.process.returncode if self.process is not None else None,
        }


def read_mactop_samples(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8", errors="ignore").strip()
    with contextlib.suppress(json.JSONDecodeError):
        value = json.loads(text)
        if isinstance(value, list):
            return [row for row in value if isinstance(row, dict) and row.get("timestamp")]
        if isinstance(value, dict) and value.get("timestamp"):
            return [value]
    decoder = json.JSONDecoder()
    samples: list[dict[str, Any]] = []
    cursor = 0
    while cursor < len(text):
        match = re.search(r"\{", text[cursor:])
        if not match:
            break
        start = cursor + match.start()
        try:
            value, end = decoder.raw_decode(text[start:])
        except json.JSONDecodeError:
            cursor = start + 1
            continue
        if isinstance(value, dict) and value.get("timestamp") and value.get("soc_metrics"):
            samples.append(value)
        cursor = start + max(end, 1)
    return samples


def parse_iso_epoch(value: str) -> float | None:
    with contextlib.suppress(ValueError):
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    return None


def power_summary(samples: list[dict[str, Any]], start: float, end: float) -> dict[str, Any]:
    selected = []
    for row in samples:
        epoch = parse_iso_epoch(str(row.get("timestamp", "")))
        if epoch is not None and start <= epoch <= end:
            selected.append(row)
    soc_values = lambda key: [
        float(row["soc_metrics"][key])
        for row in selected
        if isinstance(row.get("soc_metrics"), dict)
        and isinstance(row["soc_metrics"].get(key), (int, float))
    ]
    memory_values = lambda key: [
        float(row["memory"][key])
        for row in selected
        if isinstance(row.get("memory"), dict)
        and isinstance(row["memory"].get(key), (int, float))
    ]
    total_power = soc_values("total_power")
    gpu_power = soc_values("gpu_power")
    gpu_active = soc_values("gpu_active")
    mem_used = memory_values("used")
    swap_used = memory_values("swap_used")
    wall = max(0.0, end - start)
    average_power = statistics.fmean(total_power) if total_power else None
    thermal_states = [str(row.get("thermal_state")) for row in selected if row.get("thermal_state")]
    return {
        "sample_count": len(selected),
        "average_total_power_w": average_power,
        "peak_total_power_w": max(total_power, default=None),
        "average_gpu_power_w": statistics.fmean(gpu_power) if gpu_power else None,
        "average_gpu_active_percent": statistics.fmean(gpu_active) if gpu_active else None,
        "peak_dram_bandwidth_gbs": max(soc_values("dram_bw_combined_gbs"), default=None),
        "peak_soc_temperature_c": max(soc_values("soc_temp"), default=None),
        "peak_gpu_temperature_c": max(soc_values("gpu_temp"), default=None),
        "peak_memory_used_gib": max(mem_used) / 1024**3 if mem_used else None,
        "peak_swap_used_gib": max(swap_used) / 1024**3 if swap_used else None,
        "thermal_states": sorted(set(thermal_states)),
        "system_energy_estimate_j": average_power * wall if average_power is not None else None,
    }


def rolling_windows(token_times: list[float], output_tokens: int, size: int) -> list[dict[str, Any]]:
    if len(token_times) < 2 or output_tokens < 2:
        return []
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
