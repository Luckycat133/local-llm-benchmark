#!/usr/bin/env python3
"""Fail closed unless Claude Code actually used the requested model and changed the project."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


IGNORED = {"node_modules", ".git", "dist", "artifacts", ".playwright-cli"}


def manifest(root: Path) -> dict[str, str]:
    rows: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file() or any(part in IGNORED for part in path.parts):
            continue
        relative = str(path.relative_to(root))
        if relative == "TASK.md":
            continue
        rows[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stream", type=Path, required=True)
    parser.add_argument("--starter", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    init_models: list[str] = []
    assistant_messages = 0
    tool_calls = 0
    result_seen = False
    api_error = False
    parse_errors = 0
    for line in args.stream.read_text(errors="replace").splitlines() if args.stream.exists() else []:
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            parse_errors += 1
            continue
        if row.get("type") == "system" and row.get("subtype") == "init":
            init_models.append(str(row.get("model") or ""))
        if row.get("type") == "assistant":
            content = row.get("message", {}).get("content", [])
            if content:
                assistant_messages += 1
            tool_calls += sum(block.get("type") == "tool_use" for block in content)
            api_error = api_error or bool(row.get("is_api_error_message"))
        if row.get("type") == "result":
            result_seen = True
            api_error = api_error or bool(row.get("is_error"))
            api_error = api_error or row.get("terminal_reason") == "api_error"

    before = manifest(args.starter)
    after = manifest(args.workspace)
    changed = sorted(name for name in set(before) | set(after) if before.get(name) != after.get(name))
    checks = {
        "requested_model_initialized": args.model in init_models,
        "assistant_message_received": assistant_messages > 0,
        "tool_call_received": tool_calls > 0,
        "terminal_result_received": result_seen,
        "no_api_error": not api_error,
        "project_files_changed": bool(changed),
    }
    result = {
        "schema_version": 1,
        "valid": all(checks.values()),
        "checks": checks,
        "init_models": init_models,
        "assistant_messages": assistant_messages,
        "tool_calls": tool_calls,
        "parse_errors": parse_errors,
        "changed_files": changed,
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())

