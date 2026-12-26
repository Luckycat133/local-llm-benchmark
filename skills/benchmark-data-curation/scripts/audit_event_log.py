"""Audit benchmark JSONL for malformed records and terminal case states."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

TERMINAL_STATUSES = frozenset(
    {
        "success",
        "failure",
        "error",
        "interrupted",
        "safety_stop",
        "skipped",
    }
)
TERMINAL_EVENTS = frozenset({"case_end", "terminal", "result"})


def _normalize_case_id(raw_case_id: Any) -> tuple[str | None, str | None]:
    if raw_case_id is None or raw_case_id == "":
        return None, None
    if isinstance(raw_case_id, bool) or not isinstance(raw_case_id, (str, int)):
        return None, "case_id must be a string or integer"
    if isinstance(raw_case_id, str) and not raw_case_id.strip():
        return None, "case_id must not be whitespace-only"
    return str(raw_case_id), None


def audit_jsonl_lines(lines: Iterable[str], *, input_path: str) -> dict[str, Any]:
    malformed: list[dict[str, Any]] = []
    rows: list[tuple[int, dict[str, Any]]] = []

    for line_no, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            malformed.append({"line": line_no, "error": str(exc)})
            continue
        if not isinstance(value, dict):
            malformed.append({"line": line_no, "error": "record is not an object"})
            continue
        case_id, case_error = _normalize_case_id(value.get("case_id"))
        if case_error is not None:
            malformed.append({"line": line_no, "error": case_error})
            continue
        rows.append((line_no, value))

    by_case: dict[str, list[tuple[int, dict[str, Any]]]] = defaultdict(list)
    for line_no, row in rows:
        case_id, _ = _normalize_case_id(row.get("case_id"))
        if case_id is not None:
            by_case[case_id].append((line_no, row))

    cases: list[dict[str, Any]] = []
    duplicate_terminal: list[dict[str, Any]] = []
    missing_terminal: list[str] = []
    for case_id, items in sorted(by_case.items()):
        terminal = [
            (line_no, row)
            for line_no, row in items
            if row.get("event") in TERMINAL_EVENTS or row.get("status") in TERMINAL_STATUSES
        ]
        if not terminal:
            missing_terminal.append(case_id)
        if len(terminal) > 1:
            duplicate_terminal.append(
                {"case_id": case_id, "lines": [line_no for line_no, _ in terminal]}
            )
        cases.append(
            {
                "case_id": case_id,
                "events": len(items),
                "terminal_records": len(terminal),
                "last_status": terminal[-1][1].get("status") if terminal else None,
            }
        )

    return {
        "schema_version": 1,
        "input": input_path,
        "records": len(rows),
        "event_counts": dict(Counter(str(row.get("event")) for _, row in rows)),
        "malformed": malformed,
        "missing_terminal_cases": missing_terminal,
        "duplicate_terminal_cases": duplicate_terminal,
        "cases": cases,
        "ok": not malformed and not duplicate_terminal and not missing_terminal,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()

    # JSONL framing follows physical file newlines, not Unicode separators inside strings.
    with args.input.open(encoding="utf-8") as source:
        report = audit_jsonl_lines(source, input_path=str(args.input.resolve()))

    sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
