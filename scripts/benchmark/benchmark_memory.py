"""Read macOS swap and memory pressure using a runner's diagnostic command."""

import re
from collections.abc import Callable

if __package__:
    from .benchmark_io import swap_used_gib
else:
    from benchmark_io import swap_used_gib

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
