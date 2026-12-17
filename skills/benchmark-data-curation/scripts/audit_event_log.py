#!/usr/bin/env python3
"""Audit benchmark JSONL for malformed records and terminal case states."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path


TERMINAL_STATUSES = {
    "success",
    "failure",
    "error",
    "interrupted",
    "safety_stop",
    "skipped",
}
TERMINAL_EVENTS = {"case_end", "terminal", "result"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()

    malformed = []
    rows = []
    # JSONL framing follows file newlines, not Unicode separators inside strings.
    with args.input.open(encoding="utf-8") as source:
        for line_no, line in enumerate(source, 1):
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
            value["_line"] = line_no
            rows.append(value)

    by_case = defaultdict(list)
    for row in rows:
        case_id = row.get("case_id")
        if case_id:
            by_case[str(case_id)].append(row)

    cases = []
    duplicate_terminal = []
    missing_terminal = []
    for case_id, items in sorted(by_case.items()):
        terminal = [
            row for row in items
            if row.get("event") in TERMINAL_EVENTS
            or row.get("status") in TERMINAL_STATUSES
        ]
        if not terminal:
            missing_terminal.append(case_id)
        if len(terminal) > 1:
            duplicate_terminal.append(
                {"case_id": case_id, "lines": [row["_line"] for row in terminal]}
            )
        cases.append(
            {
                "case_id": case_id,
                "events": len(items),
                "terminal_records": len(terminal),
                "last_status": terminal[-1].get("status") if terminal else None,
            }
        )

    report = {
        "schema_version": 1,
        "input": str(args.input.resolve()),
        "records": len(rows),
        "event_counts": dict(Counter(str(row.get("event")) for row in rows)),
        "malformed": malformed,
        "missing_terminal_cases": missing_terminal,
        "duplicate_terminal_cases": duplicate_terminal,
        "cases": cases,
        "ok": not malformed and not duplicate_terminal,
    }
    sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
