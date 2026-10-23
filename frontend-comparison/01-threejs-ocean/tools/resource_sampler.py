#!/usr/bin/env python3
"""Sample Ollama and macOS resource state while a frontend Agent runs."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import signal
import subprocess
import time
import urllib.request
from pathlib import Path


STOP = False
IGNORED = {"node_modules", ".git", "dist"}


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def command(*args: str) -> str:
    result = subprocess.run(args, text=True, capture_output=True, check=False)
    return result.stdout.strip()


def manifest(root: Path) -> dict[str, str]:
    rows: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file() or any(part in IGNORED for part in path.parts):
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        rows[str(path.relative_to(root))] = digest
    return rows


def ollama_ps() -> dict:
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/ps", timeout=3) as response:
            return json.loads(response.read())
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}


def snapshot(root: Path, baseline: dict[str, str], started: float) -> dict:
    pressure_text = command("memory_pressure", "-Q")
    free_match = re.search(r"free percentage:\s*([0-9.]+)%", pressure_text)
    pressure = command("sysctl", "-n", "kern.memorystatus_vm_pressure_level")
    swap_text = command("sysctl", "-n", "vm.swapusage")
    swap_match = re.search(r"used = ([0-9.]+)M", swap_text)
    current = manifest(root)
    changed = sorted(
        name for name in set(baseline) | set(current) if baseline.get(name) != current.get(name)
    )
    return {
        "timestamp": utc_now(),
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "memory_free_percent": float(free_match.group(1)) if free_match else None,
        "memory_pressure_level": int(pressure) if pressure.isdigit() else None,
        "swap_used_gib": float(swap_match.group(1)) / 1024 if swap_match else None,
        "ollama_ps": ollama_ps(),
        "changed_files": changed,
        "changed_file_count": len(changed),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--interval", type=float, default=5)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    baseline = manifest(args.workspace)
    started_at = utc_now()
    started = time.monotonic()
    first_change_at = None
    samples = 0

    def stop(_signum: int, _frame: object) -> None:
        global STOP
        STOP = True

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    with args.output.open("a", encoding="utf-8") as handle:
        while not STOP:
            row = snapshot(args.workspace, baseline, started)
            samples += 1
            if first_change_at is None and row["changed_file_count"]:
                first_change_at = row["timestamp"]
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            handle.flush()
            time.sleep(max(1, args.interval))

    final = snapshot(args.workspace, baseline, started)
    summary = {
        "started_at": started_at,
        "completed_at": utc_now(),
        "wall_seconds": final["elapsed_seconds"],
        "sample_count": samples,
        "first_effective_file_change_at": first_change_at,
        "final_changed_files": final["changed_files"],
    }
    args.summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
