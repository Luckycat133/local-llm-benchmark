#!/usr/bin/env python3
"""Score the generated agent workspace after a Claude Code or other agent run."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

try:
    from scripts.benchmark.benchmark_io import append_jsonl, atomic_json, file_sha256, utc_now
except ModuleNotFoundError:  # Direct script invocation.
    from benchmark_io import append_jsonl, atomic_json, file_sha256, utc_now


ROOT = Path(__file__).resolve().parent.parent.parent
RUNS = ROOT / "runs"
FIXTURE = ROOT / "fixtures" / "codebase"


def choose_run(run_id: str | None) -> Path:
    if run_id:
        run = RUNS / run_id
        if not run.is_dir():
            raise SystemExit(f"找不到 run：{run}")
        return run
    candidates = sorted(
        (
            path
            for path in RUNS.iterdir()
            if path.is_dir() and (path / "raw" / "agent_workspace").is_dir()
        ),
        reverse=True,
    )
    if not candidates:
        raise SystemExit("找不到 agent_workspace；请先运行 repo 阶段")
    return candidates[0]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def changed_files(workspace: Path) -> list[str]:
    changed: list[str] = []
    for original in sorted(FIXTURE.rglob("*")):
        if not original.is_file():
            continue
        relative = original.relative_to(FIXTURE)
        candidate = workspace / relative
        if not candidate.exists() or sha(original) != sha(candidate):
            changed.append(str(relative))
    return changed


def static_checks(workspace: Path) -> dict[str, bool]:
    validators = (workspace / "app" / "validators.py").read_text(encoding="utf-8")
    database = (workspace / "app" / "db.py").read_text(encoding="utf-8")
    normalized_validators = validators.replace("'", '"').replace(" ", "")
    normalized_database = database.lower().replace(" ", "")
    return {
        "boolean_parser_fixed": '.lower()=="true"' in normalized_validators
        or '.casefold()=="true"' in normalized_validators,
        "parameter_placeholder_present": "whereemail=?" in normalized_database,
        "parameter_binding_present": "execute(" in normalized_database
        and ",(" in normalized_database,
        "unsafe_email_interpolation_removed": "f\"select" not in database.lower()
        and "f'select" not in database.lower(),
    }


def append_jsonl(path: Path, value: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n")
        handle.flush()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id")
    args = parser.parse_args()
    run = choose_run(args.run_id)
    workspace = run / "raw" / "agent_workspace"
    completed = subprocess.run(
        ["python3", "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=workspace,
        env={**__import__("os").environ, "PYTHONPATH": "."},
        text=True,
        capture_output=True,
        check=False,
    )
    checks = static_checks(workspace)
    changed = changed_files(workspace)
    passed = completed.returncode == 0 and all(checks.values())
    result = {
        "schema_version": 1,
        "timestamp": utc_now(),
        "status": "passed" if passed else "failed",
        "workspace": str(workspace),
        "changed_files": changed,
        "tests_returncode": completed.returncode,
        "tests_stdout": completed.stdout,
        "tests_stderr": completed.stderr,
        "static_checks": checks,
    }
    (run / "raw" / "agent_scorecard.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    append_jsonl(
        run / "results.jsonl",
        {
            "event": "case_end",
            "timestamp": result["timestamp"],
            "phase": "agent",
            "case_id": f"agent-score-{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}",
            "status": "success" if passed else "failed",
            "agent_score": result,
        },
    )
    print(completed.stdout, end="")
    print(completed.stderr, end="")
    print(f"\nAgent score: {'PASS' if passed else 'FAIL'}")
    print(f"Changed files: {', '.join(changed) or 'none'}")
    print(f"Scorecard: {run / 'raw' / 'agent_scorecard.json'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
