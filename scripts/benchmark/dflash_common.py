#!/usr/bin/env python3
"""Shared speculative decoding (DFlash2 / MTP) row parsing, pair scoring, and audit helpers."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import statistics
from typing import Any, Sequence

try:
    from scripts.benchmark import benchmark_io
except ModuleNotFoundError:
    import benchmark_io  # type: ignore[no-redef]

EXPECTED_RETAIN_ROWS: tuple[str, ...] = tuple(f"ROW {index:03d} | RETAIN" for index in range(1, 129))
DEFAULT_LLAMA_ARMS: tuple[str, ...] = ("off_1", "on_1", "on_2", "off_2")


def parse_retain_rows(text: str) -> list[str]:
    """Extract post-thinking ROW lines stripped of trailing special tokens."""
    body = text.rsplit("</think>", 1)[-1]
    cleaned = re.sub(r"<\|[^>]+\|>", "", body)
    return [
        line.split("<|")[0].strip()
        for line in cleaned.splitlines()
        if line.strip().startswith("ROW ")
    ]


def compute_draft_delta(
    draft_before: Sequence[float | int] | None,
    draft_after: Sequence[float | int] | None,
    generation_tokens: int,
) -> dict[str, float | int] | None:
    """Compute speculative rounds, accepted tokens, acceptance rate, and tokens/round."""
    if draft_before is None or draft_after is None:
        return None
    rounds = int(draft_after[0] - draft_before[0])
    accepted = float(draft_after[1] - draft_before[1])
    drafted = int(draft_after[2] - draft_before[2])
    return {
        "rounds": rounds,
        "accepted": accepted,
        "drafted": drafted,
        "acceptance_rate": accepted / drafted if drafted else 0.0,
        "completion_tokens_per_round": generation_tokens / rounds if rounds else 0.0,
    }


def verify_throughput_formulas(row: dict[str, Any], *, tol: float = 1e-6) -> tuple[bool, bool]:
    """Verify prefill_tok_s == actual_prompt_tokens / prefill_seconds and decode_tok_s == actual_output_tokens / decode_seconds."""
    prefill_ok = abs(row["prefill_tok_s"] - row["actual_prompt_tokens"] / row["prefill_seconds"]) < tol
    decode_ok = abs(row["decode_tok_s"] - row["actual_output_tokens"] / row["decode_seconds"]) < tol
    return prefill_ok, decode_ok


def score_ar_dflash_target_pair(
    run_dir: Path,
    ar: dict[str, Any] | None,
    dflash: dict[str, Any] | None,
    *,
    prompt_range: tuple[int, int],
    prompt_check_key: str = "actual_prompt_in_range",
    include_end_to_end_speedup: bool = False,
) -> tuple[bool, dict[str, bool], dict[str, float | int]]:
    """Independently score a paired AR + DFlash2 case at a target prompt length."""
    present = ar is not None and dflash is not None
    if not present:
        return False, {"both_present": False}, {}
    assert ar is not None and dflash is not None
    lo, hi = prompt_range
    ar_tokens = benchmark_io.read_json(run_dir / ar["token_ids_path"])["token_ids"]
    dflash_tokens = benchmark_io.read_json(run_dir / dflash["token_ids_path"])["token_ids"]
    checks: dict[str, bool] = {
        "both_terminal": bool(ar["terminal"] and dflash["terminal"]),
        prompt_check_key: all(lo <= row["actual_prompt_tokens"] <= hi for row in (ar, dflash)),
        "cold_kv": bool(ar["cached_tokens"] == 0 and dflash["cached_tokens"] == 0),
        "token_parity": ar_tokens == dflash_tokens,
        "token_count_matches": (
            len(ar_tokens) == ar["actual_output_tokens"]
            and len(dflash_tokens) == dflash["actual_output_tokens"]
        ),
        "output_integrity": bool(ar["output_integrity"] and dflash["output_integrity"]),
        "draft_rounds_observed": bool(dflash.get("draft") and dflash["draft"].get("rounds", 0) > 0),
        "accepted_drafts_observed": bool(dflash.get("draft") and dflash["draft"].get("accepted", 0) > 0),
    }
    metrics: dict[str, float | int] = {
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
        "completion_tokens_per_round": dflash["draft"]["completion_tokens_per_round"],
    }
    if include_end_to_end_speedup:
        metrics["end_to_end_speedup"] = ar["wall_seconds"] / dflash["wall_seconds"]
    return True, checks, metrics


def summarize_llama_dflash_arms(
    rows: Sequence[dict[str, Any]],
    target_prompt_tokens: int = 8192,
    arms_order: Sequence[str] = DEFAULT_LLAMA_ARMS,
) -> dict[str, Any]:
    """Summarize 4-arm greedy fixed-prompt llama-server OFF/ON DFlash runs."""
    by_arm = {r["arm"]: r for r in rows if r.get("event") == "independently_scored"}
    if set(by_arm) != set(arms_order):
        return {"status": "incomplete", "completed_arms": list(by_arm)}
    arms = list(by_arm.values())
    gates = {
        "cold_kv": all(r["cached_tokens"] == 0 for r in arms),
        "actual_target_input": all(
            target_prompt_tokens * 0.95 <= (r["actual_prompt_tokens"] or 0) <= target_prompt_tokens * 1.05
            for r in arms
        ),
        "equal_input_tokens": len({r["actual_prompt_tokens"] for r in arms}) == 1,
        "equal_output_tokens": len({r["actual_output_tokens"] for r in arms}) == 1,
        "streamed_first_output": all(r["ttft_seconds"] is not None for r in arms),
        "natural_terminal": all(r["stop_type"] in ("eos", "word") for r in arms),
        "all_independent_scores_pass": all(r["score"]["passed"] for r in arms),
        "output_parity": len({r["output_sha256"] for r in arms}) == 1,
        "actual_tokens_and_timings": all(
            r["actual_output_tokens"] and r["decode_tok_s"] and r["prefill_tok_s"] for r in arms
        ),
        "off_no_drafting": all(by_arm[a]["draft_n"] == 0 for a in ("off_1", "off_2")),
        "on_drafting_observed": all(
            by_arm[a]["draft_n"] > 0 and by_arm[a]["draft_n_accepted"] > 0 for a in ("on_1", "on_2")
        ),
    }
    result: dict[str, Any] = {
        "status": "complete",
        "target_prompt_tokens": target_prompt_tokens,
        "gates": gates,
        "comparison_valid": all(gates.values()),
        "scope": "Greedy fixed-prompt compatibility/speed diagnostic, not official quality benchmark",
    }
    if all(gates.values()):
        off = statistics.median(by_arm[a]["decode_tok_s"] for a in ("off_1", "off_2"))
        on = statistics.median(by_arm[a]["decode_tok_s"] for a in ("on_1", "on_2"))
        result.update(
            decode_speedup=on / off,
            off_decode_tok_s=off,
            on_decode_tok_s=on,
            end_to_end_speedup=(
                statistics.median(by_arm[a]["wall_seconds"] for a in ("off_1", "off_2"))
                / statistics.median(by_arm[a]["wall_seconds"] for a in ("on_1", "on_2"))
            ),
        )
    return result


def summarize_speedbench_dflash_arms(
    rows: Sequence[dict[str, Any]],
    arms_order: Sequence[str] = DEFAULT_LLAMA_ARMS,
) -> dict[str, Any]:
    """Aggregate SPEED-Bench 4-arm OFF/ON speculative decoding comparison."""
    by_arm = {r["arm"]: r for r in rows if r.get("event") == "speedbench_arm_scored"}
    if set(by_arm) != set(arms_order):
        return {"status": "incomplete", "completed_arms": list(by_arm)}
    off_arms = [by_arm[a] for a in ("off_1", "off_2")]
    on_arms = [by_arm[a] for a in ("on_1", "on_2")]
    off_tps = statistics.median(a["decode_tok_s"] for a in off_arms)
    on_tps = statistics.median(a["decode_tok_s"] for a in on_arms)
    off_wall = statistics.median(a["wall_seconds"] for a in off_arms)
    on_wall = statistics.median(a["wall_seconds"] for a in on_arms)
    on_al = statistics.median(a["average_al"] for a in on_arms)
    on_accept = statistics.median(a["average_draft_acceptance"] for a in on_arms)
    gates = {
        "all_arms_completed": all(a.get("completed_requests", 0) > 0 for a in by_arm.values()),
        "equal_request_counts": len({a.get("completed_requests") for a in by_arm.values()}) == 1,
        "off_no_drafting": all(a.get("average_draft_acceptance", 0.0) == 0.0 for a in off_arms),
        "on_drafting_observed": all(
            a.get("average_al", 1.0) > 1.0 or a.get("average_draft_acceptance", 0.0) > 0.0
            for a in on_arms
        ),
    }
    categories: dict[str, Any] = {}
    all_cats: set[str] = set()
    for a in by_arm.values():
        all_cats.update((a.get("category_al") or {}).keys())
    for cat in sorted(all_cats):
        cat_off = [
            a["category_decode_tok_s"][cat]
            for a in off_arms
            if cat in (a.get("category_decode_tok_s") or {}) and a["category_decode_tok_s"][cat]
        ]
        cat_on = [
            a["category_decode_tok_s"][cat]
            for a in on_arms
            if cat in (a.get("category_decode_tok_s") or {}) and a["category_decode_tok_s"][cat]
        ]
        cat_al = [a["category_al"][cat] for a in on_arms if cat in (a.get("category_al") or {})]
        categories[cat] = {
            "off_decode_tok_s": statistics.median(cat_off) if cat_off else None,
            "on_decode_tok_s": statistics.median(cat_on) if cat_on else None,
            "decode_speedup": (
                (statistics.median(cat_on) / statistics.median(cat_off))
                if (cat_off and cat_on and statistics.median(cat_off) > 0)
                else None
            ),
            "on_al": statistics.median(cat_al) if cat_al else None,
        }
    return {
        "status": "complete",
        "dataset": "nvidia/SPEED-Bench",
        "gates": gates,
        "comparison_valid": all(gates.values()),
        "off_decode_tok_s": off_tps,
        "on_decode_tok_s": on_tps,
        "decode_speedup": (on_tps / off_tps) if off_tps > 0 else None,
        "end_to_end_speedup": (off_wall / on_wall) if on_wall > 0 else None,
        "on_average_al": on_al,
        "on_draft_acceptance": on_accept,
        "categories": categories,
    }


def write_exclusive_json(path: Path, payload: Any) -> None:
    """Create a brand-new immutable audit JSON artifact with O_EXCL and fsync."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def acquire_nonblocking_flock(handle: Any) -> None:
    """Acquire an exclusive non-blocking file lock on POSIX; no-op fallback if fcntl is unavailable."""
    try:
        import fcntl
    except ImportError:
        return
    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
