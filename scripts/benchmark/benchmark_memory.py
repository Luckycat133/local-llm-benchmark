"""Read macOS swap, memory pressure, RSS, and disk probes via diagnostic commands."""

from __future__ import annotations

import math
import re
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

if __package__:
    from .benchmark_io import swap_used_gib, utc_now
else:
    from benchmark_io import swap_used_gib, utc_now

Command = Callable[..., dict]
_FREE_PERCENT_RE = re.compile(r"free percentage:\s*(\d+(?:\.\d+)?)%")


def _command_stdout(result: Any) -> str | None:
    if not isinstance(result, dict) or result.get("error"):
        return None
    returncode = result.get("returncode", 0)
    if returncode not in (0, None):
        return None
    stdout = result.get("stdout")
    return stdout if isinstance(stdout, str) else None


def swap_gib(command: Command) -> float | None:
    stdout = _command_stdout(command(["sysctl", "vm.swapusage"]))
    if stdout is None:
        return None
    return swap_used_gib(stdout)


def free_percent(command: Command) -> float | None:
    stdout = _command_stdout(command(["memory_pressure", "-Q"], timeout=15))
    if stdout is None:
        return None
    match = _FREE_PERCENT_RE.search(stdout)
    if not match:
        return None
    value = float(match.group(1))
    if not math.isfinite(value) or value < 0.0 or value > 100.0:
        return None
    return value


def pressure_level(command: Command) -> int | None:
    stdout = _command_stdout(command(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"]))
    if stdout is None:
        return None
    try:
        level = int(stdout.strip())
    except ValueError:
        return None
    return level if level >= 0 else None


def process_rss_gib(command: Command, pid: int) -> float | None:
    if isinstance(pid, bool) or not isinstance(pid, int):
        raise TypeError(f"pid must be int, got {type(pid).__name__}")
    if pid <= 0:
        return None
    stdout = _command_stdout(command(["ps", "-p", str(pid), "-o", "rss="]))
    if stdout is None:
        return None
    try:
        rss_kib = float(stdout.strip())
    except ValueError:
        return None
    if not math.isfinite(rss_kib) or rss_kib < 0.0:
        return None
    return rss_kib / (1024.0 * 1024.0)


def disk_snapshot(path: Path, *, rounded: bool = True) -> dict[str, float]:
    usage = shutil.disk_usage(path)
    gib = 1024**3
    total_gib = usage.total / gib
    used_gib = usage.used / gib
    free_gib = usage.free / gib
    free_fraction = (usage.free / usage.total) if usage.total > 0 else 0.0
    if rounded:
        return {
            "total_gib": round(total_gib, 3),
            "used_gib": round(used_gib, 3),
            "free_gib": round(free_gib, 3),
            "free_fraction": free_fraction,
        }
    return {
        "total_gib": total_gib,
        "used_gib": used_gib,
        "free_gib": free_gib,
        "free_fraction": free_fraction,
    }


def raw_resource_snapshot(pid: int | None = None, *, timestamp: str | None = None) -> dict[str, Any]:
    if pid is not None:
        if isinstance(pid, bool) or not isinstance(pid, int):
            raise TypeError(f"pid must be int | None, got {type(pid).__name__}")
        if pid <= 0:
            raise ValueError(f"pid must be positive, got {pid}")
    snap: dict[str, Any] = {"time": timestamp or utc_now()}
    commands: list[tuple[str, list[str]]] = [
        ("vm_stat", ["vm_stat"]),
        ("swap", ["sysctl", "vm.swapusage"]),
        ("pressure", ["sysctl", "kern.memorystatus_vm_pressure_level"]),
    ]
    if pid is not None:
        commands.insert(0, ("process", ["ps", "-p", str(pid), "-o", "pid=,rss=,%cpu="]))
    for name, cmd in commands:
        try:
            snap[name] = subprocess.check_output(
                cmd, text=True, stderr=subprocess.STDOUT, timeout=15
            ).strip()
        except (OSError, subprocess.SubprocessError) as exc:
            snap[name] = f"unavailable:{type(exc).__name__}"
    return snap
