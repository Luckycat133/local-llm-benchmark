#!/usr/bin/env python3
"""Build a small, evidence-traceable Qwen3.8 MLX comparison chart set."""

from __future__ import annotations

import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "artifacts" / "Qwen3.8-Q8完整评测"
CHARTS = OUT / "图表"
DATA = OUT / "数据与复现" / "数据"
DOCS = OUT / "数据与复现"

CHART_OUTPUT_NAMES = {
    "01-mlx-native-throughput-decay.png": "上下文吞吐.png",
    "02-mlx-native-ttft-growth.png": "首字延迟.png",
    "04-context-capacity-evidence.png": "上下文容量.png",
    "05-mlx-multimodal-compact.png": "多模态测试.png",
    "06-mlx-multimodal-hard4.png": "高难多模态测试.png",
}

RUNS = {
    "native": ROOT / "runs" / "qwen38-mlx-8bit-four-point-20260906",
    "yarn2": ROOT / "runs" / "qwen38-mlx-8bit-yarn2-decay-20260906",
    "yarn4": ROOT / "runs" / "qwen38-mlx-8bit-yarn4-1m-20260906",
    "multimodal": ROOT / "runs" / "qwen38-mlx-8bit-multimodal-20260911",
    "multimodal_hard": ROOT / "runs" / "qwen38-mlx-8bit-multimodal-hard4-20260912",
}

BG = "#09111f"
PANEL = "#101c2e"
GRID = "#31415a"
TEXT = "#edf4ff"
MUTED = "#9fb0c8"
BLUE = "#4da3ff"
CYAN = "#42d6c7"
GREEN = "#4fd18b"
AMBER = "#ffb454"
RED = "#ff6b6b"


def configure_style() -> None:
    candidates = ["PingFang SC", "Hiragino Sans GB", "Arial Unicode MS", "Noto Sans CJK SC"]
    installed = {font.name for font in font_manager.fontManager.ttflist}
    family = next((name for name in candidates if name in installed), "DejaVu Sans")
    plt.rcParams.update({
        "font.family": family,
        "axes.unicode_minus": False,
        "figure.facecolor": BG,
        "axes.facecolor": PANEL,
        "axes.edgecolor": GRID,
        "axes.labelcolor": TEXT,
        "axes.titlecolor": TEXT,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "text.color": TEXT,
        "grid.color": GRID,
        "grid.alpha": 0.45,
        "legend.facecolor": PANEL,
        "legend.edgecolor": GRID,
    })


def load_terminal_rows(profile: str, run_dir: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with (run_dir / "results.jsonl").open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            event = json.loads(line)
            if event.get("event") != "case_end":
                continue
            usage = event.get("usage") or {}
            cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
            resources = event.get("resources") or {}
            rows.append({
                "run_id": run_dir.name,
                "profile": profile,
                "case_id": event["case_id"],
                "point": event["point"],
                "target_prompt_tokens": event["target_prompt_tokens"],
                "status": event["status"],
                "actual_prompt_tokens": event.get("actual_prompt_tokens"),
                "actual_output_tokens": event.get("actual_output_tokens"),
                "ttft_seconds": event.get("ttft_seconds"),
                "prefill_tok_s": event.get("client_prefill_proxy_tok_s"),
                "decode_tok_s": event.get("client_decode_tok_s"),
                "canary_found": event.get("canary_found"),
                "server_rss_peak_gib": resources.get("server_rss_peak_gib"),
                "swap_peak_gib": resources.get("swap_peak_gib"),
                "wall_seconds": event.get("wall_seconds"),
                "cached_prompt_tokens": cached,
                "evidence_class": "local_raw",
                "source_path": str((run_dir / "results.jsonl").relative_to(ROOT)),
                "source_line": line_number,
            })
    return rows


def write_csv(rows: list[dict[str, Any]]) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / "Q8基础跑分数据.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def aggregate(rows: list[dict[str, Any]], profile: str) -> dict[int, dict[str, float]]:
    grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row["profile"] != profile or row["status"] != "success":
            continue
        # The first native 1K request reused 1023 cached prompt tokens. Keep it
        # in normalized evidence but exclude it from uncached performance charts.
        if profile == "native" and row["target_prompt_tokens"] == 1024 and (row["cached_prompt_tokens"] or 0) > 0:
            continue
        grouped[int(row["target_prompt_tokens"])].append(row)

    result: dict[int, dict[str, float]] = {}
    metrics = ["ttft_seconds", "prefill_tok_s", "decode_tok_s", "server_rss_peak_gib", "wall_seconds"]
    for point, items in grouped.items():
        result[point] = {
            metric: statistics.median(float(item[metric]) for item in items if item[metric] is not None)
            for metric in metrics
        }
    return result


def setup_figure(title: str, subtitle: str, cols: int = 1) -> tuple[Any, Any]:
    fig, axes = plt.subplots(1, cols, figsize=(12, 6.75), dpi=160)
    fig.subplots_adjust(left=0.09, right=0.96, top=0.80, bottom=0.15, wspace=0.27)
    fig.suptitle(title, x=0.09, y=0.94, ha="left", fontsize=22, fontweight="bold")
    fig.text(0.09, 0.875, subtitle, color=MUTED, fontsize=10.5, ha="left")
    if cols == 1:
        axes = [axes]
    for ax in axes:
        ax.grid(axis="y")
        ax.spines[["top", "right"]].set_visible(False)
    return fig, axes


def footer(fig: Any, text: str) -> None:
    fig.text(0.09, 0.055, text, color=MUTED, fontsize=8.5, ha="left")


def save(fig: Any, name: str) -> None:
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CHARTS / CHART_OUTPUT_NAMES[name], facecolor=BG)
    plt.close(fig)


def chart_native_decay(native: dict[int, dict[str, float]]) -> None:
    points = sorted(native)
    labels = ["1K", "32K", "128K", "256K"]
    x = list(range(len(points)))
    fig, axes = setup_figure(
        "MLX 原生上下文：吞吐随长度衰减",
        "Qwen3.8-27B 8-bit · M2 Ultra 192GB · 每档输出 2,048 tokens",
        cols=2,
    )
    series = [
        (axes[0], "prefill_tok_s", BLUE, "Prefill tok/s"),
        (axes[1], "decode_tok_s", CYAN, "Decode tok/s"),
    ]
    for ax, metric, color, ylabel in series:
        values = [native[p][metric] for p in points]
        ax.plot(x, values, color=color, marker="o", linewidth=3, markersize=8)
        ax.fill_between(x, values, color=color, alpha=0.12)
        ax.set_xticks(x, labels)
        ax.set_ylabel(ylabel)
        for position, value in zip(x, values):
            ax.annotate(f"{value:.1f}", (position, value), xytext=(0, 9), textcoords="offset points", ha="center", color=TEXT)
    footer(fig, "1K 使用两次无缓存复测的中位数；32K/128K/256K 各一次成功终态。")
    save(fig, "01-mlx-native-throughput-decay.png")


def chart_ttft(native: dict[int, dict[str, float]]) -> None:
    points = sorted(native)
    labels = ["1K", "32K", "128K", "256K"]
    ttft = [native[p]["ttft_seconds"] / 60 for p in points]
    wall = [native[p]["wall_seconds"] / 60 for p in points]
    fig, axes = setup_figure(
        "长上下文的真实等待成本",
        "首 token 等待（TTFT）与整次 2K 输出完成时间；单位：分钟",
    )
    ax = axes[0]
    x = list(range(len(points)))
    width = 0.34
    bars_a = ax.bar([v - width / 2 for v in x], ttft, width, label="首 token", color=BLUE)
    bars_b = ax.bar([v + width / 2 for v in x], wall, width, label="整次完成", color=CYAN)
    ax.set_xticks(x, labels)
    ax.set_ylabel("分钟")
    ax.legend(loc="upper left")
    for bars in (bars_a, bars_b):
        for bar in bars:
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.7, f"{bar.get_height():.1f}", ha="center", fontsize=9)
    footer(fig, "256K：首 token 约 37.6 分钟，完成 2,048-token 输出约 41.4 分钟。")
    save(fig, "02-mlx-native-ttft-growth.png")


def chart_paired(native: dict[int, dict[str, float]], yarn: dict[int, dict[str, float]]) -> None:
    points = [131072, 253952]
    labels = ["128K", "256K"]
    fig, axes = setup_figure(
        "原生 vs YaRN 2x：同长度配对",
        "只比较两边都有成功终态的 128K 与 256K；数值为 YaRN 相对原生",
        cols=3,
    )
    metrics = [
        ("prefill_tok_s", "Prefill", True),
        ("decode_tok_s", "Decode", True),
        ("ttft_seconds", "TTFT", False),
    ]
    for ax, (metric, title, higher_better) in zip(axes, metrics):
        ratios = [yarn[p][metric] / native[p][metric] * 100 for p in points]
        colors = [GREEN if (value >= 100) == higher_better else AMBER for value in ratios]
        bars = ax.bar(labels, ratios, color=colors, width=0.56)
        ax.axhline(100, color=MUTED, linestyle="--", linewidth=1)
        ax.set_title(title, fontsize=14, fontweight="bold")
        ax.set_ylabel("原生 = 100%")
        ax.set_ylim(min(88, min(ratios) - 4), max(108, max(ratios) + 4))
        for bar, value in zip(bars, ratios):
            ax.text(bar.get_x() + bar.get_width() / 2, value + 0.7, f"{value:.1f}%", ha="center", fontsize=10)
    footer(fig, "两组均成功找回 canary；该检查只能证明指定标记可检索，不等于完整长上下文质量评分。")
    save(fig, "03-native-vs-yarn2-paired.png")


def chart_capacity(rows: list[dict[str, Any]]) -> None:
    fig, axes = setup_figure(
        "当前上下文证据边界",
        "成功终态、非终态与尚未测试严格分开",
    )
    ax = axes[0]
    columns = [1, 32, 128, 256, 512, 1024]
    x = list(range(len(columns)))
    ax.set_xlim(-0.5, len(columns) - 0.5)
    ax.set_ylim(-1.6, 1.8)
    ax.set_xticks(x, [f"{v}K" if v < 1024 else "1M" for v in columns])
    ax.set_yticks([1, 0, -1], ["原生 256K", "YaRN 2x", "YaRN 4x"])
    ax.grid(axis="x")

    observed = {
        (row["profile"], int(row["target_prompt_tokens"])): row["status"]
        for row in rows
        if row["case_id"] != "1k-r1" or row["profile"] != "native" or row["status"] == "success"
    }
    target_map = {1: 1024, 32: 32768, 128: 131072, 256: 253952, 512: 507904, 1024: 983040}
    for y, profile in [(1, "native"), (0, "yarn2"), (-1, "yarn4")]:
        for xi, col in enumerate(columns):
            status = observed.get((profile, target_map[col]), "not_tested")
            color = GREEN if status == "success" else RED if status == "failed" else AMBER if status == "interrupted" else GRID
            marker = "o" if status == "success" else "X" if status in {"interrupted", "failed"} else "o"
            alpha = 1.0 if status != "not_tested" else 0.5
            ax.scatter(xi, y, s=240, marker=marker, color=color, alpha=alpha, zorder=3)
    ax.text(3.15, 1.22, "256K 成功", color=GREEN, fontsize=10)
    ax.text(4.05, 0.22, "512K 成功", color=GREEN, fontsize=10)
    ax.text(5.0, -0.78, "1M 两次 Metal 中断", color=RED, fontsize=10, ha="center")
    footer(fig, "512K 已以 507,864 个实际输入 token 完成；1M 两次约在 32% Prefill 被 Metal 交互性保护终止，非 OOM。")
    save(fig, "04-context-capacity-evidence.png")


def load_multimodal_rows() -> list[dict[str, Any]]:
    path = RUNS["multimodal"] / "results.jsonl"
    if not path.exists():
        return []
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            event = json.loads(line)
            if event.get("event") != "case_end" or event.get("status") != "success":
                continue
            score = event.get("score") or {}
            rows.append({
                "case_id": event["case_id"],
                "status": event["status"],
                "score": score.get("score"),
                "passed": score.get("passed"),
                "wall_seconds": event.get("wall_seconds"),
                "prompt_tok_s": event.get("prompt_tok_s"),
                "generation_tok_s": event.get("generation_tok_s"),
                "peak_memory_gb": event.get("peak_memory_gb"),
                "source_path": str(path.relative_to(ROOT)),
                "source_line": line_number,
            })
    return rows


def chart_multimodal(rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    labels = {
        "ocr_receipt": "OCR",
        "spatial_shapes": "空间关系",
        "chart_reading": "图表读取",
        "multi_image_compare": "多图比较",
    }
    ordered_ids = ["ocr_receipt", "spatial_shapes", "chart_reading", "multi_image_compare"]
    indexed = {row["case_id"]: row for row in rows}
    selected = [indexed[case_id] for case_id in ordered_ids if case_id in indexed]
    fig, axes = setup_figure(
        "Qwen3.8 MLX 多模态：四项紧凑测试",
        "OCR、空间关系、图表读取与多图比较；条形为独立规则评分",
    )
    ax = axes[0]
    names = [labels[row["case_id"]] for row in selected]
    scores = [float(row["score"]) * 100 for row in selected]
    colors = [GREEN if row["passed"] else AMBER for row in selected]
    bars = ax.barh(names, scores, color=colors, height=0.58)
    ax.set_xlim(0, 110)
    ax.set_xlabel("规则评分（%）")
    ax.invert_yaxis()
    for bar, row, value in zip(bars, selected, scores):
        timing = float(row["wall_seconds"] or 0)
        ax.text(value + 1.5, bar.get_y() + bar.get_height() / 2, f"{value:.0f}% · {timing:.1f}s", va="center", fontsize=10)
    footer(fig, "只绘制具有 success 终态和独立评分的 case；未完成 case 不补零。")
    save(fig, "05-mlx-multimodal-compact.png")

    path = DATA / "多模态测试数据.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load_hard_multimodal_rows() -> list[dict[str, Any]]:
    run_dir = RUNS["multimodal_hard"]
    result_path = run_dir / "results.jsonl"
    score_path = run_dir / "scorecard.json"
    if not result_path.exists() or not score_path.exists():
        return []
    score_text = score_path.read_text(encoding="utf-8")
    scores = json.loads(score_text)["cases"]
    score_lines = {
        case_id: next(
            index for index, line in enumerate(score_text.splitlines(), 1)
            if f'"{case_id}"' in line
        )
        for case_id in scores
    }
    rows = []
    with result_path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            event = json.loads(line)
            if event.get("event") != "case_end" or event.get("status") != "success":
                continue
            usage = event.get("usage") or {}
            assessment = scores[event["case_id"]]
            rows.append({
                "run_id": run_dir.name,
                "case_id": event["case_id"],
                "modality": event.get("modality"),
                "transport": "+".join(event.get("transport") or []),
                "status": event["status"],
                "prompt_tokens": usage.get("prompt_tokens"),
                "completion_tokens": usage.get("completion_tokens"),
                "wall_seconds": event.get("wall_seconds"),
                "score": assessment.get("score"),
                "passed": assessment.get("passed"),
                "server_rss_peak_gib": event.get("server_rss_peak_gib"),
                "scoring_revision": 2,
                "evidence_class": "independent_score",
                "source_path": str(result_path.relative_to(ROOT)),
                "source_line": line_number,
                "score_source_path": str(score_path.relative_to(ROOT)),
                "score_source_line": score_lines[event["case_id"]],
            })
    return rows


def chart_hard_multimodal(rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    labels = {
        "hard_image_invoice_reasoning": "服务单 OCR + 计算",
        "hard_multi_image_inventory_changes": "双图库存变化",
        "hard_video_crossing_occlusion": "视频遮挡追踪",
        "hard_video_alert_code_binding": "告警代码时序",
    }
    fig, axes = setup_figure(
        "Qwen3.8 MLX：高难多模态四点实测",
        "2/4 整题通过 · 13/16 分项检查通过 · 视频为原生 video_url",
    )
    fig.subplots_adjust(left=0.17, right=0.96, top=0.80, bottom=0.15, wspace=0.27)
    ax = axes[0]
    names = [labels[row["case_id"]] for row in rows]
    values = [float(row["score"]) * 100 for row in rows]
    bars = ax.barh(names, values, color=[GREEN if row["passed"] else AMBER for row in rows], height=0.58)
    ax.set_xlim(0, 112)
    ax.set_xlabel("独立规则评分（%）")
    ax.invert_yaxis()
    for bar, row, value in zip(bars, rows, values):
        ax.text(value + 1.5, bar.get_y() + bar.get_height() / 2, f"{value:.0f}% · {float(row['wall_seconds']):.1f}s", va="center", fontsize=10)
    footer(fig, "真实失分：服务单单号误读；告警代码正确但时间范围过宽。评分器等价表达修订保留在追加式事件中。")
    save(fig, "06-mlx-multimodal-hard4.png")

    path = DATA / "高难多模态测试数据.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_notes(multimodal_rows: list[dict[str, Any]], hard_rows: list[dict[str, Any]]) -> None:
    multimodal_chart = (
        "- `图表/多模态测试.png`：多模态 run 中具有成功终态的 OCR、空间关系、图表读取和多图比较规则评分。\n"
        if multimodal_rows else ""
    )
    multimodal_sources = (
        "- `runs/qwen38-mlx-8bit-multimodal-20260911/results.jsonl`\n"
        "- `runs/qwen38-mlx-8bit-multimodal-20260911/scorecard.json`\n"
        if multimodal_rows else ""
    )
    DOCS.mkdir(parents=True, exist_ok=True)
    (DOCS / "Q8基础跑分来源.md").write_text(
        "# Qwen3.8 MLX 对比图表来源\n\n"
        "- `图表/上下文吞吐.png`：原生 MLX run 的成功 `case_end`；1K 排除缓存命中的 r1，取 r2/r3 中位数。\n"
        "- `图表/首字延迟.png`：同一批原生成功终态的 `ttft_seconds` 与 `wall_seconds`。\n"
        "- `图表/上下文容量.png`：三份 `state.json` 与 `results.jsonl` 的终态分类。YaRN 512K 成功；1M 两次为 Metal 运行时失败，非 OOM，现已停测。\n"
        f"{multimodal_chart}\n"
        "- `图表/高难多模态测试.png`：高难四点正式终态及评分修订；整题 2/4，分项 13/16。\n\n"
        "## 原始来源\n\n"
        "- `runs/qwen38-mlx-8bit-four-point-20260906/results.jsonl`\n"
        "- `runs/qwen38-mlx-8bit-four-point-20260906/state.json`\n"
        "- `runs/qwen38-mlx-8bit-yarn2-decay-20260906/results.jsonl`\n"
        "- `runs/qwen38-mlx-8bit-yarn2-decay-20260906/state.json`\n"
        f"{multimodal_sources}\n"
        "- `runs/qwen38-mlx-8bit-multimodal-hard4-20260912/results.jsonl`\n"
        "- `runs/qwen38-mlx-8bit-multimodal-hard4-20260912/scorecard.json`\n"
        "- `runs/qwen38-mlx-8bit-yarn4-1m-20260906/results.jsonl`\n\n"
        "生成脚本：`scripts/report/qwen38_mlx_comparison_charts.py`。\n",
        encoding="utf-8",
    )


def main() -> None:
    configure_style()
    rows = load_terminal_rows("native", RUNS["native"]) + load_terminal_rows("yarn2", RUNS["yarn2"]) + load_terminal_rows("yarn4", RUNS["yarn4"])
    write_csv(rows)
    native = aggregate(rows, "native")
    yarn = aggregate(rows, "yarn2")
    chart_native_decay(native)
    chart_ttft(native)
    chart_capacity(rows)
    multimodal_rows = load_multimodal_rows()
    chart_multimodal(multimodal_rows)
    hard_rows = load_hard_multimodal_rows()
    chart_hard_multimodal(hard_rows)
    write_notes(multimodal_rows, hard_rows)
    print(OUT)


if __name__ == "__main__":
    main()
