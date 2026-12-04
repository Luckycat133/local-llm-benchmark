"""Read macOS swap, memory pressure, RSS, and disk probes via diagnostic commands."""
from __future__ import annotations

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


def swap_gib(command: Command) -> float | None:
    result = command(["sysctl", "vm.swapusage"])
    return swap_used_gib(result.get("stdout", ""))


def free_percent(command: Command) -> float | None:
    result = command(["memory_pressure", "-Q"], timeout=15)
    match = re.search(r"free percentage:\s*([0-9.]+)%", result.get("stdout", ""))
    return float(match.group(1)) if match else None


def pressure_level(command: Command) -> int | None:
    result = command(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"])
    try:
        return int(result.get("stdout", ""))
    except ValueError:
        return None


def process_rss_gib(command: Command, pid: int) -> float | None:
    result = command(["ps", "-p", str(pid), "-o", "rss="])
    try:
        return float(result.get("stdout", "").strip()) / (1024.0 * 1024.0)
    except ValueError:
        return None


def disk_snapshot(path: Path, *, rounded: bool = True) -> dict[str, float]:
    usage = shutil.disk_usage(path)
    gib = 1024**3
    total_gib = usage.total / gib
    used_gib = usage.used / gib
    free_gib = usage.free / gib
    if rounded:
        return {
            "total_gib": round(total_gib, 3),
            "used_gib": round(used_gib, 3),
            "free_gib": round(free_gib, 3),
            "free_fraction": usage.free / usage.total,
        }
    return {
        "total_gib": total_gib,
        "used_gib": used_gib,
        "free_gib": free_gib,
        "free_fraction": usage.free / usage.total,
    }


def raw_resource_snapshot(pid: int | None = None, *, timestamp: str | None = None) -> dict[str, Any]:
    if pid is not None and (isinstance(pid, bool) or not isinstance(pid, int)):
        raise TypeError(f"pid must be int | None, got {type(pid).__name__}")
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
            snap[name] = subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT, timeout=15).strip()
        except (OSError, subprocess.SubprocessError) as exc:
            snap[name] = f"unavailable:{type(exc).__name__}"
    return snap
