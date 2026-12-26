#!/usr/bin/env python3
"""Independently score one 8K AR/DFlash2 quantization pair."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from scripts.benchmark import benchmark_io, dflash_common
except ModuleNotFoundError:
    import benchmark_io  # type: ignore[no-redef]
    import dflash_common  # type: ignore[no-redef]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir")
    args = parser.parse_args()
    run_dir = Path(args.run_dir)
    raw = benchmark_io.read_json(run_dir / "raw-results.json")
    if not isinstance(raw, dict) or raw.get("terminal") is not True:
        parser.exit(1, "Scoring rejected: raw-results.json does not confirm a completed run.\n")
    rows = {row["arm"]: row for row in raw.get("cases", [])}
    present, pair_checks, metrics = dflash_common.score_ar_dflash_target_pair(
        run_dir,
        rows.get("ar"),
        rows.get("dflash"),
        prompt_range=(8190, 8192),
        prompt_check_key="actual_prompt_8k",
        include_end_to_end_speedup=True,
    )
    checks: dict[str, bool] = {"both_present": present}
    if present:
        checks.update(pair_checks)
    contract_keys = (
        "both_present",
        "both_terminal",
        "actual_prompt_8k",
        "cold_kv",
        "token_parity",
        "token_count_matches",
        "draft_rounds_observed",
        "accepted_drafts_observed",
    )
    compatibility_passed = all(checks.get(key, False) for key in contract_keys)
    score = {
        "passed": compatibility_passed,
        "dflash_compatibility_passed": compatibility_passed,
        "benchmark_output_passed": checks.get("output_integrity", False),
        "checks": checks,
        "metrics": metrics,
    }
    benchmark_io.atomic_json(run_dir / "score.json", score)
    print(json.dumps(score, ensure_ascii=False, indent=2))
    return 0 if compatibility_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
