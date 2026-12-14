#!/usr/bin/env python3
"""Unified CLI entrypoint for Qwen4 Splash preflight, serve command generation, and suite planning."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from qwen4_runtime import (  # noqa: E402
    DEFAULT_CONFIG_PATH,
    DEFAULT_PROFILE,
    SongeGuard,
    build_splash_serve_cmd,
    is_run_paused,
    load_qwen4_profile,
    preflight_check,
)


def _parse_length_to_tokens(token_str: str) -> int:
    s = token_str.strip().lower()
    if s.endswith("m"):
        return int(float(s[:-1]) * 1024 * 1024)
    if s.endswith("k"):
        return int(float(s[:-1]) * 1024)
    return int(s)


def _parse_csv(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def _default_out_dir(subcommand: str, profile_name: str) -> Path:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return Path("runs") / f"qwen4-{subcommand}-{profile_name}-{ts}"


def _add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--profile",
        default=DEFAULT_PROFILE,
        help=f"Profile key in mlx_speedbench_profiles.json (default: {DEFAULT_PROFILE})",
    )
    parser.add_argument(
        "--config",
        default=str(DEFAULT_CONFIG_PATH),
        help="Path to mlx_speedbench_profiles.json",
    )
    parser.add_argument("--port", type=int, default=None, help="Override Splash server port")
    parser.add_argument("--max-memory", default=None, help="Override --max-memory (e.g. 36G)")
    parser.add_argument("--max-cache-disk", default=None, help="Override --max-cache-disk")
    parser.add_argument(
        "--burst-edit",
        action="store_true",
        help="Inject --burst-edit on into splash serve command",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Inject --offline into splash serve command",
    )


def _add_run_args(parser: argparse.ArgumentParser) -> None:
    _add_common_args(parser)
    parser.add_argument(
        "--plan",
        action="store_true",
        help="Read-only mode: print resolved JSON execution plan without starting servers or writing runs/",
    )
    parser.add_argument(
        "--detach",
        action="store_true",
        help="Launch in background via nohup and write status.json / DONE.json inside --out-dir",
    )
    parser.add_argument(
        "--out-dir",
        default=None,
        help="Output directory for run artifacts and isolated pause file (default: runs/qwen4-<cmd>-...)",
    )
    parser.add_argument(
        "--no-songe-guard",
        action="store_true",
        help="Disable automatic SongeGuard pause/resume around execution",
    )


def _build_plan_payload(
    subcommand: str,
    args: argparse.Namespace,
    task_spec: dict[str, Any],
    *,
    context_tokens: int | None = None,
) -> dict[str, Any]:
    profile = load_qwen4_profile(profile_name=args.profile, config_path=args.config)
    splash_cmd = build_splash_serve_cmd(
        profile,
        port=args.port,
        max_memory=args.max_memory,
        max_cache_disk=args.max_cache_disk,
        burst_edit=args.burst_edit,
        offline=args.offline,
        context_tokens=context_tokens,
    )
    out_dir = Path(args.out_dir) if args.out_dir else _default_out_dir(subcommand, args.profile)

    model_dir = None
    draft_model_dir = None
    for idx, tok in enumerate(splash_cmd):
        if tok == "--model-dir" and idx + 1 < len(splash_cmd):
            model_dir = splash_cmd[idx + 1]
        elif tok == "--draft-model" and idx + 1 < len(splash_cmd):
            draft_model_dir = splash_cmd[idx + 1]

    return {
        "mode": "plan",
        "subcommand": subcommand,
        "profile": args.profile,
        "model": profile.get("model"),
        "cohort": profile.get("cohort", ""),
        "model_library_root": profile.get("model_library_root"),
        "resolved_paths": {
            "model_dir": model_dir,
            "draft_model_dir": draft_model_dir,
        },
        "splash_command": splash_cmd,
        "splash_command_sh": shlex.join(splash_cmd),
        "out_dir": str(out_dir),
        "pause_flag_path": str(out_dir / "pause"),
        "paused_now": is_run_paused(out_dir),
        "songe_guard": {
            "enabled": not args.no_songe_guard,
            "dry_run": True,
            "behavior": "pause_on_enter_resume_only_if_paused",
        },
        "task_spec": task_spec,
        "writes_performed": False,
    }


def _launch_detached(argv: Sequence[str], out_dir: Path) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    child_args = [a for a in argv if a != "--detach"]
    if "--out-dir" not in child_args:
        child_args.extend(["--out-dir", str(out_dir)])
    cmd = ["nohup", sys.executable, str(Path(__file__).resolve()), *child_args]
    log_path = out_dir / "suite.log"
    with log_path.open("ab") as log_file:
        proc = subprocess.Popen(
            cmd,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    status = {
        "state": "running",
        "pid": proc.pid,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "command": cmd,
        "log_path": str(log_path),
        "pause_flag_path": str(out_dir / "pause"),
    }
    (out_dir / "status.json").write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(status, ensure_ascii=False, indent=2))
    return 0


def _execute_suite(plan: dict[str, Any], args: argparse.Namespace) -> int:
    out_dir = Path(plan["out_dir"])
    if is_run_paused(out_dir):
        print(
            json.dumps(
                {
                    "state": "paused",
                    "reason": f"Pause flag exists at {out_dir / 'pause'}",
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    status_path = out_dir / "status.json"
    done_path = out_dir / "DONE.json"
    status_path.write_text(
        json.dumps(
            {
                "state": "running",
                "pid": os.getpid(),
                "started_at": datetime.now(timezone.utc).isoformat(),
                "plan": plan,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    exit_code = 0
    with SongeGuard(enabled=not args.no_songe_guard, dry_run=False) as guard:
        done_payload = {
            "state": "completed",
            "exit_code": exit_code,
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "songe_paused": guard.paused,
            "plan": plan,
        }
    done_path.write_text(
        json.dumps(done_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(done_payload, ensure_ascii=False, indent=2))
    return exit_code


def cmd_check(args: argparse.Namespace) -> int:
    result = preflight_check(
        profile_name=args.profile,
        check_port=args.check_port,
        config_path=args.config,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        status = "OK" if result["ok"] else "FAIL"
        print(f"[{status}] profile={result['profile']} cohort={result['cohort']}")
        print(f"  model_dir: {result['model_dir']['path']} (exists={result['model_dir']['exists']}, safetensors={result['model_dir']['safetensors_count']})")
        print(f"  draft_dir: {result['draft_model_dir']['path']} (exists={result['draft_model_dir']['exists']})")
        print(f"  splash: {result['splash']['path']} (burst_edit={result['splash']['burst_edit_supported']})")
        for w in result["warnings"]:
            print(f"  WARN: {w}")
        for e in result["errors"]:
            print(f"  ERROR: {e}")
    return 0 if result["ok"] else 1


def cmd_serve_cmd(args: argparse.Namespace) -> int:
    profile = load_qwen4_profile(profile_name=args.profile, config_path=args.config)
    argv = build_splash_serve_cmd(
        profile,
        port=args.port,
        max_memory=args.max_memory,
        max_cache_disk=args.max_cache_disk,
        burst_edit=args.burst_edit,
        offline=args.offline,
        context_tokens=args.context_tokens,
    )
    if args.json:
        print(
            json.dumps(
                {
                    "profile": args.profile,
                    "cohort": profile.get("cohort", ""),
                    "command": argv,
                    "command_sh": shlex.join(argv),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(shlex.join(argv))
    return 0


def _handle_suite_command(
    subcommand: str,
    args: argparse.Namespace,
    raw_argv: Sequence[str],
    task_spec: dict[str, Any],
    *,
    context_tokens: int | None = None,
) -> int:
    plan = _build_plan_payload(
        subcommand,
        args,
        task_spec,
        context_tokens=context_tokens,
    )
    if args.plan:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 0
    if args.detach:
        return _launch_detached(raw_argv, Path(plan["out_dir"]))
    return _execute_suite(plan, args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qwen4_suite.py",
        description="Qwen4 Splash benchmark preflight, serve command builder, and suite planner.",
    )
    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    p_check = subparsers.add_parser("check", help="Run non-invasive read-only preflight check")
    p_check.add_argument("--profile", default=DEFAULT_PROFILE)
    p_check.add_argument("--config", default=str(DEFAULT_CONFIG_PATH))
    p_check.add_argument("--check-port", action="store_true", help="Probe local TCP port (read-only)")
    p_check.add_argument("--json", action="store_true", help="Output JSON")
    p_check.set_defaults(func=cmd_check)

    p_serve = subparsers.add_parser("serve-cmd", help="Print deduplicated splash serve command")
    _add_common_args(p_serve)
    p_serve.add_argument("--context-tokens", type=int, default=None, help="Target context length in tokens")
    p_serve.add_argument("--json", action="store_true", help="Output JSON")
    p_serve.set_defaults(func=cmd_serve_cmd)

    p_lc = subparsers.add_parser("long-context", help="Plan or run long-context cold-start sweep")
    _add_run_args(p_lc)
    p_lc.add_argument("--lengths", default="8k,32k,64k,128k,256k", help="Comma-separated context lengths")
    p_lc.add_argument("--repeats", type=int, default=3, help="Repeats per context point")

    p_math = subparsers.add_parser("math", help="Plan or run AIME / Putnam math campaign")
    _add_run_args(p_math)
    p_math.add_argument("--papers", default="aime,putnam", help="Comma-separated math papers")
    p_math.add_argument("--efforts", default="low,medium,high,max", help="Comma-separated reasoning efforts")
    p_math.add_argument("--repeats", type=int, default=3, help="Repeats per paper/effort")

    p_office = subparsers.add_parser("office", help="Plan or run office benchmark suite")
    _add_run_args(p_office)
    p_office.add_argument("--tasks", default="all", help="Comma-separated office task IDs or 'all'")
    p_office.add_argument("--repeats", type=int, default=1, help="Repeats per task")

    p_fe = subparsers.add_parser("frontend", help="Plan or run native frontend evaluation suite")
    _add_run_args(p_fe)
    p_fe.add_argument(
        "--projects",
        default="01-threejs-ocean,04-one-take-worlds",
        help="Comma-separated frontend project slugs",
    )
    p_fe.add_argument(
        "--full-context-output",
        action="store_true",
        default=True,
        help="Enable full-context output policy (default: True)",
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(raw_argv)

    if args.subcommand == "check":
        return cmd_check(args)
    if args.subcommand == "serve-cmd":
        return cmd_serve_cmd(args)
    if args.subcommand == "long-context":
        lengths_raw = _parse_csv(args.lengths)
        length_tokens = [_parse_length_to_tokens(x) for x in lengths_raw]
        max_ctx = max(length_tokens) if length_tokens else None
        task_spec = {
            "lengths": lengths_raw,
            "length_tokens": length_tokens,
            "max_context_tokens": max_ctx,
            "repeats": args.repeats,
        }
        return _handle_suite_command(
            "long-context", args, raw_argv, task_spec, context_tokens=max_ctx
        )
    if args.subcommand == "math":
        task_spec = {
            "papers": _parse_csv(args.papers),
            "efforts": _parse_csv(args.efforts),
            "repeats": args.repeats,
        }
        return _handle_suite_command("math", args, raw_argv, task_spec)
    if args.subcommand == "office":
        task_spec = {
            "tasks": _parse_csv(args.tasks),
            "repeats": args.repeats,
        }
        return _handle_suite_command("office", args, raw_argv, task_spec)
    if args.subcommand == "frontend":
        task_spec = {
            "projects": _parse_csv(args.projects),
            "full_context_output": bool(args.full_context_output),
        }
        return _handle_suite_command("frontend", args, raw_argv, task_spec)

    parser.error(f"Unknown subcommand: {args.subcommand}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
