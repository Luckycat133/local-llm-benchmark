"""Shared telemetry sampling, mactop power recording, and rolling decode windows."""

from __future__ import annotations

import contextlib
import datetime as dt
import json
import math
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
        "server_family_rss_gib": benchmark_memory.process_family_rss_gib(
            command_fn, server_pid
        ),
        "swap_used_gib": benchmark_memory.swap_gib(command_fn),
        "memory_free_percent": benchmark_memory.free_percent(command_fn),
        "memory_pressure_level": benchmark_memory.pressure_level(command_fn),
        **benchmark_memory.gpu_snapshot(command_fn),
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

    def start(self) -> ResourceSampler:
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
        values = lambda key: [
            row[key] for row in self.samples if row.get(key) is not None
        ]
        swaps = values("swap_used_gib")
        min_free = min(values("memory_free_percent"), default=None)
        return {
            "sample_count": len(self.samples),
            "server_rss_peak_gib": max(values("server_rss_gib"), default=None),
            "server_family_rss_peak_gib": max(
                values("server_family_rss_gib"), default=None
            ),
            "gpu_in_use_peak_gib": max(values("gpu_in_use_gib"), default=None),
            "gpu_allocated_peak_gib": max(values("gpu_allocated_gib"), default=None),
            "gpu_utilization_peak_percent": max(
                values("gpu_utilization_percent"), default=None
            ),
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

    binary_name = "mactop"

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
        self._start_offset = 0

    def start(self) -> None:
        self.error = None
        executable = shutil.which(self.binary_name)
        if not executable:
            self.error = f"{self.binary_name} is not installed"
            return
        self.raw_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        # mactop 的配置与状态落在运行目录内，绝不写 ~/.mactop，避免 root 权限问题；
        # 这里只设置环境变量，不改动系统配置。
        (self.state_dir / "config").mkdir(parents=True, exist_ok=True)
        environment = os.environ.copy()
        environment["XDG_CONFIG_HOME"] = str(self.state_dir / "config")
        environment["XDG_STATE_HOME"] = str(self.state_dir)
        self._start_offset = (
            self.raw_path.stat().st_size if self.raw_path.exists() else 0
        )
        self.stdout = self.raw_path.open("ab")
        self.stderr = self.error_path.open("ab")
        cmd = self.command(executable)
        try:
            self.process = subprocess.Popen(
                cmd,
                stdout=self.stdout,
                stderr=self.stderr,
                env=environment,
            )
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            self.error = f"{type(exc).__name__}: {exc}"
            self._close_handles()

    def command(self, executable: str) -> list[str]:
        return [
            executable,
            "--headless",
            "--format",
            "json",
            "--count",
            "0",
            "--interval",
            str(self.interval_ms),
        ]

    def _close_handles(self) -> None:
        for attr in ("stdout", "stderr"):
            handle = getattr(self, attr, None)
            if handle is not None:
                with contextlib.suppress(Exception):
                    handle.close()
                setattr(self, attr, None)

    def wait_ready(self, timeout_seconds: float = 30.0) -> None:
        """Require a fresh power sample before admitting a measured workload."""
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            if self.process is None or self.process.poll() is not None:
                raise RuntimeError(
                    self.error or "mactop exited before the first power sample"
                )
            rows = read_mactop_samples(self.raw_path, offset=self._start_offset)
            if any(
                any(
                    _finite_number((row.get("soc_metrics") or {}).get(key)) is not None
                    for key in ("system_power", "total_power", "gpu_power")
                )
                for row in rows
            ):
                return
            time.sleep(0.1)
        raise TimeoutError(
            "mactop did not produce a fresh power sample within 30 seconds"
        )

    def stop(self) -> dict[str, Any]:
        try:
            signaled = False
            if self.process is not None and self.process.poll() is None:
                signaled = True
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
        samples = read_mactop_samples(self.raw_path, offset=self._start_offset)
        returncode = self.process.returncode if self.process is not None else None
        # 进程在 stop() 被调用前就已经早退，才算采样无效；由我们主动发信号
        # 结束的录制不算早退。保留 stderr 诊断作为不可用原因。
        if (
            not signaled
            and self.process is not None
            and returncode is not None
            and self.error is None
        ):
            stderr_tail = ""
            with contextlib.suppress(Exception):
                stderr_tail = self.error_path.read_text(
                    encoding="utf-8", errors="ignore"
                )[-500:]
            self.error = (
                f"mactop exited before stop() was called (rc={returncode}): {stderr_tail}"
            ).strip()
        sample_count = len(samples)
        valid_power_samples = sum(
            any(
                _finite_number((row.get("soc_metrics") or {}).get(key)) is not None
                for key in ("system_power", "total_power", "gpu_power")
            )
            for row in samples
        )
        return {
            # available 必须反映有效采样：无错误、进程已启动、且至少有一条样本。
            "available": self.error is None
            and self.process is not None
            and valid_power_samples > 0,
            "error": self.error,
            "path": str(self.raw_path),
            "sample_count": sample_count,
            "valid_power_samples": valid_power_samples,
            "continuous_until_stop": signaled,
            "returncode": returncode,
            "collector": self.binary_name,
        }


class MacmonRecorder(MactopRecorder):
    """Unprivileged DC-input/whole-machine sensors, retaining native JSONL."""

    binary_name = "macmon"

    def __init__(self, run_dir: Path, interval_ms: int = 1000, **kwargs):
        super().__init__(run_dir, interval_ms, **kwargs)
        self.raw_path = run_dir / "raw" / "macmon.jsonl"
        self.path = self.raw_path
        self.error_path = run_dir / "raw" / "macmon.stderr.log"

    def command(self, executable: str) -> list[str]:
        return [
            executable,
            "pipe",
            "--samples",
            "0",
            "--interval",
            str(self.interval_ms),
        ]

    def stop(self) -> dict[str, Any]:
        # Retain one real sample beyond the measured endpoint so short runs
        # can interpolate the trailing edge instead of losing up to a second.
        endpoint = time.time()
        deadline = time.monotonic() + max(3.0, self.interval_ms / 500)
        while self.process is not None and self.process.poll() is None:
            rows = read_mactop_samples(self.raw_path, offset=self._start_offset)
            if any(
                (parse_iso_epoch(str(row.get("timestamp", ""))) or 0) >= endpoint
                for row in rows
            ):
                break
            if time.monotonic() >= deadline:
                break
            time.sleep(0.1)
        return super().stop()


def normalize_power_sample(row: dict[str, Any]) -> dict[str, Any]:
    if "soc_metrics" in row or not any(
        key in row for key in ("dc_in_power", "sys_power")
    ):
        return row
    # Preserve the original record and expose explicit sensor semantics to
    # the shared integrator. all_power/chip_power must never stand for DC-in.
    result = dict(row)
    dc = row.get("dc_in_power")
    if not isinstance(dc, (int, float)) or dc <= 0:
        dc = row.get("sys_power")
    result["power_collector"] = "macmon"
    result["soc_metrics"] = {
        "system_power": dc,
        "total_power": row.get("all_power"),
        "gpu_power": row.get("gpu_power"),
        "gpu_active": row.get("gpu_active_ratio", 0) * 100,
        "soc_temp": (row.get("temp") or {}).get("cpu_temp_avg"),
        "gpu_temp": (row.get("temp") or {}).get("gpu_temp_avg"),
    }
    memory = row.get("memory") or {}
    result["memory"] = {
        **memory,
        "used": memory.get("ram_usage"),
        "swap_used": memory.get("swap_usage"),
    }
    return result


def read_mactop_samples(path: Path, *, offset: int = 0) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    text = path.read_bytes()[offset:].decode("utf-8", errors="ignore").strip()
    with contextlib.suppress(json.JSONDecodeError):
        value = json.loads(text)
        if isinstance(value, list):
            return [
                normalize_power_sample(row)
                for row in value
                if isinstance(row, dict) and row.get("timestamp")
            ]
        if isinstance(value, dict) and value.get("timestamp"):
            return [normalize_power_sample(value)]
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
        if isinstance(value, dict) and value.get("timestamp"):
            samples.append(normalize_power_sample(value))
        cursor = start + max(end, 1)
    return samples


def parse_iso_epoch(value: str) -> float | None:
    with contextlib.suppress(ValueError):
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()  # noqa: FURB162 - Python 3.9 CLI compatibility
    return None


# Sampling gaps larger than this are treated as missing coverage intervals.
_MIN_GAP_SECONDS = 2.0
# Edge gap smaller than this is treated as aligned with the window boundary.
_EDGE_TOLERANCE_SECONDS = 1.0

# (metric key, section holding it). soc_metrics.system_power 是 SMC 整机传感器，
# soc_metrics.total_power 是 SoC 封装功耗估算，两者都不是墙插功耗，不能混用。
_METRIC_SECTIONS = (
    ("total_power", "soc_metrics"),
    ("system_power", "soc_metrics"),
    ("gpu_power", "soc_metrics"),
    ("gpu_active", "soc_metrics"),
    ("dram_bw_combined_gbs", "soc_metrics"),
    ("soc_temp", "soc_metrics"),
    ("gpu_temp", "soc_metrics"),
    ("used", "memory"),
    ("swap_used", "memory"),
)


def _finite_number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def power_summary(
    samples: list[dict[str, Any]],
    start: float,
    end: float,
    *,
    max_gap_seconds: float = 5.0,
) -> dict[str, Any] | None:
    """Aggregate mactop samples inside [start, end].

    Energy is integrated over covered sample intervals (trapezoidal rule) instead
    of scaling a mean by the full wall-clock duration, so runs with missing
    samples never overstate energy. Coverage and missing intervals are reported
    explicitly. Rows with non-finite or missing values are filtered per metric;
    when no valid sample exists, returns None.
    """
    wall = max(0.0, float(end) - float(start))

    points: list[dict[str, Any]] = []
    for row in samples:
        epoch = parse_iso_epoch(str(row.get("timestamp", "")))
        if epoch is None or not math.isfinite(epoch):
            continue
        entry: dict[str, Any] = {
            "epoch": float(epoch),
            "thermal_state": row.get("thermal_state"),
        }
        has_value = False
        for key, section in _METRIC_SECTIONS:
            section_row = row.get(section)
            number = None
            if isinstance(section_row, dict):
                number = _finite_number(section_row.get(key))
            entry[key] = number
            has_value = has_value or number is not None
        if not has_value:
            continue
        points.append(entry)

    points.sort(key=lambda item: item["epoch"])
    observed_count = sum(start <= item["epoch"] <= end for item in points)
    # Interpolate window edges only when real samples bracket the edge with
    # a short, valid interval. Never extrapolate into an unsampled edge.
    interpolated = []
    for edge in dict.fromkeys((start, end)):
        if any(item["epoch"] == edge for item in points):
            continue
        left = next((item for item in reversed(points) if item["epoch"] < edge), None)
        right = next((item for item in points if item["epoch"] > edge), None)
        if left is None or right is None:
            continue
        gap = right["epoch"] - left["epoch"]
        if gap > max_gap_seconds:
            continue
        ratio = (edge - left["epoch"]) / gap
        entry = {"epoch": edge, "thermal_state": None}
        for key, _section in _METRIC_SECTIONS:
            a, b = left.get(key), right.get(key)
            entry[key] = (
                a + (b - a) * ratio if a is not None and b is not None else None
            )
        interpolated.append(entry)
    points = sorted(
        [item for item in points if start <= item["epoch"] <= end] + interpolated,
        key=lambda item: item["epoch"],
    )
    if not points:
        return None
    first_epoch = points[0]["epoch"]
    last_epoch = points[-1]["epoch"]

    intervals = [
        (left, right)
        for left, right in zip(points, points[1:])  # noqa: RUF007 - Python 3.9 CLI compatibility
        if right["epoch"] > left["epoch"]
    ]
    deltas = [right["epoch"] - left["epoch"] for left, right in intervals]
    median_delta = statistics.median(deltas) if deltas else 0.0
    gap_limit = min(max_gap_seconds, max(_MIN_GAP_SECONDS, 2.0 * median_delta))

    missing_intervals: list[list[float]] = []
    if first_epoch - start > _EDGE_TOLERANCE_SECONDS:
        missing_intervals.append([start, first_epoch])
    for left, right in intervals:
        gap = right["epoch"] - left["epoch"]
        if gap > gap_limit:
            missing_intervals.append([left["epoch"], right["epoch"]])
    if end - last_epoch > _EDGE_TOLERANCE_SECONDS:
        missing_intervals.append([last_epoch, end])

    covered_intervals = [
        (left, right)
        for left, right in intervals
        if right["epoch"] - left["epoch"] <= gap_limit
    ]
    coverage_seconds = sum(
        right["epoch"] - left["epoch"] for left, right in covered_intervals
    )
    coverage_ratio = (coverage_seconds / wall) if wall > 0 else None

    def values(key: str) -> list[float]:
        return [item[key] for item in points if item.get(key) is not None]

    def integrated(key: str) -> float | None:
        total = 0.0
        contributed = False
        for left, right in covered_intervals:
            left_value = left.get(key)
            right_value = right.get(key)
            if left_value is None or right_value is None:
                continue
            total += 0.5 * (left_value + right_value) * (right["epoch"] - left["epoch"])
            contributed = True
        return total if contributed else None

    def metric_coverage(key: str) -> float:
        return sum(
            right["epoch"] - left["epoch"]
            for left, right in covered_intervals
            if left.get(key) is not None and right.get(key) is not None
        )

    def time_average(key: str) -> float | None:
        energy = integrated(key)
        seconds = metric_coverage(key)
        return (
            energy / seconds
            if energy is not None and seconds > 0
            else (statistics.fmean(values(key)) if values(key) else None)
        )

    total_power = values("total_power")
    system_power = values("system_power")
    dram_bw = values("dram_bw_combined_gbs")
    soc_temps = values("soc_temp")
    gpu_temps = values("gpu_temp")
    mem_used = values("used")
    swap_used = values("swap_used")

    average_total_power = time_average("total_power")
    average_system_power = time_average("system_power")
    thermal_states = [
        str(item["thermal_state"]) for item in points if item.get("thermal_state")
    ]

    return {
        "sample_count": len(points),
        "observed_samples_inside_window": observed_count,
        "interpolated_boundary_points": len(interpolated),
        "wall_seconds": wall,
        "coverage_seconds": coverage_seconds,
        "coverage_ratio": coverage_ratio,
        "coverage_start": first_epoch,
        "coverage_end": last_epoch,
        "missing_intervals": missing_intervals,
        "metric_coverage_seconds": {
            key: metric_coverage(key)
            for key in ("system_power", "total_power", "gpu_power")
        },
        "average_basis": {
            key: "time_weighted"
            if metric_coverage(key) > 0
            else "sample_only_no_energy_interval"
            for key in ("system_power", "total_power", "gpu_power")
        },
        "maximum_integrated_gap_seconds": gap_limit,
        "power_sources": (
            {
                "system_power": "macmon dc_in_power (fallback sys_power); DC input sensor, not wall outlet",
                "total_power": "macmon all_power/chip estimate; not whole-machine",
            }
            if any(row.get("power_collector") == "macmon" for row in samples)
            else {
                "system_power": "mactop SMC system sensor; verify on this hardware",
                "total_power": "raw mactop reported total; composition depends on mactop version",
            }
        ),
        "average_total_power_w": average_total_power,
        "peak_total_power_w": max(total_power, default=None),
        "total_power_energy_j": integrated("total_power"),
        "average_system_power_w": average_system_power,
        "peak_system_power_w": max(system_power, default=None),
        "system_energy_j": integrated("system_power"),
        "average_gpu_power_w": time_average("gpu_power"),
        "average_gpu_active_percent": time_average("gpu_active"),
        "peak_dram_bandwidth_gbs": max(dram_bw, default=None),
        "peak_soc_temperature_c": max(soc_temps, default=None),
        "peak_gpu_temperature_c": max(gpu_temps, default=None),
        "peak_memory_used_gib": max(mem_used) / 1024**3 if mem_used else None,
        "peak_swap_used_gib": max(swap_used) / 1024**3 if swap_used else None,
        "thermal_states": sorted(set(thermal_states)),
        # Keep historical mactop semantics; Macmon's system energy is DC-in.
        "system_energy_estimate_j": integrated(
            "system_power"
            if any(row.get("power_collector") == "macmon" for row in samples)
            else "total_power"
        ),
    }


def combine_power_intervals(parts: list[dict[str, Any]]) -> dict[str, Any]:
    """Sum disjoint attempts without charging idle gaps between resumptions."""
    if len(parts) == 1:
        return parts[0]
    wall = sum(p.get("wall_seconds", 0) for p in parts)
    coverage = sum(p.get("coverage_seconds", 0) for p in parts)
    result = {
        "interval_count": len(parts),
        "wall_seconds": wall,
        "coverage_seconds": coverage,
        "coverage_ratio": coverage / wall if wall else 0,
        "sample_count": sum(p.get("sample_count", 0) for p in parts),
        "parts": parts,
    }
    for metric in ("system", "total_power"):
        energy_key = "system_energy_j" if metric == "system" else "total_power_energy_j"
        power_name = "system_power" if metric == "system" else "total_power"
        values = [p.get(energy_key) for p in parts]
        result[energy_key] = (
            sum(v for v in values if v is not None)
            if any(v is not None for v in values)
            else None
        )
        metric_seconds = sum(
            p.get("metric_coverage_seconds", {}).get(power_name, 0) for p in parts
        )
        result[f"average_{power_name}_w"] = (
            result[energy_key] / metric_seconds
            if metric_seconds and result[energy_key] is not None
            else None
        )
        peaks = [
            p[f"peak_{power_name}_w"]
            for p in parts
            if p.get(f"peak_{power_name}_w") is not None
        ]
        result[f"peak_{power_name}_w"] = max(peaks, default=None)
    result["power_sources"] = parts[-1].get("power_sources", {}) if parts else {}
    return result


def rolling_windows(
    token_times: list[float], output_tokens: int, size: int
) -> list[dict[str, Any]]:
    if len(token_times) < 2 or output_tokens < 2:
        return []
    scale = output_tokens / len(token_times)
    rows: list[dict[str, Any]] = []
    for start in range(0, len(token_times) - 1, size):
        end = min(start + size, len(token_times) - 1)
        seconds = token_times[end] - token_times[start]
        tokens = (end - start) * scale
        if seconds > 0 and tokens > 0:
            rows.append(
                {
                    "output_token_start": round(start * scale),
                    "output_token_end": round(end * scale),
                    "seconds": seconds,
                    "decode_tok_s": tokens / seconds,
                }
            )
    return rows
