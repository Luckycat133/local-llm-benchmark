#!/usr/bin/env python3
"""Config-driven bounded time-window MLX SPEED-Bench runner with clean Darkbloom pause/resume.

Reads model definitions and stage splits from ``configs/mlx_speedbench_profiles.json``,
invokes the unified ``tune_mlx_model.py`` tuner, and executes splits via ``speedbench.py``.
"""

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

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from tune_mlx_model import (  # noqa: E402
    DEFAULT_PROFILES_PATH,
    build_runtime_path,
    load_profiles_registry,
    resolve_template_str,
)

TZ = ZoneInfo("Asia/Shanghai")
ROOT = Path(__file__).resolve().parents[2]
os.environ["PATH"] = build_runtime_path()
DARKBLOOM_BIN = Path.home() / ".darkbloom" / "Darkbloom.app" / "Contents" / "MacOS" / "darkbloom"
LAUNCH_AGENTS = Path.home() / "Library" / "LaunchAgents"
PROVIDER_PLIST = LAUNCH_AGENTS / "io.darkbloom.provider.plist"
WATCHDOG_PLIST = LAUNCH_AGENTS / "io.darkbloom.watchdog.plist"
SELF_PLIST = LAUNCH_AGENTS / "com.local-llm-benchmark.speedbench-window.plist"
VENV_PY = ROOT / ".venv" / "bin" / "python"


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


def pause_darkbloom(drain_timeout_s: int, deadline: dt.datetime | None, events_path: Path) -> bool:
    """Wait briefly for in-flight Darkbloom requests, then stop provider + watchdog cleanly."""
    was_loaded = "io.darkbloom.provider" in _run_cmd(["launchctl", "list"]).stdout or (
        "Daemon: running" in _darkbloom_status_text()
    )
    drain_deadline = _now() + dt.timedelta(seconds=drain_timeout_s)
    if deadline is not None:
        drain_deadline = min(deadline, drain_deadline)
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


def _unload_ollama(model: str) -> None:
    _run_cmd(["ollama", "stop", model], timeout=30.0)


def _wait_http_server(base_url: str, proc: subprocess.Popen[Any], fallback_model: str, deadline: dt.datetime) -> str:
    while _now() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"managed server exited unexpectedly with code {proc.returncode}")
        try:
            with urllib.request.urlopen(f"{base_url}/health", timeout=3.0) as resp:
                if resp.status == 200:
                    with urllib.request.urlopen(f"{base_url}/v1/models", timeout=3.0) as mresp:
                        data = json.load(mresp).get("data") or []
                        if data and data[0].get("id"):
                            return str(data[0]["id"])
                        return fallback_model
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            pass
        time.sleep(2)
    raise TimeoutError(f"Timed out waiting for managed server at {base_url}")


def _run_bounded_command(
    cmd: list[str],
    *,
    log_file: Path,
    deadline: dt.datetime | None,
) -> tuple[int | None, bool]:
    """Run subprocess in its own process group until completion or optional hard deadline."""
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
            if deadline is not None and _now() >= deadline:
                handle.write(f"\n=== DEADLINE REACHED ({deadline.isoformat()}), STOPPING CHILD ===\n")
                handle.flush()
                _terminate_pgrp(proc)
                return proc.returncode, True
            sleep_s = 2.0 if deadline is None else min(2.0, max(0.2, (deadline - _now()).total_seconds()))
            time.sleep(sleep_s)
        return proc.returncode, False


def _ensure_profile_tuned(
    *,
    profile_name: str,
    profile: dict[str, Any],
    profiles_file: Path,
    stamp: str,
    run_root: Path,
    deadline: dt.datetime | None,
    events_path: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run unified tune_mlx_model.py once per profile+stamp if scorecard is absent."""
    tune_run_id = f"tune-{profile_name}-{stamp}"
    scorecard_path = ROOT / "runs" / tune_run_id / "tuning_scorecard.json"
    default_sampler = dict(profile.get("native_sampler") or {})
    if profile["backend"] == "ollama":
        default_runtime = dict(profile.get("ollama_runtime_defaults") or {"num_ctx": profile.get("context_tokens", 262144), "num_batch": 1024})
    else:
        default_runtime = {
            "num_ctx": int(profile.get("context_tokens", 262144)),
            "block_size": (profile.get("mtp") or {}).get("default_block_size"),
        }

    if not scorecard_path.exists():
        cmd = [
            str(VENV_PY),
            str(ROOT / "scripts/benchmark/tune_mlx_model.py"),
            "--profiles-file",
            str(profiles_file),
            "--profile",
            profile_name,
            "--run-id",
            tune_run_id,
        ]
        if (profile.get("tuning_sweep") or {}).get("apply_on_window_tune"):
            cmd.append("--apply")
        _append_event(events_path, {"event": "profile_tuning_start", "profile": profile_name, "run_id": tune_run_id, "time": _now().isoformat()})
        rc, timed_out = _run_bounded_command(cmd, log_file=run_root / f"{tune_run_id}.log", deadline=deadline)
        _append_event(events_path, {"event": "profile_tuning_end", "profile": profile_name, "run_id": tune_run_id, "returncode": rc, "deadline_hit": timed_out, "time": _now().isoformat()})
        if timed_out or rc != 0:
            return default_runtime, default_sampler

    doc = json.loads(scorecard_path.read_text(encoding="utf-8"))
    runtime = doc.get("recommended_runtime") or default_runtime
    if "block_size" not in runtime and "recommended_mtp" in doc:
        runtime = {**runtime, "block_size": doc["recommended_mtp"].get("block_size")}
    sampler = doc.get("recommended_sampler") or default_sampler
    return runtime, sampler


def _build_speedbench_cmd(
    *,
    profile: dict[str, Any],
    model_id: str,
    run_id: str,
    cfg: str,
    num_samples: int,
    max_out: int,
    runtime: dict[str, Any],
    sampler: dict[str, Any],
) -> list[str]:
    cmd = [
        str(VENV_PY),
        str(ROOT / "scripts/benchmark/speedbench.py"),
        "--run-id",
        run_id,
        "--backend",
        str(profile["backend"]),
        "--base-url",
        str(profile["base_url"]),
        "--model",
        model_id,
        "--config",
        cfg,
        "--quick",
        "--num-samples",
        str(num_samples),
        "--output-tokens",
        str(max_out),
    ]
    for flag, key in (
        ("--temperature", "temperature"),
        ("--top-p", "top_p"),
        ("--top-k", "top_k"),
        ("--min-p", "min_p"),
        ("--repeat-penalty", "repeat_penalty"),
        ("--presence-penalty", "presence_penalty"),
    ):
        if key in sampler and sampler[key] is not None:
            cmd.extend([flag, str(sampler[key])])
    if profile["backend"] == "ollama":
        if runtime.get("num_ctx"):
            cmd.extend(["--num-ctx", str(runtime["num_ctx"])])
        if runtime.get("num_batch"):
            cmd.extend(["--num-batch", str(runtime["num_batch"])])
        if profile.get("keep_alive"):
            cmd.extend(["--keep-alive", str(profile["keep_alive"])])
    elif profile.get("reasoning_effort_default"):
        cmd.extend(["--reasoning-effort", str(profile["reasoning_effort_default"])])
    if (ROOT / "runs" / run_id).exists():
        cmd.append("--resume")
    return cmd


def _run_stage_for_profile(
    *,
    profile_name: str,
    profile: dict[str, Any],
    env_defaults: dict[str, str],
    profiles_file: Path,
    stage_name: str,
    splits: list[dict[str, Any]],
    stamp: str,
    run_root: Path,
    deadline: dt.datetime | None,
    events_path: Path,
) -> bool:
    """Run one stage of SPEED-Bench splits for a configured MLX profile. Returns True if hit deadline."""
    if deadline is not None and _now() >= deadline:
        return True

    runtime, sampler = _ensure_profile_tuned(
        profile_name=profile_name,
        profile=profile,
        profiles_file=profiles_file,
        stamp=stamp,
        run_root=run_root,
        deadline=deadline,
        events_path=events_path,
    )
    if deadline is not None and _now() >= deadline:
        return True

    backend = str(profile["backend"])
    resolved_model = resolve_template_str(str(profile["model"]), env_defaults)
    managed_proc: subprocess.Popen[Any] | None = None
    srv_log = None
    try:
        model_id = resolved_model
        if backend != "ollama" and profile.get("server_launch"):
            launch = profile["server_launch"]
            env = os.environ.copy()
            env["PATH"] = build_runtime_path()
            for k, v in (launch.get("env") or {}).items():
                env[k] = resolve_template_str(str(v), env_defaults)
            for k, v in (launch.get("cold_kv_env") or {}).items():
                env[k] = str(v)
            env["PORT"] = str(launch.get("port", 8081))

            server_cmd = [resolve_template_str(str(tok), env_defaults) for tok in launch["command"]]
            cwd = Path(resolve_template_str(str(launch.get("cwd", ".")), env_defaults))
            mtp_cfg = profile.get("mtp") or {}
            sidecar_raw = mtp_cfg.get("sidecar_path")
            sidecar_dir = Path(resolve_template_str(str(sidecar_raw), env_defaults)) if sidecar_raw else None
            tuned_bs = runtime.get("block_size")
            mtp_files_ok = bool(sidecar_dir and (sidecar_dir / "config.json").is_file() and (sidecar_dir / "model.safetensors").is_file())
            mtp_enabled = mtp_files_ok and tuned_bs is not None
            draft_keys = launch.get("draft_env_keys") or {}
            if mtp_enabled and sidecar_dir is not None:
                draft_kind = str(mtp_cfg.get("draft_kind", "mtp"))
                if draft_keys.get("model"):
                    env[draft_keys["model"]] = str(sidecar_dir)
                if draft_keys.get("kind"):
                    env[draft_keys["kind"]] = draft_kind
                if draft_keys.get("block_size"):
                    env[draft_keys["block_size"]] = str(tuned_bs)
                for arg in launch.get("draft_cli_args") or []:
                    server_cmd.append(arg.format(sidecar_path=str(sidecar_dir), draft_kind=draft_kind, block_size=tuned_bs))
            else:
                for key in draft_keys.values():
                    env.pop(key, None)

            srv_log = (run_root / f"{profile_name}-server-{stage_name}.log").open("a", encoding="utf-8")
            managed_proc = subprocess.Popen(
                server_cmd, cwd=cwd, env=env, stdout=srv_log, stderr=subprocess.STDOUT, start_new_session=True
            )
            ready_deadline = _now() + dt.timedelta(minutes=5)
            if deadline is not None:
                ready_deadline = min(deadline, ready_deadline)
            model_id = _wait_http_server(str(profile["base_url"]), managed_proc, resolved_model, ready_deadline)
            _append_event(
                events_path,
                {
                    "event": "managed_server_ready",
                    "profile": profile_name,
                    "model_id": model_id,
                    "mtp": mtp_enabled,
                    "block_size": tuned_bs,
                    "sampler": sampler,
                    "stage": stage_name,
                    "time": _now().isoformat(),
                },
            )

        for split in splits:
            if deadline is not None and _now() >= deadline:
                return True
            cfg = str(split["config"])
            num = int(split["num_samples"])
            max_out = int(split["output_tokens"])
            suffix = "-16k" if (cfg == "qualitative" and max_out > 1024) else ""
            run_id = f"sb-{stamp}-{profile_name}-{cfg}{suffix}"
            run_state = ROOT / "runs" / run_id / "state.json"
            if run_state.exists() and json.loads(run_state.read_text(encoding="utf-8")).get("status") == "complete":
                continue
            cmd = _build_speedbench_cmd(
                profile=profile,
                model_id=model_id,
                run_id=run_id,
                cfg=cfg,
                num_samples=num,
                max_out=max_out,
                runtime=runtime,
                sampler=sampler,
            )
            _append_event(
                events_path,
                {
                    "event": "split_start",
                    "profile": profile_name,
                    "model": model_id,
                    "runtime": runtime,
                    "sampler": sampler,
                    "stage": stage_name,
                    "config": cfg,
                    "output_tokens": max_out,
                    "run_id": run_id,
                    "time": _now().isoformat(),
                },
            )
            rc, timed_out = _run_bounded_command(cmd, log_file=run_root / f"{run_id}.log", deadline=deadline)
            _append_event(
                events_path,
                {
                    "event": "split_end",
                    "profile": profile_name,
                    "model": model_id,
                    "config": cfg,
                    "run_id": run_id,
                    "returncode": rc,
                    "deadline_hit": timed_out,
                    "time": _now().isoformat(),
                },
            )
            if timed_out:
                return True
    finally:
        if backend == "ollama":
            _unload_ollama(resolved_model)
        _terminate_pgrp(managed_proc)
        if srv_log is not None:
            srv_log.close()
    return False


def _cleanup_self_plist() -> None:
    if SELF_PLIST.exists():
        _run_cmd(["launchctl", "bootout", f"{_uid_domain()}/com.local-llm-benchmark.speedbench-window"], timeout=10.0)
        SELF_PLIST.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profiles-file", type=Path, default=DEFAULT_PROFILES_PATH)
    parser.add_argument("--profiles", nargs="+", default=None, help="Subset of profile keys from profiles JSON (default: all)")
    parser.add_argument("--deadline", default="none", help="Optional ISO cutoff time or 'none' for uncapped completion")
    parser.add_argument("--drain-timeout", type=int, default=180, help="Seconds to wait for in-flight Darkbloom answers before stopping")
    parser.add_argument("--stamp", default="20261127")
    parser.add_argument("--wait-pid", type=int, default=None, help="Optional running PID to wait on before continuing")
    parser.add_argument("--resume-darkbloom-on-exit", action="store_true", default=False, help="Explicitly restore Darkbloom when finished (default: leave paused)")
    parser.add_argument("--no-resume-darkbloom", dest="resume_darkbloom_on_exit", action="store_false", help="Do not restore Darkbloom on exit")
    parser.add_argument("--tune-only", action="store_true", help="Pause Darkbloom, run empirical tuning for selected profiles, and exit cleanly")
    parser.add_argument("--cleanup-plist", action="store_true", help="Remove one-shot LaunchAgent after completion")
    parser.add_argument("--plan", action="store_true", help="Print offline execution plan and exit")
    args = parser.parse_args(argv)

    registry = load_profiles_registry(args.profiles_file)
    all_models = registry.get("models") or {}
    env_defaults = registry.get("env_defaults") or {}
    selected_names = args.profiles or list(all_models.keys())
    for name in selected_names:
        if name not in all_models:
            raise SystemExit(f"Unknown profile {name!r}; available: {', '.join(sorted(all_models.keys()))}")
    stages = registry.get("default_stages") or []

    deadline: dt.datetime | None = None
    if args.deadline and args.deadline.lower() != "none":
        deadline = dt.datetime.fromisoformat(args.deadline)
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=TZ)

    plan_models = []
    for name in selected_names:
        prof = all_models[name]
        mtp_cfg = prof.get("mtp") or {}
        sidecar_raw = mtp_cfg.get("sidecar_path")
        sidecar_path = resolve_template_str(str(sidecar_raw), env_defaults) if sidecar_raw else None
        mtp_ready = bool(mtp_cfg.get("enabled"))
        if sidecar_path:
            sd = Path(sidecar_path)
            mtp_ready = (sd / "config.json").is_file() and (sd / "model.safetensors").is_file()
        entry: dict[str, Any] = {
            "profile": name,
            "name": prof.get("display_name") or prof["model"],
            "backend": prof.get("server_flavor") or prof["backend"],
            "endpoint": prof["base_url"],
            "context_tokens": prof.get("context_tokens"),
            "mtp": mtp_ready,
            "native_sampler": prof.get("native_sampler"),
            "tuning_script": "tune_mlx_model.py",
        }
        if prof.get("reasoning_effort_default"):
            entry["reasoning_effort"] = prof["reasoning_effort_default"]
        if sidecar_path:
            entry["draft_model"] = sidecar_path if mtp_ready else None
        plan_models.append(entry)

    plan_doc = {
        "mode": "offline_plan",
        "profiles_file": str(args.profiles_file),
        "window_cutoff": deadline.isoformat() if deadline else None,
        "models_mlx_only": plan_models,
        "stages": stages,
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
    _write_state(state_path, {"status": "started", "profiles": selected_names, "deadline": deadline.isoformat() if deadline else None, "started_at": _now().isoformat()})
    _append_event(events_path, {"event": "window_started", "profiles": selected_names, "deadline": deadline.isoformat() if deadline else None, "time": _now().isoformat()})

    def handle_sigterm(signum, frame):
        raise KeyboardInterrupt(f"Signal {signum} received")

    signal.signal(signal.SIGTERM, handle_sigterm)

    ollama_models = [resolve_template_str(str(all_models[n]["model"]), env_defaults) for n in selected_names if all_models[n]["backend"] == "ollama"]
    was_darkbloom_loaded = args.resume_darkbloom_on_exit
    try:
        if args.wait_pid:
            _append_event(events_path, {"event": "waiting_prior_pid", "pid": args.wait_pid, "time": _now().isoformat()})
            while True:
                try:
                    os.kill(args.wait_pid, 0)
                except ProcessLookupError:
                    break
                time.sleep(2)
        for om in ollama_models:
            _unload_ollama(om)
        was_darkbloom_loaded = pause_darkbloom(args.drain_timeout, deadline, events_path) or args.resume_darkbloom_on_exit

        if args.tune_only:
            recommended: dict[str, Any] = {}
            for name in selected_names:
                rt, samp = _ensure_profile_tuned(
                    profile_name=name,
                    profile=all_models[name],
                    profiles_file=args.profiles_file,
                    stamp=args.stamp,
                    run_root=run_root,
                    deadline=deadline,
                    events_path=events_path,
                )
                recommended[name] = {"runtime": rt, "sampler": samp}
                if all_models[name]["backend"] == "ollama":
                    _unload_ollama(resolve_template_str(str(all_models[name]["model"]), env_defaults))
            _write_state(state_path, {"status": "complete", "mode": "tune_only", "finished_at": _now().isoformat(), "recommended": recommended})
            _append_event(events_path, {"event": "window_finished", "status": "complete", "mode": "tune_only", "time": _now().isoformat()})
            return 0

        hit_deadline = False
        for stage in stages:
            stage_name = str(stage["stage"])
            splits = list(stage["splits"])
            for name in selected_names:
                if deadline is not None and _now() >= deadline:
                    hit_deadline = True
                    break
                hit_deadline = _run_stage_for_profile(
                    profile_name=name,
                    profile=all_models[name],
                    env_defaults=env_defaults,
                    profiles_file=args.profiles_file,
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
                "deadline": deadline.isoformat() if deadline else None,
            },
        )
    except BaseException as exc:
        _append_event(events_path, {"event": "window_error", "error": f"{type(exc).__name__}: {exc}", "time": _now().isoformat()})
        _write_state(state_path, {"status": "error", "error": f"{type(exc).__name__}: {exc}", "finished_at": _now().isoformat()})
        raise
    finally:
        for om in ollama_models:
            try:
                _unload_ollama(om)
            except Exception:
                pass
        if args.resume_darkbloom_on_exit and was_darkbloom_loaded:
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
