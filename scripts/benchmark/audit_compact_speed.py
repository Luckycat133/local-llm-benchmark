#!/usr/bin/env python3
"""Independent, read-only raw checks; derived audit never replaces run evidence."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

try:
    from scripts.benchmark import benchmark_io, dflash_common
except ModuleNotFoundError:
    import benchmark_io  # type: ignore[no-redef]
    import dflash_common  # type: ignore[no-redef]

ROOT = Path(__file__).resolve().parents[2]
EXPECTED_ROWS = list(dflash_common.EXPECTED_RETAIN_ROWS)
# The persisted classification must agree with the CLI's independent audit gate.
REQUIRED_EVIDENCE_CHECKS = (
    "declared_integrity_matches_raw",
    "token_count_matches",
    "prefill_formula_matches",
    "decode_formula_matches",
)


def audit(run_id: str) -> dict[str, Any]:
    run = ROOT / "runs" / run_id
    score = (
        benchmark_io.read_json(run / "scorecard.json")
        if (run / "scorecard.json").exists()
        else {"cases": []}
    )
    entries: list[dict[str, Any]] = []
    for row in score["cases"]:
        name = f"{row['target']}-mtp{row['mtp_depth']}" if "mtp_depth" in row else str(row["target"])
        response = run / "raw" / f"{name}.response.txt"
        rows = dflash_common.parse_retain_rows(response.read_text(encoding="utf-8"))
        tokens_path = run / "raw" / f"{name}.tokens.jsonl"
        token_count = None
        done = None
        if tokens_path.exists():
            events = benchmark_io.read_jsonl(tokens_path)
            token_count = len(events)
            done = bool(events and events[-1].get("done"))
        prefill_ok, decode_ok = dflash_common.verify_throughput_formulas(row)
        row_exact = rows == EXPECTED_ROWS
        checks = {
            "row128_exact": row_exact,
            "declared_integrity_matches_raw": bool(row["output_integrity"]) == row_exact,
            "natural_stop": row["finish_reason"] == "stop",
            "raw_token_count": token_count,
            "raw_done": done,
            "token_count_matches": token_count is None or token_count == row["actual_output_tokens"],
            "prefill_formula_matches": prefill_ok,
            "decode_formula_matches": decode_ok,
        }
        entries.append(
            {
                "run": run_id,
                "case": name,
                "source": str(response.relative_to(ROOT)),
                "classification": (
                    "valid_fixed_output_speed"
                    if (checks["row128_exact"] and checks["natural_stop"]
                        and all(checks[key] for key in REQUIRED_EVIDENCE_CHECKS))
                    else "terminal_output_invalid_speed_observation"
                ),
                "metrics": {
                    k: row[k]
                    for k in (
                        "actual_prompt_tokens",
                        "actual_output_tokens",
                        "prefill_tok_s",
                        "decode_tok_s",
                        "wall_seconds",
                    )
                },
                "checks": checks,
            }
        )
    state = benchmark_io.read_json(run / "state.json")
    terminal_names = {x["case"] for x in entries}
    return {
        "run": run_id,
        "recorded_state": state,
        "cases": entries,
        "not_terminal_cases": sorted(
            p.stem.replace(".tokens", "")
            for p in (run / "raw").glob("*.tokens.jsonl")
            if p.stem.replace(".tokens", "") not in terminal_names
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("runs", nargs="+")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    payload = {"reviewed_at": benchmark_io.utc_now(), "runs": [audit(x) for x in args.runs]}
    dflash_common.write_exclusive_json(Path(args.output), payload)
    for item in payload["runs"]:
        print(
            item["run"],
            [(row["case"], row["classification"]) for row in item["cases"]],
            "nonterminal",
            item["not_terminal_cases"],
        )
    assert all(
        row["checks"][key]
        for item in payload["runs"]
        for row in item["cases"]
        for key in REQUIRED_EVIDENCE_CHECKS
    )


if __name__ == "__main__":
    main()
