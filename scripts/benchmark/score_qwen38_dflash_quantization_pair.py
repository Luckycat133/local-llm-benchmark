#!/usr/bin/env python3
"""Independently score one 8K AR/DFlash2 quantization pair."""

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
    rows = {row["arm"]: row for row in raw.get("cases", [])}
    ar, dflash = rows.get("ar"), rows.get("dflash")
    present = ar is not None and dflash is not None
    checks: dict[str, bool] = {"both_present": present}
    metrics: dict[str, float | int] = {}
    if present:
        ar_tokens = json.loads((run_dir / ar["token_ids_path"]).read_text())["token_ids"]
        dflash_tokens = json.loads((run_dir / dflash["token_ids_path"]).read_text())["token_ids"]
        checks.update(
            {
                "both_terminal": bool(ar["terminal"] and dflash["terminal"]),
                "actual_prompt_8k": all(8190 <= row["actual_prompt_tokens"] <= 8192 for row in (ar, dflash)),
                "cold_kv": ar["cached_tokens"] == 0 and dflash["cached_tokens"] == 0,
                "token_parity": ar_tokens == dflash_tokens,
                "token_count_matches": len(ar_tokens) == ar["actual_output_tokens"] and len(dflash_tokens) == dflash["actual_output_tokens"],
                "draft_rounds_observed": bool(dflash.get("draft") and dflash["draft"].get("rounds", 0) > 0),
                "accepted_drafts_observed": bool(dflash.get("draft") and dflash["draft"].get("accepted", 0) > 0),
                "output_integrity": bool(ar["output_integrity"] and dflash["output_integrity"]),
            }
        )
        metrics = {
            "actual_prompt_tokens": ar["actual_prompt_tokens"],
            "actual_output_tokens": ar["actual_output_tokens"],
            "ar_prefill_tok_s": ar["prefill_tok_s"],
            "dflash_prefill_tok_s": dflash["prefill_tok_s"],
            "ar_decode_tok_s": ar["decode_tok_s"],
            "dflash_decode_tok_s": dflash["decode_tok_s"],
            "decode_speedup": dflash["decode_tok_s"] / ar["decode_tok_s"],
            "end_to_end_speedup": ar["wall_seconds"] / dflash["wall_seconds"],
            "ar_ttft_seconds": ar["ttft_seconds"],
            "dflash_ttft_seconds": dflash["ttft_seconds"],
            "ar_peak_memory_gb": ar["mlx_peak_memory_gb"],
            "dflash_peak_memory_gb": dflash["mlx_peak_memory_gb"],
            "acceptance_rate": dflash["draft"]["acceptance_rate"],
            "completion_tokens_per_round": dflash["draft"]["completion_tokens_per_round"],
        }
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
    (run_dir / "score.json").write_text(json.dumps(score, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(score, ensure_ascii=False, indent=2))
    return 0 if compatibility_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
