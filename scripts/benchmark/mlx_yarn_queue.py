#!/usr/bin/env python3
"""Wait for native 256K, then run the bounded YaRN 2x and 4x suites."""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[2]
CONTROL = ROOT / "runs" / "_qwen38-mlx-yarn"
STATE = CONTROL / "queue-state.json"
PID_PATH = CONTROL / "queue.pid"
PYTHON = Path("/Users/jack/.local/share/uv/tools/mlx-lm/bin/python")
RUNNER = ROOT / "scripts" / "benchmark" / "mlx_four_point_eval.py"
NATIVE_STATE = ROOT / "runs" / "qwen38-mlx-8bit-four-point-20260906" / "state.json"
LOCAL_TIMEZONE = ZoneInfo("Asia/Shanghai")
DAY_START_HOUR = 9
DAY_END_HOUR = 22
STAGES = [
    ("yarn2", ROOT / "configs" / "qwen38_mlx_yarn2_decay.json", "qwen38-mlx-8bit-yarn2-decay-20260906", 9 * 1800),
    ("yarn4", ROOT / "configs" / "qwen38_mlx_yarn4_1m.json", "qwen38-mlx-8bit-yarn4-1m-20260906", 8 * 3600),
]


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def read_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def daylight_window(now: dt.datetime, required_seconds: int) -> dict[str, Any]:
    if now.tzinfo is None:
        raise ValueError("daylight estimate requires a timezone-aware datetime")
    local_now = now.astimezone(LOCAL_TIMEZONE)
    day_start = local_now.replace(hour=DAY_START_HOUR, minute=0, second=0, microsecond=0)
    day_end = local_now.replace(hour=DAY_END_HOUR, minute=0, second=0, microsecond=0)
    available_seconds = max(0, int((day_end - local_now).total_seconds()))
    eligible = local_now >= day_start and available_seconds >= required_seconds
    next_start = day_start if local_now < day_start else day_start + dt.timedelta(days=1)
    return {
        "eligible": eligible,
        "available_seconds": available_seconds,
        "next_start": next_start,
    }


def write_state(**updates: Any) -> dict[str, Any]:
    value = read_json(STATE) if STATE.exists() else {
        "schema_version": 1,
        "created_at": utc_now(),
        "status": "planned",
        "completed_stages": [],
    }
    value.update(updates)
    value["updated_at"] = utc_now()
    temp = STATE.with_suffix(".tmp")
    CONTROL.mkdir(parents=True, exist_ok=True)
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, STATE)
    return value


class Queue:
    def __init__(self) -> None:
        self.stop_requested = False
        self.stop_event = threading.Event()
        self.child: subprocess.Popen[Any] | None = None
        signal.signal(signal.SIGINT, self.stop)
        signal.signal(signal.SIGTERM, self.stop)

    def stop(self, _signum: int, _frame: Any) -> None:
        self.stop_requested = True
        self.stop_event.set()
        if self.child and self.child.poll() is None:
            self.child.send_signal(signal.SIGINT)

    def wait_for_native(self) -> None:
        while not self.stop_requested:
            if NATIVE_STATE.exists():
                native = read_json(NATIVE_STATE)
                if native.get("status") == "complete":
                    return
                if native.get("status") in {"failed", "safety_stop"}:
                    raise RuntimeError(f"native run ended as {native.get('status')}")
            write_state(
                status="waiting_native",
                current_stage="native-256k",
                current_run_id=None,
                error=None,
                returncode=None,
            )
            self.stop_event.wait(30)
        raise InterruptedError("queue stop requested while waiting for native run")

    def wait_for_daylight_window(self, stage: str, required_seconds: int) -> None:
        while not self.stop_requested:
            now = dt.datetime.now(LOCAL_TIMEZONE)
            window = daylight_window(now, required_seconds)
            if window["eligible"]:
                write_state(
                    status="ready_for_stage",
                    current_stage=stage,
                    estimated_required_seconds=required_seconds,
                    available_daylight_seconds=window["available_seconds"],
                    estimate_checked_at=utc_now(),
                )
                return

            write_state(
                status="deferred_for_daylight",
                current_stage=stage,
                estimated_required_seconds=required_seconds,
                available_daylight_seconds=window["available_seconds"],
                next_eligible_at=window["next_start"].isoformat(),
                estimate_checked_at=utc_now(),
            )
            self.stop_event.wait(30)
        raise InterruptedError(f"queue stop requested while deferring {stage}")

    def run(self) -> None:
        CONTROL.mkdir(parents=True, exist_ok=True)
        PID_PATH.write_text(f"{os.getpid()}\n", encoding="utf-8")
        try:
            self.wait_for_native()
            completed = set(write_state().get("completed_stages", []))
            for name, config, run_id, required_seconds in STAGES:
                if name in completed:
                    continue
                if self.stop_requested:
                    raise InterruptedError("queue stop requested")
                self.wait_for_daylight_window(name, required_seconds)
                args = [str(PYTHON), str(RUNNER), "run", "--config", str(config), "--run-id", run_id]
                if (ROOT / "runs" / run_id).exists():
                    args.append("--resume")
                write_state(
                    status="running",
                    current_stage=name,
                    current_run_id=run_id,
                    error=None,
                    returncode=None,
                )
                self.child = subprocess.Popen(args)
                returncode = self.child.wait()
                self.child = None
                if returncode == 130 and self.stop_requested:
                    raise InterruptedError(f"stopped during {name}")
                if returncode != 0:
                    write_state(status="failed", current_stage=name, returncode=returncode)
                    raise RuntimeError(f"{name} exited with {returncode}")
                completed.add(name)
                write_state(
                    completed_stages=sorted(completed),
                    current_stage=None,
                    current_run_id=None,
                )
            write_state(
                status="complete",
                current_stage=None,
                current_run_id=None,
                completed_at=utc_now(),
                error=None,
                returncode=None,
            )
        except InterruptedError:
            write_state(status="paused", paused_at=utc_now())
            raise
        except Exception as exc:
            write_state(
                status="failed",
                failed_at=utc_now(),
                error=f"{type(exc).__name__}: {exc}",
            )
            raise
        finally:
            with contextlib.suppress(FileNotFoundError):
                if PID_PATH.read_text(encoding="utf-8").strip() == str(os.getpid()):
                    PID_PATH.unlink()


def stop_queue() -> int:
    if not PID_PATH.exists():
        print("YaRN queue is not active")
        return 0
    pid = int(PID_PATH.read_text().strip())
    try:
        process = subprocess.run(
            ["ps", "-p", str(pid), "-o", "command="],
            text=True,
            capture_output=True,
            check=False,
        )
        if process.returncode != 0:
            PID_PATH.unlink(missing_ok=True)
            print(f"stale queue PID {pid}")
            return 0
        command_line = process.stdout.strip()
        if "mlx_yarn_queue.py" not in command_line:
            raise RuntimeError(f"refusing to signal unexpected PID {pid}: {command_line}")
        os.kill(pid, signal.SIGINT)
    except ProcessLookupError:
        PID_PATH.unlink(missing_ok=True)
        print(f"stale queue PID {pid}")
        return 0
    print(f"sent SIGINT to YaRN queue PID {pid}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("run", "status", "stop"))
    args = parser.parse_args()
    if args.action == "status":
        print(json.dumps(read_json(STATE) if STATE.exists() else {"status": "not_created"}, ensure_ascii=False, indent=2))
        return 0
    if args.action == "stop":
        return stop_queue()
    Queue().run()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except InterruptedError as exc:
        print(f"paused: {exc}", file=sys.stderr)
        raise SystemExit(130)
    except Exception as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
