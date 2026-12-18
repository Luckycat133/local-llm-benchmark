#!/usr/bin/env python3
"""NVIDIA SPEED-Bench dataset loading, stratified sampling, metric aggregation, and Markdown reporting."""

from __future__ import annotations

from collections import deque
import json
import math
from pathlib import Path
import statistics
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
LOCAL_DATA_DIR = ROOT / "data" / "speed-bench"

SPEEDBENCH_CONFIGS = (
    "qualitative",
    "throughput_1k",
    "throughput_2k",
    "throughput_8k",
    "throughput_16k",
    "throughput_32k",
    "throughput_100k",
)
TURNS_PLACEHOLDER = "FULL BENCHMARK DATA SHOULD BE FETCHED FROM THE SOURCE USING SPECDEC_BENCH"

QUICK_DEFAULTS = {
    "qualitative": 22,     # 2 prompts x 11 semantic categories
    "throughput_1k": 9,    # 3 prompts x 3 entropy buckets
    "throughput_2k": 9,
    "throughput_8k": 9,
    "throughput_16k": 9,
    "throughput_32k": 9,
    "throughput_100k": 6,  # 2 prompts x 3 entropy buckets
}


def resolve_data_dir(explicit: str | Path | None = None, *, root: Path | None = None) -> Path:
    if explicit is not None:
        return Path(explicit)
    if root is not None:
        return root / "data" / "speed-bench"
    return LOCAL_DATA_DIR


def resolve_split_file(config_or_path: str | Path, data_dir: Path | None = None) -> Path:
    """Resolve a SPEED-Bench config name or explicit JSONL/parquet path."""
    candidate = Path(config_or_path)
    if candidate.exists():
        if candidate.is_dir():
            jsonl = candidate / "test.jsonl"
            if jsonl.exists():
                return jsonl
            parquet = candidate / "test.parquet"
            if parquet.exists():
                return parquet
        return candidate
    base = resolve_data_dir(data_dir)
    jsonl = base / str(config_or_path) / "test.jsonl"
    if jsonl.exists():
        return jsonl
    parquet = base / str(config_or_path) / "test.parquet"
    if parquet.exists():
        return parquet
    raise FileNotFoundError(
        f"SPEED-Bench split '{config_or_path}' not found under {base}. "
        f"Run `python3 scripts/benchmark/prepare_speedbench.py --config {config_or_path}` first."
    )


def stratified_select(records: list[dict[str, Any]], limit: int | None) -> list[dict[str, Any]]:
    """Deterministic round-robin stratified sampling across ``category``."""
    if limit is None or limit >= len(records):
        return list(records)
    if limit <= 0:
        return []
    buckets: dict[str, list[dict[str, Any]]] = {}
    for row in records:
        buckets.setdefault(str(row.get("category") or "default"), []).append(row)
    if len(buckets) <= 1:
        return list(records[:limit])
    active = deque(iter(items) for items in buckets.values())
    selected: list[dict[str, Any]] = []
    while active and len(selected) < limit:
        category = active.popleft()
        record = next(category, None)
        if record is not None:
            selected.append(record)
            active.append(category)
    return selected


def load_speedbench_requests(
    config_or_path: str | Path,
    *,
    data_dir: Path | None = None,
    num_samples: int | None = None,
    categories: list[str] | None = None,
    max_turns: int | None = None,
) -> list[dict[str, Any]]:
    """Load resolved SPEED-Bench requests from JSONL (or parquet fallback)."""
    split_file = resolve_split_file(config_or_path, data_dir=data_dir)
    records: list[dict[str, Any]] = []
    if split_file.suffix == ".jsonl":
        # JSONL splits at LF (including CRLF), not at Unicode separators inside prompts.
        with split_file.open(encoding="utf-8", newline="\n") as handle:
            for line in handle:
                if line.strip():
                    records.append(json.loads(line))
    elif split_file.suffix == ".parquet":
        try:
            import pyarrow.parquet as pq  # type: ignore

            table = pq.read_table(split_file)
            records = table.to_pylist()
        except ImportError as exc:
            raise RuntimeError(
                f"Cannot read {split_file} without pyarrow; run prepare_speedbench.py to export test.jsonl"
            ) from exc
    else:
        raise ValueError(f"Unsupported SPEED-Bench split format: {split_file}")

    for row in records:
        turns = row.get("turns")
        if not turns:
            raise ValueError(f"Empty turns in question_id={row.get('question_id')}")
        if not isinstance(turns, list):
            continue  # Report malformed containers only if the row is selected.
        for turn in turns:
            if isinstance(turn, str) and turn.startswith(TURNS_PLACEHOLDER):
                raise ValueError(
                    f"Unresolved SPEED-Bench placeholder in question_id={row.get('question_id')}. "
                    "Re-run prepare_speedbench.py first."
                )

    if categories:
        allowed = set(categories)
        records = [r for r in records if r.get("category") in allowed]

    selected = stratified_select(records, num_samples)
    for row in selected:
        turns = row["turns"]
        if isinstance(turns, list) and max_turns is not None and max_turns > 0:
            turns = turns[:max_turns]
            row["turns"] = turns
        if not isinstance(turns, list) or not all(isinstance(turn, str) for turn in turns):
            raise ValueError(f"Invalid selected SPEED-Bench turns for question_id={row.get('question_id')!r}")
    return selected


def _compute_stats(values: list[float]) -> dict[str, Any]:
    if not values:
        return {"count": 0, "min": None, "max": None, "mean": None, "std": None, "quantiles": {}}
    ordered = sorted(values)
    n = len(ordered)

    def percentile(q: float) -> float:
        if n == 1:
            return ordered[0]
        pos = q * (n - 1)
        lo = int(math.floor(pos))
        hi = int(math.ceil(pos))
        if lo == hi:
            return ordered[lo]
        return ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)

    mean_v = statistics.mean(ordered)
    std_v = statistics.pstdev(ordered) if n > 1 else 0.0
    return {
        "count": n,
        "min": round(ordered[0], 4),
        "max": round(ordered[-1], 4),
        "mean": round(mean_v, 4),
        "std": round(std_v, 4),
        "quantiles": {
            "0.25": round(percentile(0.25), 4),
            "0.5": round(percentile(0.5), 4),
            "0.75": round(percentile(0.75), 4),
        },
    }


def aggregate_speedbench_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute SPEED-Bench timing, acceptance rate, and domain/entropy summaries."""
    completed = [r for r in rows if r.get("event") == "request_end" and r.get("status") == "ok"]
    if not completed:
        return {"timing": {}, "acceptance_rate": {}, "specbench": {"completed_requests": 0}}

    total_output_tokens = sum(r["output_tokens"] for r in completed)
    total_wall = sum(r["wall_seconds"] for r in completed)
    e2e_times = [r["wall_seconds"] for r in completed]
    ttft_times = [r["ttft_seconds"] for r in completed]
    prefill_rates = [r["prefill_tok_s"] for r in completed if r.get("prefill_tok_s") is not None]
    decode_rates = [r["decode_tok_s"] for r in completed if r.get("decode_tok_s") is not None]
    tpot_ms = [
        (r["decode_seconds"] * 1000.0 / r["output_tokens"])
        for r in completed
        if r.get("decode_seconds", 0) > 0 and r.get("output_tokens", 0) > 0
    ]

    timing = {
        "Output TPS": round(total_output_tokens / total_wall, 4) if total_wall > 0 else None,
        "E2E Request Time": _compute_stats(e2e_times),
        "TTFT Time": _compute_stats(ttft_times),
        "Prefill Tokens Per Second": _compute_stats(prefill_rates),
        "Request Generation Tokens Per Second": _compute_stats(decode_rates),
        "Request Generation Step Time (ms)": _compute_stats(tpot_ms),
        "Number of Output Tokens": _compute_stats([float(r["output_tokens"]) for r in completed]),
    }

    req_al = {r["question_id"]: round(r["acceptance_length"], 4) for r in completed}
    req_ar = {r["question_id"]: round(r["draft_acceptance_rate"], 4) for r in completed}
    by_cat: dict[str, list[dict[str, Any]]] = {}
    for r in completed:
        by_cat.setdefault(r["category"], []).append(r)

    category_summary: dict[str, Any] = {}
    category_al: dict[str, float] = {}
    category_ar: dict[str, float] = {}
    for cat, items in sorted(by_cat.items()):
        cat_al = statistics.mean(i["acceptance_length"] for i in items)
        cat_ar = statistics.mean(i["draft_acceptance_rate"] for i in items)
        cat_dec = [i["decode_tok_s"] for i in items if i.get("decode_tok_s") is not None]
        cat_pre = [i["prefill_tok_s"] for i in items if i.get("prefill_tok_s") is not None]
        category_al[cat] = round(cat_al, 4)
        category_ar[cat] = round(cat_ar, 4)
        category_summary[cat] = {
            "count": len(items),
            "avg_prompt_tokens": round(statistics.mean(i["prompt_tokens"] for i in items), 1),
            "avg_output_tokens": round(statistics.mean(i["output_tokens"] for i in items), 1),
            "avg_acceptance_length": round(cat_al, 4),
            "avg_draft_acceptance_rate": round(cat_ar, 4),
            "avg_ttft_seconds": round(statistics.mean(i["ttft_seconds"] for i in items), 4),
            "avg_prefill_tok_s": round(statistics.mean(cat_pre), 2) if cat_pre else None,
            "avg_decode_tok_s": round(statistics.mean(cat_dec), 2) if cat_dec else None,
        }

    avg_al = statistics.mean(r["acceptance_length"] for r in completed)
    avg_ar = statistics.mean(r["draft_acceptance_rate"] for r in completed)
    acceptance_rate = {
        "Average_AL": round(avg_al, 4),
        "Average_Draft_Acceptance": round(avg_ar, 4),
        "Category_AL": category_al,
        "Category_Draft_Acceptance": category_ar,
        "Request_AL": req_al,
        "Request_Draft_Acceptance": req_ar,
    }
    specbench = {
        "completed_requests": len(completed),
        "Average_AL": round(avg_al, 4),
        "Average_Draft_Acceptance": round(avg_ar, 4),
        "Output_TPS": timing["Output TPS"],
        "Category_Breakdown": category_summary,
    }
    return {"timing": timing, "acceptance_rate": acceptance_rate, "specbench": specbench}


def render_report_cn(
    run_id: str,
    cfg: dict[str, Any],
    aggregated: dict[str, Any],
) -> str:
    spec = aggregated.get("specbench", {})
    timing = aggregated.get("timing", {})
    lines = [
        f"# SPEED-Bench 评测报告 (`{run_id}`)",
        "",
        f"- **数据集**：`nvidia/SPEED-Bench` (`{cfg.get('config')}`)，样本数 `{spec.get('completed_requests', 0)}`",
        f"- **后端 / 模型**：`{cfg.get('backend')}` / `{cfg.get('model')}` (`{cfg.get('base_url')}`)",
        f"- **平均 Acceptance Length (AL)**：`{spec.get('Average_AL')}` tokens/step",
        f"- **平均 Draft 接受率**：`{spec.get('Average_Draft_Acceptance')}`",
        f"- **端到端 Output TPS**：`{timing.get('Output TPS')}` tok/s",
        "",
        "## 分类统计（Domain / Entropy）",
        "",
        "| Category | N | Avg Prompt | Avg Output | AL (tok/step) | Draft Accept | TTFT (s) | Prefill (tok/s) | Decode (tok/s) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for cat, item in spec.get("Category_Breakdown", {}).items():
        lines.append(
            f"| {cat} | {item['count']} | {item['avg_prompt_tokens']} | {item['avg_output_tokens']} | "
            f"{item['avg_acceptance_length']} | {item['avg_draft_acceptance_rate']} | "
            f"{item['avg_ttft_seconds']} | {item['avg_prefill_tok_s']} | {item['avg_decode_tok_s']} |"
        )
    return "\n".join(lines) + "\n"
