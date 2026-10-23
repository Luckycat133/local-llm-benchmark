#!/usr/bin/env python3
"""Collect optional macOS powermetrics samples and derive J/token."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

from benchmark import ROOT, append_jsonl, atomic_json, find_case, utc_now


POWER_PATTERN = re.compile(
    r"^(?P<label>(?:Combined|CPU|GPU|ANE)(?: estimated)? Power):\s*"
    r"(?P<value>[0-9.]+)\s*(?P<unit>mW|W)\s*$",
    re.IGNORECASE | re.MULTILINE,
)


def parse_power_text(text: str) -> dict[str, Any]:
    samples: dict[str, list[float]] = {}
    for match in POWER_PATTERN.finditer(text):
        label = re.sub(r"\s+", "_", match.group("label").lower())
        watts = float(match.group("value"))
        if match.group("unit").lower() == "mw":
            watts /= 1000
        samples.setdefault(label, []).append(watts)
    averages = {
        label: sum(values) / len(values) for label, values in samples.items() if values
    }
    combined_keys = [key for key in averages if key.startswith("combined")]
    if combined_keys:
        average_power = averages[combined_keys[0]]
        source = combined_keys[0]
    else:
        component_keys = [
            key
            for key in averages
            if key.startswith("cpu_")
            or key.startswith("gpu_")
            or key.startswith("ane_")
        ]
        average_power = sum(averages[key] for key in component_keys) or None
        source = "+".join(component_keys) if component_keys else None
    return {
        "sample_counts": {key: len(values) for key, values in samples.items()},
        "average_watts_by_field": averages,
        "average_power_watts": average_power,
        "average_power_source": source,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("check")
    sample = subparsers.add_parser("sample")
    sample.add_argument("--case-id", required=True)
    sample.add_argument("--seconds", type=int, default=60)
    sample.add_argument("--result-case-id")
    args = parser.parse_args()

    available = subprocess.run(
        ["powermetrics", "--help"], text=True, capture_output=True, check=False
    ).returncode == 0
    if args.command == "check":
        print(
            json.dumps(
                {
                    "powermetrics_available": available,
                    "running_as_root": os.geteuid() == 0,
                    "sample_command": (
                        f"sudo python3 power_probe.py --run-id {args.run_id} "
                        "sample --case-id <name> --seconds 60"
                    ),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if not available:
        raise SystemExit("powermetrics is unavailable on this Mac")
    if os.geteuid() != 0:
        raise SystemExit(
            "powermetrics requires root; rerun this exact command with sudo"
        )

    run = ROOT / "runs" / args.run_id
    raw = run / "raw" / "power"
    raw.mkdir(parents=True, exist_ok=True)
    command = [
        "powermetrics",
        "--sample-rate",
        "1000",
        "--sample-count",
        str(max(1, args.seconds)),
        "--samplers",
        "cpu_power,gpu_power,ane_power,thermal",
        "--show-plimits",
    ]
    completed = subprocess.run(command, text=True, capture_output=True, check=False)
    output_path = raw / f"{args.case_id}.powermetrics.txt"
    output_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    parsed = parse_power_text(completed.stdout)
    referenced = None
    if args.result_case_id:
        referenced = find_case(run / "results.jsonl", args.result_case_id)
    decode_tps = (
        float(referenced.get("decode_tokens_per_second", 0)) if referenced else 0
    )
    result = {
        "schema_version": 1,
        "timestamp": utc_now(),
        "case_id": args.case_id,
        "powermetrics_returncode": completed.returncode,
        "duration_seconds": args.seconds,
        "raw_path": str(output_path),
        "referenced_result_case_id": args.result_case_id,
        "decode_tokens_per_second": decode_tps or None,
        **parsed,
    }
    power = result.get("average_power_watts")
    result["joules_per_output_token"] = (
        power / decode_tps if power is not None and decode_tps > 0 else None
    )
    atomic_json(raw / f"{args.case_id}.summary.json", result)
    append_jsonl(
        run / "results.jsonl",
        {"event": "power_sample", "phase": "power", **result},
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if completed.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
