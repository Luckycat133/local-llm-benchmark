#!/usr/bin/env python3
"""Bounded time-window MLX SPEED-Bench runner with clean Darkbloom pause/resume."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Shanghai")
ROOT = Path(__file__).resolve().parents[2]
BONSAI_DEMO = Path("/Users/jack/Documents/DevProjects/Bonsai-demo")
DEFAULT_PATH = "/Users/jack/.local/bin:/opt/homebrew/bin:/usr/local/bin:/Applications/Ollama.app/Contents/Resources:/usr/bin:/bin:/usr/sbin:/sbin"
os.environ["PATH"] = f"{DEFAULT_PATH}:{os.environ.get('PATH', '')}"
DARKBLOOM_BIN = Path.home() / ".darkbloom" / "Darkbloom.app" / "Contents" / "MacOS" / "darkbloom"
LAUNCH_AGENTS = Path.home() / "Library" / "LaunchAgents"
PROVIDER_PLIST = LAUNCH_AGENTS / "io.darkbloom.provider.plist"
WATCHDOG_PLIST = LAUNCH_AGENTS / "io.darkbloom.watchdog.plist"
SELF_PLIST = LAUNCH_AGENTS / "com.local-llm-benchmark.speedbench-window.plist"
VENV_PY = ROOT / ".venv" / "bin" / "python"

# Core comparable matrix first, then extended context tiers if time remains.
STAGES: list[tuple[str, list[tuple[str, int]]]] = [
    ("core", [("qualitative", 22), ("throughput_1k", 9), ("throughput_8k", 9)]),
    ("extended", [("throughput_2k", 9), ("throughput_16k", 9), ("throughput_32k", 9)]),
]


def _now() -> dt.datetime:
    return dt.datetime.now(TZ)


def _uid_domain() -> str:
    return f"gui/{os.getuid()}"


def _append_event(path: Path, payload: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def _write_state(path: Path, payload: dict[str, Any]) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _run_cmd(argv: list[str], timeout: float = 60.0) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return subprocess.CompletedProcess(argv, returncode=124, stdout=out, stderr=f"TimeoutExpired({timeout}s): {err}")


def _darkbloom_status_text() -> str:
    if not DARKBLOOM_BIN.exists():
        return ""
    res = _run_cmd([str(DARKBLOOM_BIN), "status"], timeout=60.0)
    return res.stdout or ""


def _darkbloom_in_flight(status_text: str) -> int:
    m = re.search(r"Answers in progress:\s*(\d+)", status_text)
    return int(m.group(1)) if m else 0


def pause_darkbloom(drain_timeout_s: int, deadline: dt.datetime, events_path: Path) -> bool:
    """Wait briefly for in-flight Darkbloom requests, then stop provider + watchdog cleanly."""
    was_loaded = "io.darkbloom.provider" in _run_cmd(["launchctl", "list"]).stdout or (
        "Daemon: running" in _darkbloom_status_text()
    )
    drain_deadline = min(deadline, _now() + dt.timedelta(seconds=drain_timeout_s))
    while _now() < drain_deadline:
        text = _darkbloom_status_text()
        if "Daemon: running" not in text:
            break
        in_flight = _darkbloom_in_flight(text)
        if in_flight == 0:
            break
        _append_event(events_path, {"event": "darkbloom_draining", "in_flight": in_flight, "time": _now().isoformat()})
        time.sleep(5)

    dom = _uid_domain()
    _run_cmd(["launchctl", "bootout", f"{dom}/io.darkbloom.watchdog"], timeout=15.0)
    if DARKBLOOM_BIN.exists():
        _run_cmd([str(DARKBLOOM_BIN), "stop"], timeout=30.0)
    _run_cmd(["launchctl", "bootout", f"{dom}/io.darkbloom.provider"], timeout=15.0)
    time.sleep(2)
    _append_event(events_path, {"event": "darkbloom_paused", "was_loaded": was_loaded, "time": _now().isoformat()})
    return was_loaded


def resume_darkbloom(events_path: Path) -> None:
    """Re-enable and bootstrap Darkbloom provider + watchdog launchd services."""
    dom = _uid_domain()
    for label, plist in (
        ("io.darkbloom.provider", PROVIDER_PLIST),
        ("io.darkbloom.watchdog", WATCHDOG_PLIST),
    ):
        _run_cmd(["launchctl", "enable", f"{dom}/{label}"], timeout=15.0)
        if plist.exists():
            _run_cmd(["launchctl", "bootstrap", dom, str(plist)], timeout=30.0)
    time.sleep(2)
    status = _darkbloom_status_text()
    _append_event(
        events_path,
        {
            "event": "darkbloom_resumed",
            "daemon_running": "Daemon: running" in status,
            "time": _now().isoformat(),
        },
    )


def _terminate_pgrp(proc: subprocess.Popen[Any] | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        proc.wait(timeout=15)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait(timeout=10)


def _unload_ollama(model: str = "inkling-2-mini:latest") -> None:
    _run_cmd(["ollama", "stop", model], timeout=30.0)


def _wait_mlx_server(base_url: str, proc: subprocess.Popen[Any], deadline: dt.datetime) -> str:
    while _now() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"start_mlx_server.sh exited unexpectedly with code {proc.returncode}")
        try:
            with urllib.request.urlopen(f"{base_url}/health", timeout=3.0) as resp:
                if resp.status == 200:
                    with urllib.request.urlopen(f"{base_url}/v1/models", timeout=3.0) as mresp:
                        data = json.load(mresp).get("data") or []
                        if data and data[0].get("id"):
                            return str(data[0]["id"])
                        return "Ternary-Bonsai-2.5-27B-mlx-2bit"
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            pass
        time.sleep(2)
    raise TimeoutError("Timed out waiting for mlx_vlm.server readiness")


def _run_bounded_command(
    cmd: list[str],
    *,
    log_file: Path,
    deadline: dt.datetime,
) -> tuple[int | None, bool]:
    """Run subprocess in its own process group until completion or hard deadline."""
    with log_file.open("a", encoding="utf-8") as handle:
        handle.write(f"\n=== START {' '.join(cmd)} @ {_now().isoformat()} ===\n")
        handle.flush()
        proc = subprocess.Popen(
            cmd,
            cwd=ROOT,
            stdout=handle,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        while proc.poll() is None:
            if _now() >= deadline:
                handle.write(f"\n=== DEADLINE REACHED ({deadline.isoformat()}), STOPPING CHILD ===\n")
                handle.flush()
                _terminate_pgrp(proc)
                return proc.returncode, True
            time.sleep(min(2.0, max(0.2, (deadline - _now()).total_seconds())))
        return proc.returncode, False


def _run_stage_for_model(
    *,
    model_key: str,
    stage_name: str,
    splits: list[tuple[str, int]],
    stamp: str,
    run_root: Path,
    deadline: dt.datetime,
    events_path: Path,
) -> bool:
    """Run one stage of SPEED-Bench splits for a single MLX model. Returns True if hit deadline."""
    if _now() >= deadline:
        return True

    mlx_proc: subprocess.Popen[Any] | None = None
    try:
        if model_key == "inkling":
            for cfg, num in splits:
                if _now() >= deadline:
                    return True
                run_id = f"sb-{stamp}-inkling-mlx-{cfg}"
                cmd = [
                    str(VENV_PY),
                    str(ROOT / "scripts/benchmark/q4_optiq_speed.py"),
                    "--run-id",
                    run_id,
                    "--backend",
                    "ollama",
                    "--model",
                    "inkling-2-mini:latest",
                    "--config",
                    cfg,
                    "--quick",
                    "--num-samples",
                    str(num),
                    "--keep-alive",
                    "5m",
                ]
                _append_event(events_path, {"event": "split_start", "model": "inkling-2-mini:latest", "stage": stage_name, "config": cfg, "run_id": run_id, "time": _now().isoformat()})
                rc, timed_out = _run_bounded_command(cmd, log_file=run_root / f"{run_id}.log", deadline=deadline)
                _append_event(events_path, {"event": "split_end", "model": "inkling-2-mini:latest", "config": cfg, "run_id": run_id, "returncode": rc, "deadline_hit": timed_out, "time": _now().isoformat()})
                if timed_out:
                    return True
        elif model_key == "bonsai25_mlx":
            env = os.environ.copy()
            env["BONSAI_MODEL"] = "27B"
            env["BONSAI_FAMILY"] = "bonsai25"
            env["PORT"] = "8081"
            srv_log = (run_root / f"mlx-server-{stage_name}.log").open("a", encoding="utf-8")
            try:
                mlx_proc = subprocess.Popen(
                    ["/bin/sh", str(BONSAI_DEMO / "scripts" / "start_mlx_server.sh")],
                    cwd=BONSAI_DEMO,
                    env=env,
                    stdout=srv_log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
                model_id = _wait_mlx_server("http://127.0.0.1:8081", mlx_proc, min(deadline, _now() + dt.timedelta(minutes=5)))
                _append_event(events_path, {"event": "mlx_server_ready", "model_id": model_id, "stage": stage_name, "time": _now().isoformat()})
                for cfg, num in splits:
                    if _now() >= deadline:
                        return True
                    run_id = f"sb-{stamp}-bonsai25-mlx-{cfg}"
                    cmd = [
                        str(VENV_PY),
                        str(ROOT / "scripts/benchmark/bonsai_speed.py"),
                        "--run-id",
                        run_id,
                        "--backend",
                        "llama-server",
                        "--base-url",
                        "http://127.0.0.1:8081",
                        "--model",
                        model_id,
                        "--config",
                        cfg,
                        "--quick",
                        "--num-samples",
                        str(num),
                    ]
                    _append_event(events_path, {"event": "split_start", "model": model_id, "stage": stage_name, "config": cfg, "run_id": run_id, "time": _now().isoformat()})
                    rc, timed_out = _run_bounded_command(cmd, log_file=run_root / f"{run_id}.log", deadline=deadline)
                    _append_event(events_path, {"event": "split_end", "model": model_id, "config": cfg, "run_id": run_id, "returncode": rc, "deadline_hit": timed_out, "time": _now().isoformat()})
                    if timed_out:
                        return True
            finally:
                _terminate_pgrp(mlx_proc)
                srv_log.close()
    finally:
        if model_key == "inkling":
            _unload_ollama("inkling-2-mini:latest")
        else:
            _terminate_pgrp(mlx_proc)
    return False


def _cleanup_self_plist() -> None:
    if SELF_PLIST.exists():
        _run_cmd(["launchctl", "bootout", f"{_uid_domain()}/com.local-llm-benchmark.speedbench-window"], timeout=10.0)
        SELF_PLIST.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deadline", default="2026-11-27T11:58:00+08:00", help="ISO cutoff time before Darkbloom resumes by 12:00")
    parser.add_argument("--drain-timeout", type=int, default=180, help="Seconds to wait for in-flight Darkbloom answers before stopping")
    parser.add_argument("--stamp", default="20261127")
    parser.add_argument("--cleanup-plist", action="store_true", help="Remove one-shot LaunchAgent after completion")
    parser.add_argument("--plan", action="store_true", help="Print offline execution plan and exit")
    args = parser.parse_args(argv)

    deadline = dt.datetime.fromisoformat(args.deadline)
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=TZ)

    plan_doc = {
        "mode": "offline_plan",
        "window_cutoff": deadline.isoformat(),
        "resume_darkbloom_before": "2026-11-27T12:00:00+08:00",
        "models_mlx_only": [
            {"name": "inkling-2-mini:latest", "backend": "ollama-mlx", "endpoint": "http://127.0.0.1:11434", "mtp": True},
            {"name": "Ternary-Bonsai-2.5-27B-mlx-2bit", "backend": "mlx_vlm.server", "endpoint": "http://127.0.0.1:8081", "mtp": False},
        ],
        "stages": [
            {"stage": name, "splits": [{"config": c, "num_samples": n} for c, n in items]}
            for name, items in STAGES
        ],
        "run_root": str(ROOT / "runs" / f"mlx-speedbench-window-{args.stamp}"),
        "network_requests": 0,
    }
    if args.plan:
        print(json.dumps(plan_doc, ensure_ascii=False, indent=2))
        return 0

    run_root = ROOT / "runs" / f"mlx-speedbench-window-{args.stamp}"
    run_root.mkdir(parents=True, exist_ok=True)
    state_path = run_root / "state.json"
    events_path = run_root / "events.jsonl"
    _write_state(state_path, {"status": "started", "deadline": deadline.isoformat(), "started_at": _now().isoformat()})
    _append_event(events_path, {"event": "window_started", "deadline": deadline.isoformat(), "time": _now().isoformat()})

    def handle_sigterm(signum, frame):
        raise KeyboardInterrupt(f"Signal {signum} received")

    signal.signal(signal.SIGTERM, handle_sigterm)

    was_darkbloom_loaded = True
    try:
        _unload_ollama("inkling-2-mini:latest")
        was_darkbloom_loaded = pause_darkbloom(args.drain_timeout, deadline, events_path)
        hit_deadline = False
        for stage_name, splits in STAGES:
            for model_key in ("inkling", "bonsai25_mlx"):
                if _now() >= deadline:
                    hit_deadline = True
                    break
                hit_deadline = _run_stage_for_model(
                    model_key=model_key,
                    stage_name=stage_name,
                    splits=splits,
                    stamp=args.stamp,
                    run_root=run_root,
                    deadline=deadline,
                    events_path=events_path,
                )
                if hit_deadline:
                    break
            if hit_deadline:
                break
        _write_state(
            state_path,
            {
                "status": "stopped_at_deadline" if hit_deadline else "complete",
                "finished_at": _now().isoformat(),
                "deadline": deadline.isoformat(),
            },
        )
    except BaseException as exc:
        _append_event(events_path, {"event": "window_error", "error": f"{type(exc).__name__}: {exc}", "time": _now().isoformat()})
        _write_state(state_path, {"status": "error", "error": f"{type(exc).__name__}: {exc}", "finished_at": _now().isoformat()})
        raise
    finally:
        try:
            _unload_ollama("inkling-2-mini:latest")
        except Exception:
            pass
        if was_darkbloom_loaded:
            try:
                resume_darkbloom(events_path)
            except Exception as exc:
                _append_event(events_path, {"event": "darkbloom_resume_error", "error": f"{type(exc).__name__}: {exc}", "time": _now().isoformat()})
        if args.cleanup_plist:
            try:
                _cleanup_self_plist()
            except Exception:
                pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
