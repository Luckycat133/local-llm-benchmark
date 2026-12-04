#!/usr/bin/env python3
"""Stop a benchmark safely after a durable terminal case record appears."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import signal
import subprocess
import time
from pathlib import Path

if __package__:
    from .benchmark import OllamaClient, append_jsonl, atomic_json, read_json, utc_now
else:
    from benchmark import OllamaClient, append_jsonl, atomic_json, read_json, utc_now


ROOT = Path(__file__).resolve().parent.parent.parent


def process_command(pid: int) -> str | None:
    completed = subprocess.run(
        ["ps", "-p", str(pid), "-o", "command="],
        text=True,
        capture_output=True,
        check=False,
    )
    command = completed.stdout.strip()
    return command or None


def find_terminal_cases(results: Path, case_id: str) -> list[dict]:
    if not results.exists():
        return []
    found: list[dict] = []
    with results.open(encoding="utf-8") as handle:
        for line in handle:
            with contextlib.suppress(json.JSONDecodeError):
                row = json.loads(line)
                if row.get("event") == "case_end" and row.get("case_id") == case_id:
                    found.append(row)
    return found


def find_terminal_case(
    results: Path, case_id: str, after_count: int = 0
) -> dict | None:
    found = find_terminal_cases(results, case_id)
    return found[-1] if len(found) > after_count else None


def unload_model(config: dict) -> dict:
    client = OllamaClient(
        config["ollama_host"],
        int(config["ollama_port"]),
        180,
    )
    outcome: dict = {"requested": True}
    try:
        client.post(
            "/api/generate",
            {"model": config["model"], "keep_alive": 0},
            timeout=180,
        )
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            models = client.get("/api/ps", timeout=15).get("models", [])
            if not any(
                model.get("name") == config["model"]
                or model.get("model") == config["model"]
                for model in models
            ):
                outcome.update({"unloaded": True, "finished_at": utc_now()})
                return outcome
            time.sleep(2)
        outcome.update({"unloaded": False, "error": "model remained loaded after 180s"})
    except Exception as exc:
        outcome.update({"unloaded": False, "error": f"{type(exc).__name__}: {exc}"})
    return outcome


def stop_benchmark(pid: int, run_id: str) -> None:
    command = process_command(pid)
    if command and run_id in command and "benchmark.py" in command:
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGSTOP)
        time.sleep(0.5)
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGKILL)
    elif command:
        raise SystemExit(
            f"refusing to stop pid {pid}; unexpected command: {command}"
        )


def finish_after_target(
    run: Path,
    state_path: Path,
    results: Path,
    config: dict,
    run_id: str,
    case_id: str,
    pid: int,
    terminal: dict,
) -> int:
    stop_benchmark(pid, run_id)
    unload = unload_model(config)
    state = read_json(state_path)
    completed = set(state.get("completed_case_ids", []))
    completed.add(case_id)
    state.update(
        {
            "run_status": "stopped_by_user",
            "stopped_at": utc_now(),
            "stopped_after_case": case_id,
            "stop_case_status": terminal.get("status"),
            "current_case": None,
            "current_phase": None,
            "completed_case_ids": sorted(completed),
            "model_unload": unload,
        }
    )
    atomic_json(state_path, state)
    event = {
        "event": "run_stopped",
        "timestamp": utc_now(),
        "reason": "user_requested_stop_after_case",
        "case_id": case_id,
        "case_status": terminal.get("status"),
        "model_unload": unload,
    }
    append_jsonl(results, event)
    with (run / "terminal.log").open("a", encoding="utf-8") as handle:
        handle.write(
            f"\n[{event['timestamp']}] stopped after {case_id}; "
            f"case_status={terminal.get('status')}; model_unload={unload}\n"
        )
    print(json.dumps(event, ensure_ascii=False), flush=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--case-id", required=True)
    parser.add_argument("--pid", required=True, type=int)
    parser.add_argument("--timeout-seconds", type=int, default=21600)
    parser.add_argument("--target-grace-seconds", type=int, default=3600)
    parser.add_argument("--poll-interval-seconds", type=float, default=1.0)
    parser.add_argument(
        "--require-new-terminal",
        action="store_true",
        help="ignore terminal records for this case that existed when the watcher started",
    )
    args = parser.parse_args()

    run = ROOT / "runs" / args.run_id
    results = run / "results.jsonl"
    state_path = run / "state.json"
    environment = read_json(run / "environment.json")
    config = environment["config"]
    deadline = (
        None
        if args.timeout_seconds == 0
        else time.monotonic() + args.timeout_seconds
    )
    initial_terminal_count = (
        len(find_terminal_cases(results, args.case_id))
        if args.require_new_terminal
        else 0
    )

    print(
        f"Watching {args.case_id}; benchmark pid={args.pid}; timeout={args.timeout_seconds}s",
        flush=True,
    )
    while deadline is None or time.monotonic() < deadline:
        terminal = find_terminal_case(
            results, args.case_id, after_count=initial_terminal_count
        )
        if terminal is not None:
            return finish_after_target(
                run,
                state_path,
                results,
                config,
                args.run_id,
                args.case_id,
                args.pid,
                terminal,
            )

        if process_command(args.pid) is None:
            raise SystemExit(
                f"benchmark pid {args.pid} exited before {args.case_id} completed"
            )
        time.sleep(args.poll_interval_seconds)

    state = read_json(state_path)
    if state.get("current_case") == args.case_id:
        print(
            f"Deadline reached during {args.case_id}; granting "
            f"{args.target_grace_seconds}s to finish",
            flush=True,
        )
        grace_deadline = time.monotonic() + args.target_grace_seconds
        while time.monotonic() < grace_deadline:
            terminal = find_terminal_case(
                results, args.case_id, after_count=initial_terminal_count
            )
            if terminal is not None:
                return finish_after_target(
                    run,
                    state_path,
                    results,
                    config,
                    args.run_id,
                    args.case_id,
                    args.pid,
                    terminal,
                )
            if process_command(args.pid) is None:
                break
            time.sleep(args.poll_interval_seconds)

    stop_benchmark(args.pid, args.run_id)

    unload = unload_model(config)
    state = read_json(state_path)
    interrupted_case = state.get("current_case")
    state.update(
        {
            "run_status": "stopped_by_user_deadline",
            "stopped_at": utc_now(),
            "stopped_before_case": args.case_id,
            "interrupted_case": interrupted_case,
            "current_case": None,
            "current_phase": None,
            "model_unload": unload,
        }
    )
    atomic_json(state_path, state)
    event = {
        "event": "run_stopped",
        "timestamp": utc_now(),
        "reason": "user_deadline_before_target_completed",
        "target_case_id": args.case_id,
        "interrupted_case": interrupted_case,
        "model_unload": unload,
    }
    append_jsonl(results, event)
    with (run / "terminal.log").open("a", encoding="utf-8") as handle:
        handle.write(
            f"\n[{event['timestamp']}] deadline stop before {args.case_id}; "
            f"interrupted_case={interrupted_case}; model_unload={unload}\n"
        )
    print(json.dumps(event, ensure_ascii=False), flush=True)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
