#!/usr/bin/env python3
"""Independent scoring for the Qwen3.8 DFlash2 long-context sweep."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir")
    args = parser.parse_args()
    run_dir = Path(args.run_dir)
    raw = json.loads((run_dir / "raw-results.json").read_text())
    cases = {(int(row["target"]), row["arm"]): row for row in raw.get("cases", [])}
    targets = (8192, 16384, 32768, 65536)
    target_scores = []
    for target in targets:
        ar = cases.get((target, "ar"))
        dflash = cases.get((target, "dflash"))
        present = ar is not None and dflash is not None
        if present:
            ar_tokens = json.loads((run_dir / ar["token_ids_path"]).read_text())["token_ids"]
            dflash_tokens = json.loads(
                (run_dir / dflash["token_ids_path"]).read_text()
            )["token_ids"]
            checks = {
                "both_terminal": ar["terminal"] and dflash["terminal"],
                "actual_prompt_in_range": all(
                    target - 2 <= row["actual_prompt_tokens"] <= target
                    for row in (ar, dflash)
                ),
                "cold_kv": ar["cached_tokens"] == 0 and dflash["cached_tokens"] == 0,
                "token_parity": ar_tokens == dflash_tokens,
                "token_count_matches": (
                    len(ar_tokens) == ar["actual_output_tokens"]
                    and len(dflash_tokens) == dflash["actual_output_tokens"]
                ),
                "output_integrity": ar["output_integrity"] and dflash["output_integrity"],
                "draft_rounds_observed": bool(
                    dflash.get("draft") and dflash["draft"].get("rounds", 0) > 0
                ),
                "accepted_drafts_observed": bool(
                    dflash.get("draft") and dflash["draft"].get("accepted", 0) > 0
                ),
            }
            metrics = {
                "actual_prompt_tokens": ar["actual_prompt_tokens"],
                "actual_output_tokens": ar["actual_output_tokens"],
                "ar_prefill_tok_s": ar["prefill_tok_s"],
                "dflash_prefill_tok_s": dflash["prefill_tok_s"],
                "ar_decode_tok_s": ar["decode_tok_s"],
                "dflash_decode_tok_s": dflash["decode_tok_s"],
                "decode_speedup": dflash["decode_tok_s"] / ar["decode_tok_s"],
                "ar_ttft_seconds": ar["ttft_seconds"],
                "dflash_ttft_seconds": dflash["ttft_seconds"],
                "ar_peak_memory_gb": ar["mlx_peak_memory_gb"],
                "dflash_peak_memory_gb": dflash["mlx_peak_memory_gb"],
                "acceptance_rate": dflash["draft"]["acceptance_rate"],
                "completion_tokens_per_round": dflash["draft"][
                    "completion_tokens_per_round"
                ],
            }
        else:
            checks = {"both_present": False}
            metrics = {}
        target_scores.append(
            {
                "target": target,
                "passed": present and all(checks.values()),
                "checks": checks,
                "metrics": metrics,
            }
        )
    score = {
        "passed": raw.get("terminal") is True
        and all(row["passed"] for row in target_scores),
        "targets": target_scores,
    }
    (run_dir / "score.json").write_text(
        json.dumps(score, ensure_ascii=False, indent=2) + "\n"
    )
    print(json.dumps(score, ensure_ascii=False, indent=2))
    return 0 if score["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
