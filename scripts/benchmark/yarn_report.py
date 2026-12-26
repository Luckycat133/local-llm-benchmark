#!/usr/bin/env python3
"""CSV, paired scorecard, power enrichment, and Markdown report generation for YaRN runs."""

from __future__ import annotations

from pathlib import Path
from sys import float_info
from typing import Any

try:
    from scripts.benchmark import benchmark_io, benchmark_telemetry
except ModuleNotFoundError:
    import benchmark_io  # type: ignore[no-redef]
    import benchmark_telemetry  # type: ignore[no-redef]

utc_now = benchmark_io.utc_now
iter_jsonl = benchmark_io.read_jsonl
atomic_json = benchmark_io.atomic_json
atomic_csv = benchmark_io.atomic_csv
atomic_text = benchmark_io.atomic_text
read_mactop_samples = benchmark_telemetry.read_mactop_samples
power_summary = benchmark_telemetry.power_summary
PROFILE_ORDER = ("native", "yarn2", "yarn4")


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    atomic_csv(path, fieldnames, rows)


def case_rows(results_path: Path) -> list[dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for row in iter_jsonl(results_path):
        if row.get("event") == "case_end" and row.get("case_id"):
            latest[str(row["case_id"])] = row
        elif row.get("event") == "score_revision" and row.get("case_id") in latest:
            latest[str(row["case_id"])]["score"] = row["score"]
    return list(latest.values())


def _token_count(row: dict[str, Any], field: str) -> int | None:
    value = row.get(field)
    return value if type(value) is int and value >= 0 else None


def _token_label(row: dict[str, Any], field: str) -> str:
    value = _token_count(row, field)
    return str(value) if value is not None else "—"


def enrich_power(rows: list[dict[str, Any]], samples: list[dict[str, Any]]) -> None:
    for row in rows:
        start = row.get("started_epoch")
        end = row.get("ended_epoch")
        if isinstance(start, (int, float)) and isinstance(end, (int, float)):
            row["power"] = power_summary(samples, float(start), float(end))
            energy = row["power"].get("system_energy_estimate_j")
            prompt_tokens = _token_count(row, "actual_prompt_tokens")
            output_tokens = _token_count(row, "output_tokens")
            row["power"]["joules_per_input_token"] = (
                energy / prompt_tokens
                if isinstance(energy, (int, float)) and prompt_tokens
                else None
            )
            row["power"]["joules_per_output_token"] = (
                energy / output_tokens
                if isinstance(energy, (int, float)) and output_tokens
                else None
            )


def ratio(numerator: Any, denominator: Any) -> float | None:
    if not isinstance(numerator, (int, float)) or not isinstance(denominator, (int, float)):
        return None
    if denominator == 0:
        return None
    return numerator / denominator


def _resources(row: dict[str, Any]) -> dict[str, Any]:
    resources = row.get("resources")
    return resources if isinstance(resources, dict) else {}


def _peak_rss_delta_gib(baseline: dict[str, Any], candidate: dict[str, Any]) -> float | None:
    before = _resources(baseline).get("server_rss_peak_gib")
    after = _resources(candidate).get("server_rss_peak_gib")
    if not all(type(v) in (int, float) and 0 <= v <= float_info.max for v in (before, after)):
        return None
    return after - before


def _score(row: dict[str, Any]) -> dict[str, Any]:
    score = row.get("score")
    return score if isinstance(score, dict) else {}


def _score_delta(baseline: dict[str, Any], candidate: dict[str, Any], field: str) -> float | None:
    left, right = baseline.get(field), candidate.get(field)
    if not all(type(value) in (int, float) and 0 <= value <= float_info.max for value in (left, right)):
        return None
    return left - right


def paired_comparisons(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    successful = {}
    for row in rows:
        target = _token_count(row, "target_prompt_tokens")
        if row.get("status") == "success" and target:
            successful[(row.get("profile"), target)] = row
    comparisons: list[dict[str, Any]] = []
    pairs = (("native", "yarn2"), ("native", "yarn4"), ("yarn2", "yarn4"))
    for baseline_name, candidate_name in pairs:
        common = sorted(
            target
            for profile, target in successful
            if profile == baseline_name and (candidate_name, target) in successful
        )
        for target in common:
            baseline = successful[(baseline_name, target)]
            candidate = successful[(candidate_name, target)]
            actual = _token_count(baseline, "actual_prompt_tokens")
            if not actual or actual != _token_count(candidate, "actual_prompt_tokens"):
                continue
            baseline_score = _score(baseline)
            candidate_score = _score(candidate)
            baseline_power = baseline.get("power", {})
            candidate_power = candidate.get("power", {})
            comparisons.append(
                {
                    "baseline": baseline_name,
                    "candidate": candidate_name,
                    "target_prompt_tokens": target,
                    "actual_prompt_tokens": actual,
                    "attention_loss_points": _score_delta(baseline_score, candidate_score, "attention_score"),
                    "overall_quality_loss_points": _score_delta(baseline_score, candidate_score, "overall_score"),
                    "prefill_speed_ratio": ratio(
                        candidate.get("prefill_tok_s"), baseline.get("prefill_tok_s")
                    ),
                    "ttft_multiplier": ratio(
                        candidate.get("ttft_seconds"), baseline.get("ttft_seconds")
                    ),
                    "decode_speed_ratio": ratio(
                        candidate.get("decode_tok_s"), baseline.get("decode_tok_s")
                    ),
                    "peak_rss_delta_gib": _peak_rss_delta_gib(baseline, candidate),
                    "average_power_delta_w": (
                        candidate_power.get("average_total_power_w", 0)
                        - baseline_power.get("average_total_power_w", 0)
                    ) if candidate_power.get("average_total_power_w") is not None
                    and baseline_power.get("average_total_power_w") is not None else None,
                    "energy_ratio": ratio(
                        candidate_power.get("system_energy_estimate_j"),
                        baseline_power.get("system_energy_estimate_j"),
                    ),
                }
            )
    return comparisons


def flatten_summary(row: dict[str, Any]) -> dict[str, Any]:
    score = _score(row)
    positions = score.get("position_accuracy", {})
    resources = _resources(row)
    power = row.get("power", {})
    return {
        "profile": row.get("profile"),
        "profile_label": row.get("profile_label"),
        "target_prompt_tokens": row.get("target_prompt_tokens"),
        "actual_prompt_tokens": row.get("actual_prompt_tokens"),
        "output_tokens": row.get("output_tokens"),
        "status": row.get("status"),
        "overall_score": score.get("overall_score"),
        "attention_score": score.get("attention_score"),
        "beginning_accuracy": positions.get("beginning"),
        "middle_accuracy": positions.get("middle"),
        "end_accuracy": positions.get("end"),
        "reasoning_score": score.get("reasoning_score"),
        "instruction_score": score.get("instruction_score"),
        "output_integrity_score": score.get("output_integrity_score"),
        "prefill_tok_s": row.get("prefill_tok_s"),
        "ttft_seconds": row.get("ttft_seconds"),
        "decode_tok_s": row.get("decode_tok_s"),
        "wall_seconds": row.get("client_wall_seconds"),
        "tokens_cached": row.get("tokens_cached"),
        "truncated": row.get("truncated"),
        "server_rss_peak_gib": resources.get("server_rss_peak_gib"),
        "swap_peak_gib": resources.get("swap_peak_gib"),
        "memory_free_min_percent": resources.get("free_memory_min_percent"),
        "average_total_power_w": power.get("average_total_power_w"),
        "peak_total_power_w": power.get("peak_total_power_w"),
        "average_gpu_active_percent": power.get("average_gpu_active_percent"),
        "peak_gpu_temperature_c": power.get("peak_gpu_temperature_c"),
        "system_energy_estimate_j": power.get("system_energy_estimate_j"),
        "joules_per_input_token": power.get("joules_per_input_token"),
        "joules_per_output_token": power.get("joules_per_output_token"),
    }


def write_report(run_dir: Path, config: dict[str, Any]) -> None:
    rows = case_rows(run_dir / "results.jsonl")
    samples = read_mactop_samples(run_dir / "raw" / "mactop.json")
    enrich_power(rows, samples)
    summaries = sorted(
        (flatten_summary(row) for row in rows),
        key=lambda row: (PROFILE_ORDER.index(row["profile"]) if row["profile"] in PROFILE_ORDER else 99,
                         _token_count(row, "target_prompt_tokens") or 0),
    )
    comparisons = paired_comparisons(rows)
    summary_fields = list(flatten_summary({}).keys())
    comparison_fields = [
        "baseline",
        "candidate",
        "target_prompt_tokens",
        "attention_loss_points",
        "overall_quality_loss_points",
        "prefill_speed_ratio",
        "ttft_multiplier",
        "decode_speed_ratio",
        "peak_rss_delta_gib",
        "average_power_delta_w",
        "energy_ratio",
        "actual_prompt_tokens",
    ]
    write_csv(run_dir / "summary.csv", summaries, summary_fields)
    write_csv(run_dir / "comparisons.csv", comparisons, comparison_fields)
    atomic_json(run_dir / "scorecard.json", {"cases": summaries, "comparisons": comparisons})

    lines = [
        "# Qwen3.8-27B Q8 MTP YaRN 综合评测",
        "",
        ("同一条请求同时测 15 个头/中/尾锚点、四跳关联、聚合、时间排序、缺失项、"
         "提示注入抵抗、证据和 128 行持续输出，并记录 Prefill、TTFT、Decode、内存、Swap 与功耗。"),
        "",
        "## 各档结果",
        "",
        "实测输入来自终态统计；缺失或无效的计数显示 —，实测为零显示 0，不以目标值代替。",
        "",
        "| 模式 | 状态 | 目标输入 token | 实测输入 token | 总分 | 头/中/尾 | Prefill tok/s | TTFT s | Decode tok/s | 峰值 RSS GiB | Swap GiB | 平均功耗 W |",
        "|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summaries:
        def fmt(value: Any, digits: int = 2) -> str:
            return f"{value:.{digits}f}" if isinstance(value, (int, float)) else "—"
        positions = "/".join(
            fmt(row.get(key), 2)
            for key in ("beginning_accuracy", "middle_accuracy", "end_accuracy")
        )
        lines.append(
            f"| {row.get('profile_label') or row.get('profile')} | {row.get('status') or '—'} "
            f"| {_token_label(row, 'target_prompt_tokens')} | {_token_label(row, 'actual_prompt_tokens')} "
            f"| {fmt(row.get('overall_score'))} | {positions} | {fmt(row.get('prefill_tok_s'))} "
            f"| {fmt(row.get('ttft_seconds'))} | {fmt(row.get('decode_tok_s'))} "
            f"| {fmt(row.get('server_rss_peak_gib'))} | {fmt(row.get('swap_peak_gib'))} "
            f"| {fmt(row.get('average_total_power_w'))} |"
        )
    lines.extend(
        [
            "",
            "## 同长度配对损失",
            "",
            "只比较两边都成功、目标输入相同且实测输入相同的用例；两项计数均须为正整数。"
            "正的损失分表示候选模式更差；速度比小于 1 表示候选更慢。",
            "",
            "| 基线 → 候选 | 目标输入 token | 实测输入 token | 注意力损失分 | 总质量损失分 | Prefill 比 | TTFT 倍数 | Decode 比 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in comparisons:
        def fmt2(value: Any) -> str:
            return f"{value:.3f}" if isinstance(value, (int, float)) else "—"
        lines.append(
            f"| {row['baseline']} → {row['candidate']} | {row['target_prompt_tokens']} | {row['actual_prompt_tokens']} "
            f"| {fmt2(row['attention_loss_points'])} | {fmt2(row['overall_quality_loss_points'])} "
            f"| {fmt2(row['prefill_speed_ratio'])} | {fmt2(row['ttft_multiplier'])} "
            f"| {fmt2(row['decode_speed_ratio'])} |"
        )
    revisions = [row for row in iter_jsonl(run_dir / "results.jsonl")
                 if row.get("event") == "score_revision"]
    if revisions:
        lines.extend(["", "## 评分修订", "",
                      "原始终态与初次评分保留在 results.jsonl；报告使用其后追加的评分修订。"])
        for revision in revisions:
            lines.append(f"- {revision['case_id']}：{revision.get('reason', '')}")
    lines.extend(
        [
            "",
            "## 评分组成",
            "",
            "- 15 个位置锚点 40 分；四跳关联 10 分；数值与加权聚合 20 分。",
            "- 时间顺序 10 分；缺失项 5 分；提示注入抵抗 5 分。",
            "- 证据 ID 5 分；128 行输出完整性 5 分。",
            "- 原生与 YaRN 使用相同模型、MTP、提示词、随机种子、输出上限和无缓存请求。",
            "",
            "## 解释边界",
            "",
            ("短上下文配对用于测静态 YaRN 本身是否损伤原生质量；超过 256K 后没有原生基线，"
             "只报告绝对正确率、位置分布和性能曲线。功耗是 mactop 对整机功耗的近似采样。"),
            ("llama.cpp 社区曾报告另一套 CUDA 构建在约 520K Prefill 发生服务退出；本机如果复现，"
             "脚本会记录为 runner_failure 并保留 server 日志，不会伪装成模型答错。"),
            "",
            "## 资料",
            "",
            "",
        ]
    )
    for key, label in (("qwen_model_card", "Qwen 模型卡"), ("yarn_paper", "YaRN 论文"),
                       ("llama_server_docs", "llama.cpp server"),
                       ("known_llamacpp_520k_issue", "已知社区问题")):
        source = config.get("sources", {}).get(key)
        if source:
            lines.append(f"- {label}：{source}")
    atomic_text(run_dir / "REPORT_CN.md", "\n".join(lines) + "\n")
