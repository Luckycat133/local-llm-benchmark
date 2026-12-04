#!/usr/bin/env python3
"""Conservatively guard a running long-context boundary case."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import signal
import subprocess
import time
from pathlib import Path
from typing import Any

if __package__:
    from .benchmark_io import has_case_event
    from .benchmark import (
        ROOT,
        append_jsonl,
        atomic_json,
        memory_free_percent,
        memory_pressure_level,
        parse_swap_gib,
        read_json,
        utc_now,
    )
else:
    from benchmark_io import has_case_event
    from benchmark import (
        ROOT,
        append_jsonl,
        atomic_json,
        memory_free_percent,
        memory_pressure_level,
        parse_swap_gib,
        read_json,
        utc_now,
    )


def process_exists(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def event_exists(results: Path, event: str, case_id: str) -> bool:
    return has_case_event(results, case_id, event)


def stop_case(
    run: Path, pid: int, case_id: str, model: str, reason: str, sample: dict[str, Any]
) -> None:
    if process_exists(pid):
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGINT)
        deadline = time.monotonic() + 10
        while process_exists(pid) and time.monotonic() < deadline:
            time.sleep(0.25)
    if process_exists(pid):
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGSTOP)
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGKILL)
    subprocess.run(["ollama", "stop", model], check=False, capture_output=True)
    now = utc_now()
    results = run / "results.jsonl"
    if not event_exists(results, "case_end", case_id):
        append_jsonl(
            results,
            {
                "event": "case_end",
                "timestamp": now,
                "phase": "input_memory_boundary",
                "case_id": case_id,
                "status": "safety_stop",
                "error_type": "PracticalUsabilityGuard",
                "error": reason,
                "first_chunk_seen": event_exists(results, "input_first_chunk", case_id),
                "guard_sample": sample,
            },
        )
    state = read_json(run / "state.json")
    state.update(
        {
            "run_status": "safety_stop",
            "stopped_at": now,
            "stopped_case": case_id,
            "stop_reason": reason,
            "current_case": None,
            "current_phase": None,
            "model_unload": {"requested": True, "method": "ollama stop"},
        }
    )
    atomic_json(run / "state.json", state)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--case-id", required=True)
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--interval-seconds", type=int, default=15)
    parser.add_argument("--free-percent-floor", type=float, default=7)
    parser.add_argument("--pressure-floor", type=int, default=2)
    parser.add_argument("--probe-latency-seconds", type=float, default=2)
    parser.add_argument("--consecutive", type=int, default=3)
    parser.add_argument("--first-token-timeout-seconds", type=int, default=28800)
    args = parser.parse_args()

    run = ROOT / "runs" / args.run_id
    environment = read_json(run / "environment.json")
    model = str(environment["config"]["model"])
    results = run / "results.jsonl"
    log = run / "boundary_guard.jsonl"
    started = time.monotonic()
    counters = {"free": 0, "pressure": 0, "latency": 0}
    print(
        f"Guarding {args.case_id}; pid={args.pid}; interval={args.interval_seconds}s",
        flush=True,
    )
    while process_exists(args.pid):
        probe_started = time.monotonic()
        free = memory_free_percent()
        pressure = memory_pressure_level()
        swap = parse_swap_gib()
        probe_seconds = time.monotonic() - probe_started
        first_chunk = event_exists(results, "input_first_chunk", args.case_id)
        terminal = event_exists(results, "case_end", args.case_id)
        sample = {
            "event": "guard_sample",
            "timestamp": utc_now(),
            "case_id": args.case_id,
            "memory_free_percent": free,
            "memory_pressure_level": pressure,
            "swap_used_gib": swap,
            "probe_seconds": probe_seconds,
            "first_chunk_seen": first_chunk,
        }
        append_jsonl(log, sample)
        if terminal:
            print("Case reached a terminal record; guard exiting", flush=True)
            return 0
        counters["free"] = counters["free"] + 1 if free is not None and free <= args.free_percent_floor else 0
        counters["pressure"] = counters["pressure"] + 1 if pressure is not None and pressure >= args.pressure_floor else 0
        counters["latency"] = counters["latency"] + 1 if probe_seconds >= args.probe_latency_seconds else 0
        reason = None
        if counters["free"] >= args.consecutive:
            reason = f"free memory <= {args.free_percent_floor}% for {args.consecutive} samples"
        elif counters["pressure"] >= args.consecutive:
            reason = f"memory pressure >= {args.pressure_floor} for {args.consecutive} samples"
        elif counters["latency"] >= args.consecutive:
            reason = f"health probe >= {args.probe_latency_seconds}s for {args.consecutive} samples"
        elif not first_chunk and time.monotonic() - started >= args.first_token_timeout_seconds:
            reason = f"no first token after {args.first_token_timeout_seconds}s guard window"
        if reason:
            print(f"Guard stop: {reason}", flush=True)
            stop_case(run, args.pid, args.case_id, model, reason, sample)
            return 2
        time.sleep(args.interval_seconds)
    print("Benchmark process exited; guard exiting", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
