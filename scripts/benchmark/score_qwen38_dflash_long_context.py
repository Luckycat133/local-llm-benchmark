#!/usr/bin/env python3
"""Independent scoring for the Qwen3.8 DFlash2 long-context sweep."""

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
    cases = {(int(row["target"]), row["arm"]): row for row in raw.get("cases", [])}
    targets = (8192, 16384, 32768, 65536)
    target_scores = []
    for target in targets:
        present, checks, metrics = dflash_common.score_ar_dflash_target_pair(
            run_dir,
            cases.get((target, "ar")),
            cases.get((target, "dflash")),
            prompt_range=(target - 2, target),
        )
        target_scores.append(
            {
                "target": target,
                "passed": present and all(checks.values()),
                "checks": checks,
                "metrics": metrics,
            }
        )
    score = {
        "passed": raw.get("terminal") is True and all(row["passed"] for row in target_scores),
        "targets": target_scores,
    }
    benchmark_io.atomic_json(run_dir / "score.json", score)
    print(json.dumps(score, ensure_ascii=False, indent=2))
    return 0 if score["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
