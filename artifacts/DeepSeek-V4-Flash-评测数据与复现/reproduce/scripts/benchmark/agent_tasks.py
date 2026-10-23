#!/usr/bin/env python3
"""Prepare, run, reset, and score five reproducible coding-agent tasks."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from benchmark import ROOT, append_jsonl, atomic_json, generate_filler, utc_now


FIXTURES = ROOT / "fixtures" / "agent_tasks"
TASK_IDS = (
    "failing_test_fix",
    "rest_endpoint",
    "cross_file_flow",
    "sql_injection",
    "large_repo_change",
)


def extract_client_metrics(stdout: str) -> dict[str, Any] | None:
    """Extract the compact terminal result emitted by Claude Code JSON mode."""
    candidates = [stdout.strip(), *reversed(stdout.splitlines())]
    for candidate in candidates:
        if not candidate:
            continue
        try:
            value = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if not isinstance(value, dict) or value.get("type") != "result":
            continue
        keys = (
            "is_error",
            "duration_api_ms",
            "duration_ms",
            "num_turns",
            "total_cost_usd",
            "usage",
            "modelUsage",
            "ttft_ms",
            "ttft_stream_ms",
            "terminal_reason",
            "stop_reason",
            "session_id",
            "permission_denials",
            "subagent_stats",
            "queued_turn_count",
            "api_error_status",
        )
        return {key: value.get(key) for key in keys if key in value}
    return None


def extract_transcript_metrics(stdout: str) -> dict[str, Any]:
    events: list[dict[str, Any]] = []
    for line in stdout.splitlines():
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            events.append(value)
    stream_events = [
        event for event in events if event.get("type") in {"system", "assistant", "user"}
    ]
    if not stream_events:
        return {
            "output_format": "json",
            "event_count": len(events),
            "tool_calls": None,
            "tool_results": None,
            "failed_tool_results": None,
            "tool_names": None,
        }
    tool_names: dict[str, int] = {}
    tool_calls = 0
    tool_results = 0
    failed_tool_results = 0
    for event in stream_events:
        message = event.get("message")
        if not isinstance(message, dict):
            continue
        content = message.get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use":
                tool_calls += 1
                name = str(block.get("name") or "unknown")
                tool_names[name] = tool_names.get(name, 0) + 1
            elif block.get("type") == "tool_result":
                tool_results += 1
                if block.get("is_error") is True:
                    failed_tool_results += 1
    return {
        "output_format": "stream-json",
        "event_count": len(events),
        "assistant_events": sum(event.get("type") == "assistant" for event in events),
        "user_events": sum(event.get("type") == "user" for event in events),
        "tool_calls": tool_calls,
        "tool_results": tool_results,
        "failed_tool_results": failed_tool_results,
        "tool_names": tool_names,
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_manifest(root: Path) -> dict[str, str]:
    return {
        str(path.relative_to(root)): sha256_file(path)
        for path in sorted(root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }


def run_root(run_id: str) -> Path:
    path = (ROOT / "runs" / run_id).resolve()
    runs = (ROOT / "runs").resolve()
    if runs not in path.parents:
        raise SystemExit("invalid run id")
    return path


def workspace_for(run: Path, task_id: str) -> Path:
    return run / "raw" / "agent_tasks" / task_id / "workspace"


def add_large_reference_tree(workspace: Path) -> None:
    reference = workspace / "reference"
    reference.mkdir(parents=True, exist_ok=True)
    text = generate_filler(820_000, 20260810)
    chunk_size = 20_000
    for index, start in enumerate(range(0, len(text), chunk_size)):
        (reference / f"architecture-{index:03d}.md").write_text(
            "# Historical architecture reference\n\n" + text[start : start + chunk_size],
            encoding="utf-8",
        )


def prepare(run: Path, selected: list[str], reset: bool) -> dict[str, Any]:
    run.mkdir(parents=True, exist_ok=True)
    (run / "raw" / "agent_tasks").mkdir(parents=True, exist_ok=True)
    prepared: list[dict[str, Any]] = []
    for task_id in selected:
        source = FIXTURES / task_id
        workspace = workspace_for(run, task_id)
        task_root = workspace.parent
        if workspace.exists():
            if not reset:
                raise SystemExit(
                    f"{workspace} already exists; use prepare --reset or reset --task {task_id}"
                )
            shutil.rmtree(workspace)
        shutil.copytree(source, workspace)
        if task_id == "large_repo_change":
            add_large_reference_tree(workspace)
        manifest = {
            "task_id": task_id,
            "prepared_at": utc_now(),
            "workspace": str(workspace),
            "task_file": str(workspace / "TASK.md"),
            "test_command": [
                "python3",
                "-m",
                "unittest",
                "discover",
                "-s",
                "tests",
                "-v",
            ],
            "baseline_files": file_manifest(workspace),
        }
        atomic_json(task_root / "manifest.json", manifest)
        prepared.append(manifest)
    return {"run_id": run.name, "prepared": prepared}


def execute_task(
    run: Path, task_id: str, command_template: str, timeout_seconds: int
) -> dict[str, Any]:
    workspace = workspace_for(run, task_id)
    if not workspace.exists():
        raise SystemExit(f"task is not prepared: {task_id}")
    command_text = command_template.format(
        workspace=str(workspace), task=str(workspace / "TASK.md"), task_id=task_id
    )
    command = shlex.split(command_text)
    if not command:
        raise SystemExit("agent command is empty")
    started = time.monotonic()
    started_at = utc_now()
    try:
        completed = subprocess.run(
            command,
            cwd=workspace,
            text=True,
            capture_output=True,
            timeout=timeout_seconds if timeout_seconds > 0 else None,
            check=False,
        )
        result: dict[str, Any] = {
            "status": "completed",
            "returncode": completed.returncode,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
        }
    except subprocess.TimeoutExpired as exc:
        result = {
            "status": "timeout",
            "returncode": None,
            "stdout": exc.stdout or "",
            "stderr": exc.stderr or "",
        }
    task_root = workspace.parent
    stdout = str(result.pop("stdout"))
    stderr = str(result.pop("stderr"))
    (task_root / "agent.stdout.log").write_text(stdout, encoding="utf-8")
    (task_root / "agent.stderr.log").write_text(stderr, encoding="utf-8")
    record = {
        "task_id": task_id,
        "started_at": started_at,
        "completed_at": utc_now(),
        "wall_seconds": round(time.monotonic() - started, 6),
        "timeout_seconds": timeout_seconds if timeout_seconds > 0 else None,
        "command": command,
        **result,
    }
    metrics_path = workspace / ".agent_metrics.json"
    if metrics_path.exists():
        try:
            record["client_metrics"] = json.loads(metrics_path.read_text())
        except json.JSONDecodeError:
            record["client_metrics_error"] = "invalid .agent_metrics.json"
    else:
        record["client_metrics"] = extract_client_metrics(stdout)
    record["transcript_metrics"] = extract_transcript_metrics(stdout)
    atomic_json(task_root / "agent_run.json", record)
    return record


def score_task(run: Path, task_id: str) -> dict[str, Any]:
    workspace = workspace_for(run, task_id)
    if not workspace.exists():
        return {"task_id": task_id, "status": "not_prepared", "solved": False}
    env = os.environ.copy()
    env["PYTHONPATH"] = "."
    started = time.monotonic()
    completed = subprocess.run(
        ["python3", "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=workspace,
        env=env,
        text=True,
        capture_output=True,
        timeout=300,
        check=False,
    )
    task_root = workspace.parent
    (task_root / "tests.stdout.log").write_text(completed.stdout, encoding="utf-8")
    (task_root / "tests.stderr.log").write_text(completed.stderr, encoding="utf-8")
    manifest_path = task_root / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    before = manifest.get("baseline_files", {})
    after = file_manifest(workspace)
    changed = sorted(
        path for path in set(before) | set(after) if before.get(path) != after.get(path)
    )
    agent_run_path = task_root / "agent_run.json"
    agent_run = json.loads(agent_run_path.read_text()) if agent_run_path.exists() else None
    return {
        "task_id": task_id,
        "status": "scored",
        "solved": completed.returncode == 0,
        "test_returncode": completed.returncode,
        "test_wall_seconds": round(time.monotonic() - started, 6),
        "changed_files": changed,
        "agent_run": agent_run,
    }


def score_all(run: Path, selected: list[str]) -> dict[str, Any]:
    tasks = [score_task(run, task_id) for task_id in selected]
    solved = sum(bool(task.get("solved")) for task in tasks)
    result = {
        "schema_version": 1,
        "run_id": run.name,
        "scored_at": utc_now(),
        "solved": solved,
        "total": len(tasks),
        "success_rate": solved / len(tasks) if tasks else None,
        "tasks": tasks,
    }
    destination = run / "raw" / "agent_tasks" / "scorecard.json"
    atomic_json(destination, result)
    append_jsonl(
        run / "results.jsonl",
        {
            "event": "case_end",
            "timestamp": utc_now(),
            "phase": "agent_tasks",
            "case_id": f"agent-tasks-score-{int(time.time())}",
            "status": "success",
            "agent_tasks": result,
        },
    )
    return result


def selected_tasks(value: str | None) -> list[str]:
    if not value or value == "all":
        return list(TASK_IDS)
    values = [item.strip() for item in value.split(",") if item.strip()]
    unknown = sorted(set(values) - set(TASK_IDS))
    if unknown:
        raise SystemExit(f"unknown task ids: {', '.join(unknown)}")
    return values


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    subparsers = parser.add_subparsers(dest="command", required=True)

    prepare_parser = subparsers.add_parser("prepare")
    prepare_parser.add_argument("--task", default="all")
    prepare_parser.add_argument("--reset", action="store_true")

    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("--task", required=True, choices=TASK_IDS)
    run_parser.add_argument("--command-template", required=True)
    run_parser.add_argument(
        "--timeout-seconds",
        type=int,
        default=0,
        help="maximum runtime in seconds; use 0 for no timeout",
    )

    score_parser = subparsers.add_parser("score")
    score_parser.add_argument("--task", default="all")

    reset_parser = subparsers.add_parser("reset")
    reset_parser.add_argument("--task", required=True, choices=TASK_IDS)

    args = parser.parse_args()
    run = run_root(args.run_id)
    if args.command == "prepare":
        print(
            json.dumps(
                prepare(run, selected_tasks(args.task), args.reset),
                ensure_ascii=False,
                indent=2,
            )
        )
    elif args.command == "run":
        print(
            json.dumps(
                execute_task(run, args.task, args.command_template, args.timeout_seconds),
                ensure_ascii=False,
                indent=2,
            )
        )
    elif args.command == "score":
        print(
            json.dumps(
                score_all(run, selected_tasks(args.task)),
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        workspace = workspace_for(run, args.task)
        if workspace.exists():
            shutil.rmtree(workspace)
        print(f"reset {args.task}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
