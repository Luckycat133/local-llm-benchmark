#!/usr/bin/env python3
"""Independently gate a Qwen3.8 AR/DFlash2 paired sanity result."""

from __future__ import annotations

import argparse
from collections import Counter
import json
import statistics
from pathlib import Path

try:
    from scripts.benchmark import benchmark_io
except ModuleNotFoundError:
    import benchmark_io  # type: ignore[no-redef]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("raw_results")
    parser.add_argument("score_output")
    args = parser.parse_args()
    data = benchmark_io.read_json(Path(args.raw_results))
    recorded_arms = data.get("arms", [])
    by_name = {arm["arm"]: arm for arm in recorded_arms}
    required = ("ar_1", "ar_2", "dflash_1", "dflash_2")
    counts = Counter(arm["arm"] for arm in recorded_arms)
    duplicates = [name for name in required if counts[name] > 1]
    checks = {
        "run_terminal": data.get("terminal") is True,
        "all_arms_present": all(name in by_name for name in required),
    }
    if duplicates:
        checks["unique_required_arms"] = False
    if checks["all_arms_present"] and not duplicates:
        arms = [by_name[name] for name in required]
        reference = by_name["ar_1"]["token_ids"]
        checks.update(
            {
                "all_arms_terminal": all(arm.get("terminal") for arm in arms),
                "all_have_actual_tokens": all(
                    arm.get("generation_tokens", 0) > 0
                    and len(arm.get("token_ids", [])) == arm.get("generation_tokens")
                    for arm in arms
                ),
                "greedy_token_parity": all(
                    by_name[name]["token_ids"] == reference for name in required
                ),
                "dflash_has_rounds": all(
                    by_name[name].get("draft")
                    and by_name[name]["draft"].get("rounds", 0) > 0
                    for name in ("dflash_1", "dflash_2")
                ),
                "dflash_has_accepted_tokens": all(
                    by_name[name].get("draft")
                    and by_name[name]["draft"].get("accepted", 0) > 0
                    for name in ("dflash_1", "dflash_2")
                ),
                "cold_kv": all(arm.get("cached_tokens") == 0 for arm in arms),
            }
        )
        ar_tps = statistics.median(
            [by_name["ar_1"]["generation_tps"], by_name["ar_2"]["generation_tps"]]
        )
        dflash_tps = statistics.median(
            [by_name["dflash_1"]["generation_tps"], by_name["dflash_2"]["generation_tps"]]
        )
        metrics = {
            "ar_decode_tps_median": ar_tps,
            "dflash_decode_tps_median": dflash_tps,
            "decode_speedup": dflash_tps / ar_tps if ar_tps else None,
            "dflash_acceptance_rate_median": statistics.median(
                [
                    by_name["dflash_1"]["draft"]["acceptance_rate"],
                    by_name["dflash_2"]["draft"]["acceptance_rate"],
                ]
            ),
            "dflash_completion_tokens_per_round_median": statistics.median(
                [
                    by_name["dflash_1"]["draft"]["completion_tokens_per_round"],
                    by_name["dflash_2"]["draft"]["completion_tokens_per_round"],
                ]
            ),
        }
    else:
        metrics = {}
    passed = all(checks.values())
    score = {"passed": passed, "checks": checks, "metrics": metrics}
    if duplicates:
        score["duplicate_required_arms"] = duplicates
    benchmark_io.atomic_json(Path(args.score_output), score)
    print(json.dumps(score, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
