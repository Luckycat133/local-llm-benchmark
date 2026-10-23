#!/usr/bin/env python3
"""Build the compact, video-ready Qwen3.8-27B Q8 chart set from reviewed CSV data."""

from __future__ import annotations

import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, Rectangle


ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "artifacts" / "Qwen3.8-Q8完整评测"
DATA = PACKAGE / "数据与复现" / "数据"
CHARTS = PACKAGE / "图表"

PURPLE = "#7043C6"
PURPLE_DARK = "#432477"
PURPLE_LIGHT = "#A98ADA"
LAVENDER = "#EEE8F8"
LAVENDER_2 = "#F7F3FB"
TEXT = "#282138"
MUTED = "#756983"
GRID = "#DED6E8"
GREEN = "#2D9A6D"
GREEN_LIGHT = "#DDF3E9"
AMBER = "#D98638"
AMBER_LIGHT = "#FAE9D7"
RED = "#C95555"
GRAY = "#B8B0C2"


def configure_style() -> None:
    candidates = ["PingFang SC", "Hiragino Sans GB", "Arial Unicode MS", "Noto Sans CJK SC"]
    installed = {font.name for font in font_manager.fontManager.ttflist}
    family = next((name for name in candidates if name in installed), "DejaVu Sans")
    plt.rcParams.update({
        "font.family": family,
        "axes.unicode_minus": False,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.labelcolor": MUTED,
        "axes.titlecolor": TEXT,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "text.color": TEXT,
    })


def read_csv(name: str) -> list[dict[str, str]]:
    path = DATA / name
    assert path.exists(), path
    with path.open(encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def frame(title: str, subtitle: str) -> plt.Figure:
    fig = plt.figure(figsize=(16, 9), dpi=120)
    fig.text(0.065, 0.94, title, fontsize=31, fontweight="bold")
    fig.text(0.065, 0.887, subtitle, fontsize=16, color=MUTED)
    fig.text(0.935, 0.94, "Qwen3.8 · 27B Q8", ha="right", fontsize=17, color=PURPLE)
    return fig


def footer(fig: plt.Figure, text: str) -> None:
    fig.text(0.065, 0.043, text, fontsize=11.5, color=MUTED)


def save(fig: plt.Figure, name: str) -> None:
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CHARTS / name, dpi=180, facecolor="white")
    plt.close(fig)


def clean_axis(ax: plt.Axes, grid_axis: str = "y") -> None:
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GRID)


def pill(fig: plt.Figure, x: float, y: float, width: float, title: str, value: str,
         note: str = "", color: str = PURPLE_DARK, fill: str = LAVENDER_2) -> None:
    box = FancyBboxPatch(
        (x, y), width, 0.105,
        boxstyle="round,pad=0.012,rounding_size=0.012",
        transform=fig.transFigure, facecolor=fill, edgecolor="#D8CBEA", linewidth=1.2,
    )
    fig.add_artist(box)
    fig.text(x + 0.018, y + 0.073, title, fontsize=11.5, color=MUTED)
    fig.text(x + 0.018, y + 0.029, value, fontsize=22, fontweight="bold", color=color)
    if note:
        fig.text(x + width - 0.018, y + 0.033, note, fontsize=10.5, color=MUTED, ha="right")


def native_context_points() -> list[dict[str, float]]:
    rows = read_csv("Q8基础跑分数据.csv")
    grouped: dict[int, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        if row["profile"] != "native" or row["status"] != "success":
            continue
        target = int(row["target_prompt_tokens"])
        if target == 1024 and int(row["cached_prompt_tokens"] or 0) > 0:
            continue
        grouped[target].append(row)
    expected = [1024, 32768, 131072, 253952]
    assert sorted(grouped) == expected
    points = []
    for target in expected:
        items = grouped[target]
        points.append({
            "target": target,
            "prefill": statistics.median(float(item["prefill_tok_s"]) for item in items),
            "decode": statistics.median(float(item["decode_tok_s"]) for item in items),
            "ttft": statistics.median(float(item["ttft_seconds"]) for item in items),
            "wall": statistics.median(float(item["wall_seconds"]) for item in items),
        })
    return points


def chart_context_throughput() -> None:
    points = native_context_points()
    labels = ["1K", "32K", "128K", "256K"]
    x = list(range(4))
    fig = frame("原生 MLX 长上下文基线：输入越长，生成速度越慢", "2026-09-06 · 原生 MLX 8-bit · 每档输出 2,048 tokens · 单并发")
    for position, key, title, color in [
        ([0.07, 0.22, 0.40, 0.55], "prefill", "输入处理（Prefill）", PURPLE),
        ([0.54, 0.22, 0.40, 0.55], "decode", "生成速度（Decode）", "#3B8FD8"),
    ]:
        ax = fig.add_axes(position)
        values = [point[key] for point in points]
        ax.plot(x, values, color=color, marker="o", linewidth=3.3, markersize=9)
        ax.fill_between(x, values, color=color, alpha=0.10)
        ax.set_xticks(x, labels)
        ax.set_ylabel("token/s")
        ax.set_title(f"{title}（局部轴）", loc="left", fontsize=19, fontweight="bold", pad=16)
        clean_axis(ax)
        ax.tick_params(labelsize=13)
        span = max(values) - min(values)
        ax.set_ylim(max(0, min(values) - span * 0.25), max(values) + span * 0.20)
        for xi, value in zip(x, values):
            ax.text(xi, value + span * 0.055, f"{value:.1f}", ha="center", fontsize=14, fontweight="bold", color=color)
    prefill_drop = (1 - points[-1]["prefill"] / points[1]["prefill"]) * 100
    decode_drop = (1 - points[-1]["decode"] / points[1]["decode"]) * 100
    fig.text(0.07, 0.13, f"32K → 256K：Prefill 下降 {prefill_drop:.0f}%", fontsize=15, color=PURPLE_DARK, fontweight="bold")
    fig.text(0.54, 0.13, f"32K → 256K：Decode 下降 {decode_drop:.0f}%", fontsize=15, color="#2B6EA9", fontweight="bold")
    footer(fig, "1K 使用两次无缓存复测的中位数；32K、128K、256K 各一次成功终态。")
    save(fig, "上下文吞吐.png")


def chart_common_context_speed() -> None:
    rows = read_csv("Q8速度数据.csv")
    assert len(rows) == 4 and all(row["finish_reason"] == "stop" and row["independently_valid_output"] == "True" for row in rows)
    rows = sorted(rows, key=lambda row: int(row["actual_prompt_tokens"]))
    labels = [f"{int(row['actual_prompt_tokens']) // 1024}K" for row in rows]
    x = list(range(4))
    series = [
        ("prefill_tok_s", "Prefill", "token/s", PURPLE),
        ("decode_tok_s", "Decode", "token/s", "#3B8FD8"),
        ("ttft_seconds", "首 token 等待", "秒", AMBER),
        ("mlx_peak_memory_gb", "峰值 MLX 内存", "GiB", GREEN),
    ]
    fig = frame("常用上下文速度：8K–64K", "2026-10-02 · Q8 MLX / OptiQ 引擎 · MTP OFF · 冷KV · 官方采样")
    positions = [[0.075, 0.52, 0.38, 0.25], [0.555, 0.52, 0.38, 0.25],
                 [0.075, 0.17, 0.38, 0.25], [0.555, 0.17, 0.38, 0.25]]
    for position, (key, title, unit, color) in zip(positions, series):
        ax = fig.add_axes(position)
        values = [float(row[key]) for row in rows]
        ax.plot(x, values, color=color, marker="o", linewidth=3, markersize=8)
        ax.set_xticks(x, labels)
        ax.set_ylabel(unit)
        ax.set_title(title, loc="left", fontsize=17, fontweight="bold", pad=12)
        clean_axis(ax)
        ax.tick_params(labelsize=11.5)
        span = max(values) - min(values)
        lower = max(0, min(values) - span * 0.28)
        upper = max(values) + max(span * 0.28, max(values) * 0.08)
        ax.set_ylim(lower, upper)
        for xi, value in zip(x, values):
            ax.text(xi, value + (upper - lower) * 0.065, f"{value:.1f}", ha="center", fontsize=11.5, fontweight="bold", color=color)
    prefill_drop = (1 - float(rows[-1]["prefill_tok_s"]) / float(rows[0]["prefill_tok_s"])) * 100
    decode_drop = (1 - float(rows[-1]["decode_tok_s"]) / float(rows[0]["decode_tok_s"])) * 100
    footer(fig, f"8K→64K：Prefill下降{prefill_drop:.1f}%，Decode下降{decode_drop:.1f}%；四档均自然结束并通过128行完整性校验。")
    save(fig, "常用上下文速度.png")


def chart_context_wait() -> None:
    points = native_context_points()
    labels = ["1K", "32K", "128K", "256K"]
    ttft = [point["ttft"] / 60 for point in points]
    wall = [point["wall"] / 60 for point in points]
    fig = frame("长上下文的真实等待成本", "首 token 等待与完成 2,048-token 输出的总墙钟时间")
    ax = fig.add_axes([0.09, 0.22, 0.84, 0.56])
    x = list(range(4))
    width = 0.34
    bars_a = ax.bar([value - width / 2 for value in x], ttft, width, color=PURPLE_LIGHT, label="首 token")
    bars_b = ax.bar([value + width / 2 for value in x], wall, width, color=PURPLE, label="整次完成")
    ax.set_xticks(x, labels)
    ax.set_ylabel("分钟")
    ax.legend(frameon=False, fontsize=13, ncol=2, loc="upper left")
    clean_axis(ax)
    ax.tick_params(labelsize=13)
    for series, raw in [(bars_a, [point["ttft"] for point in points]), (bars_b, [point["wall"] for point in points])]:
        for index, (bar, seconds) in enumerate(zip(series, raw)):
            label = f"{seconds:.1f}秒" if seconds < 60 else f"{seconds / 60:.1f}分"
            y = bar.get_height() + max(wall) * 0.015 + (0.55 if index == 0 and series is bars_a else 0)
            ax.text(bar.get_x() + bar.get_width() / 2, y, label, ha="center", fontsize=12.5, color=TEXT)
    growth = points[-1]["ttft"] / points[1]["ttft"]
    fig.text(0.09, 0.13, f"32K → 256K：首 token 等待扩大 {growth:.1f}×；256K 首 token 约 {ttft[-1]:.1f} 分钟。",
             fontsize=15, color=PURPLE_DARK, fontweight="bold")
    footer(fig, "墙钟包含 Prefill 与全部输出；TTFT 与 Decode 吞吐回答不同问题，不能互相替代。")
    save(fig, "首字延迟.png")


def chart_context_yarn() -> None:
    base = read_csv("Q8基础跑分数据.csv")
    quality = read_csv("YaRN上下文质量数据.csv")
    assert len(quality) == 4 and all(float(row["overall_score"]) == 100 for row in quality)
    assert any(row["profile"] == "yarn2" and row["status"] == "success" and row["point"] == "512k" for row in base)
    assert sum(row["profile"] == "yarn4" and row["point"] == "1m" and row["status"] == "failed" for row in base) == 2

    fig = frame("上下文边界与 YaRN：容量扩大，质量样本未见损失", "容量终态与质量评分分开；质量每个长度只有一组配对")
    ax = fig.add_axes([0.07, 0.23, 0.53, 0.55])
    ax.set_xlim(-0.5, 5.5)
    ax.set_ylim(-0.6, 2.6)
    labels = ["1K", "32K", "128K", "256K", "512K", "1M"]
    ax.set_xticks(range(6), labels)
    ax.set_yticks([2, 1, 0], ["原生 256K", "YaRN 2x", "YaRN 4x"])
    ax.tick_params(labelsize=13, length=0)
    clean_axis(ax, "x")

    statuses = {
        2: {0: "success", 1: "success", 2: "success", 3: "success"},
        1: {0: "success", 2: "success", 3: "success", 4: "success"},
        0: {5: "failed"},
    }
    for y, row in statuses.items():
        for x, status in row.items():
            color = GREEN if status == "success" else RED
            marker = "o" if status == "success" else "X"
            ax.scatter(x, y, s=310, marker=marker, color=color, zorder=3)
    ax.text(3.05, 2.23, "256K 成功", color=GREEN, fontsize=13, fontweight="bold")
    ax.text(4.05, 1.23, "512K 成功", color=GREEN, fontsize=13, fontweight="bold")
    ax.text(5.0, 0.25, "两次 Metal 中断", color=RED, fontsize=13, fontweight="bold", ha="center")
    ax.set_title("实测容量", loc="left", fontsize=19, fontweight="bold", pad=16)

    fig.text(0.66, 0.73, "同题质量评分", fontsize=19, fontweight="bold")
    cards = [
        (0.65, 0.53, "8K 原生", "100"),
        (0.80, 0.53, "8K YaRN 2x", "100"),
        (0.65, 0.34, "约245K 原生", "100"),
        (0.80, 0.34, "约245K YaRN 2x", "100"),
    ]
    for x, y, title, value in cards:
        pill(fig, x, y, 0.12, title, value, "/ 100", GREEN, GREEN_LIGHT)
    fig.text(0.65, 0.245, "本次配对未观察到质量损失", fontsize=16, color=GREEN, fontweight="bold")
    fig.text(0.65, 0.205, "n = 1 / 长度；8K 与约245K运行时版本不同", fontsize=12.5, color=MUTED)
    footer(fig, "512K 实际输入507,864 tokens成功；1M约在32% Prefill被Metal交互性保护终止，非OOM。")
    save(fig, "上下文与YaRN.png")


def chart_multimodal() -> None:
    basic = read_csv("多模态测试数据.csv")
    hard = read_csv("高难多模态测试数据.csv")
    assert len(basic) == len(hard) == 4
    assert sum(row["passed"] == "True" for row in basic) == 4
    assert sum(row["passed"] == "True" for row in hard) == 2

    fig = frame("多模态总览：基础全过，高难题暴露边界", "图片、双图与原生 video_url · 独立规则评分")
    pill(fig, 0.065, 0.72, 0.18, "基础测试", "4 / 4", "通过", GREEN, GREEN_LIGHT)
    pill(fig, 0.267, 0.72, 0.18, "高难整题", "2 / 4", "通过", AMBER, AMBER_LIGHT)
    pill(fig, 0.469, 0.72, 0.18, "高难分项", "13 / 16", "通过", PURPLE_DARK, LAVENDER_2)
    pill(fig, 0.671, 0.72, 0.18, "高难集视频", "2", "原生video_url", PURPLE_DARK, LAVENDER_2)

    basic_labels = ["OCR", "空间关系", "图表读取", "双图比较"]
    basic_times = [float(row["wall_seconds"]) for row in basic]
    fig.text(0.075, 0.65, "基础四题", fontsize=19, fontweight="bold")
    for idx, (label, seconds) in enumerate(zip(basic_labels, basic_times)):
        y = 0.59 - idx * 0.095
        fig.add_artist(FancyBboxPatch((0.075, y), 0.38, 0.065, boxstyle="round,pad=.006,rounding_size=.007",
                                      transform=fig.transFigure, facecolor=GREEN_LIGHT, edgecolor="none"))
        fig.text(0.095, y + 0.021, label, fontsize=14)
        fig.text(0.355, y + 0.021, "通过", fontsize=14, color=GREEN, fontweight="bold")
        fig.text(0.435, y + 0.021, f"{seconds:.1f}s", fontsize=12.5, color=MUTED, ha="right")

    hard_labels = ["发票推理", "库存变化", "遮挡追踪", "告警绑定"]
    hard_scores = [float(row["score"]) * 100 for row in hard]
    hard_pass = [row["passed"] == "True" for row in hard]
    ax = fig.add_axes([0.56, 0.28, 0.37, 0.37])
    y = list(range(3, -1, -1))
    colors = [GREEN if passed else AMBER for passed in hard_pass]
    bars = ax.barh(y, hard_scores, color=colors, height=0.55)
    ax.set_yticks(y, hard_labels)
    ax.set_xlim(0, 110)
    ax.set_xlabel("独立规则评分（%）")
    ax.set_title("高难四题", loc="left", fontsize=19, fontweight="bold", pad=16)
    clean_axis(ax, "x")
    ax.tick_params(labelsize=13)
    for bar, score, passed in zip(bars, hard_scores, hard_pass):
        ax.text(score + 2, bar.get_y() + bar.get_height() / 2,
                f"{score:.0f}%  {'通过' if passed else '未通过'}", va="center", fontsize=13,
                color=GREEN if passed else AMBER, fontweight="bold")
    fig.text(0.56, 0.195, "失分：发票单号误读；告警代码正确，但时间范围过宽。", fontsize=13, color=AMBER)
    footer(fig, "基础测试4/4；高难测试整题2/4、分项13/16。视频两题使用原生video_url，不是抽帧替代。")
    save(fig, "多模态总览.png")


def chart_native_video() -> None:
    rows = read_csv("原生视频测试数据.csv")
    assert len(rows) == 3
    assert all(row["transport"] == "video_url" and row["status"] == "success" for row in rows)
    assert sum(row["passed"] == "True" for row in rows) == 2

    labels = ["遮挡追踪", "告警绑定", "事件排序"]
    scores = [float(row["score"]) * 100 for row in rows]
    wall = [float(row["wall_seconds"]) for row in rows]
    tokens = [int(row["prompt_tokens"]) for row in rows]
    passed = [row["passed"] == "True" for row in rows]

    fig = frame("原生视频：直接提交 MP4，2 / 3 整题通过", "3 / 3 均有正常终态 · video_url → MLX-VLM服务端解码 → 默认2fps均匀采样")
    pill(fig, 0.065, 0.72, 0.18, "原生MP4请求", "3 / 3", "正常终态", GREEN, GREEN_LIGHT)
    pill(fig, 0.267, 0.72, 0.18, "整题通过", "2 / 3", "独立评分", PURPLE_DARK, LAVENDER_2)
    pill(fig, 0.469, 0.72, 0.18, "正式输入", f"{sum(tokens):,}", "tokens", PURPLE_DARK, LAVENDER_2)
    pill(fig, 0.671, 0.72, 0.18, "单题耗时", f"{min(wall):.1f}–{max(wall):.1f}", "秒", PURPLE_DARK, LAVENDER_2)

    ax = fig.add_axes([0.10, 0.27, 0.50, 0.37])
    y = list(range(2, -1, -1))
    colors = [GREEN if ok else AMBER for ok in passed]
    bars = ax.barh(y, scores, color=colors, height=0.55)
    ax.set_yticks(y, labels)
    ax.set_xlim(0, 115)
    ax.set_xlabel("独立规则评分（%）")
    ax.set_title("三道原生视频题", loc="left", fontsize=19, fontweight="bold", pad=16)
    clean_axis(ax, "x")
    ax.tick_params(labelsize=13)
    for bar, score, ok in zip(bars, scores, passed):
        ax.text(score + 2, bar.get_y() + bar.get_height() / 2,
                f"{score:.0f}%  {'通过' if ok else '未通过'}", va="center", fontsize=13,
                color=GREEN if ok else AMBER, fontweight="bold")

    fig.text(0.67, 0.60, "模型看到了什么", fontsize=19, fontweight="bold")
    fig.text(0.67, 0.535, "• 交叉遮挡后继续追踪两个目标", fontsize=14, color=TEXT)
    fig.text(0.67, 0.475, "• 告警代码识别正确，时间窗估计过宽", fontsize=14, color=TEXT)
    fig.text(0.67, 0.415, "• 六个事件顺序与最短事件全部正确", fontsize=14, color=TEXT)
    fig.text(0.67, 0.325, "协议证据", fontsize=19, fontweight="bold")
    fig.text(0.67, 0.265, "请求直接引用 .mp4；服务日志为 videos=1", fontsize=13.5, color=PURPLE_DARK)
    fig.text(0.67, 0.215, "评测器没有预先导出图片帧", fontsize=13.5, color=PURPLE_DARK)
    footer(fig, "口径：这是原生video_url文件输入；runtime内部按默认2fps采样，不代表逐原始帧无采样观看。")
    save(fig, "原生视频理解.png")


def chart_dflash() -> None:
    rows = read_csv("Q8-DFlash长上下文数据.csv")
    assert len(rows) == 4
    labels = ["8K", "16K", "32K", "64K"]
    x = list(range(4))
    ar = [float(row["ar_decode_tok_s"]) for row in rows]
    dflash = [float(row["dflash_decode_tok_s"]) for row in rows]
    decode_speedup = [float(row["decode_speedup"]) for row in rows]
    e2e_speedup = [float(row["end_to_end_speedup"]) for row in rows]
    memory_delta = [float(row["dflash_peak_memory_gb"]) - float(row["ar_peak_memory_gb"]) for row in rows]
    acceptance = [float(row["acceptance_rate"]) * 100 for row in rows]

    fig = frame("DFlash2：长上下文仍能加速 Decode", "8K–64K 冷输入 · 独立KV · 输出完整 · AR与DFlash逐token一致")
    ax = fig.add_axes([0.08, 0.24, 0.55, 0.53])
    ax.plot(x, ar, color=PURPLE_LIGHT, marker="o", linewidth=3, markersize=9, label="原生 AR")
    ax.plot(x, dflash, color=PURPLE, marker="o", linewidth=3, markersize=9, label="DFlash2")
    ax.set_xticks(x, labels)
    ax.set_ylabel("Decode token/s")
    ax.legend(frameon=False, fontsize=13, loc="upper right")
    clean_axis(ax)
    ax.tick_params(labelsize=13)
    ax.set_ylim(10, 45)
    for values, color, offset in [(ar, PURPLE_DARK, -2.4), (dflash, PURPLE_DARK, 1.2)]:
        for xi, value in zip(x, values):
            ax.text(xi, value + offset, f"{value:.1f}", ha="center", fontsize=13, color=color)

    fig.text(0.69, 0.73, "上下文", fontsize=12.5, color=MUTED)
    fig.text(0.77, 0.73, "Decode加速", fontsize=12.5, color=MUTED)
    fig.text(0.89, 0.73, "端到端", fontsize=12.5, color=MUTED)
    fig.add_artist(Rectangle((0.675, 0.705), 0.26, 0.002, transform=fig.transFigure,
                             facecolor=GRID, edgecolor="none"))
    for idx, label in enumerate(labels):
        y = 0.64 - idx * 0.11
        fig.text(0.69, y, label, fontsize=14, color=MUTED)
        fig.text(0.77, y, f"{decode_speedup[idx]:.2f}×", fontsize=21, color=PURPLE, fontweight="bold")
        fig.text(0.89, y + 0.005, f"{e2e_speedup[idx]:.2f}×", fontsize=13, color=MUTED)
    fig.text(0.69, 0.185, f"接受率 {min(acceptance):.1f}%–{max(acceptance):.1f}%", fontsize=14, color=GREEN, fontweight="bold")
    fig.text(0.69, 0.145, "额外峰值内存 +" + " / +".join(f"{value:.2f}" for value in memory_delta) + " GB", fontsize=12, color=MUTED)
    footer(fig, "DFlash不加速Prefill；上下文越长，Prefill占比越高，端到端收益从1.60×降至1.11×。验证到64K，不外推128K。")
    save(fig, "Q8-DFlash长上下文.png")


def chart_mtp() -> None:
    rows = read_csv("Q8-MTP开关数据.csv")
    assert len(rows) == 2
    off = next(row for row in rows if row["mtp_depth"] == "0")
    on = next(row for row in rows if row["mtp_depth"] == "1")
    off_decode, on_decode = float(off["decode_tok_s"]), float(on["decode_tok_s"])
    off_wall, on_wall = float(off["wall_seconds"]), float(on["wall_seconds"])
    decode_change = (on_decode / off_decode - 1) * 100
    wall_change = (on_wall / off_wall - 1) * 100
    acceptance = int(on["accepted_emitted"]) / int(on["drafts_attempted"]) * 100
    memory_delta = float(on["mlx_peak_memory_gb"]) - float(off["mlx_peak_memory_gb"])

    fig = frame("MTP 开关：这组 Q8 实测开启后更慢", "8K 冷输入 · 同提示词、同官方采样 · 两边输出完整")
    pill(fig, 0.065, 0.72, 0.22, "Decode变化", f"{decode_change:+.1f}%", "越低", AMBER, AMBER_LIGHT)
    pill(fig, 0.309, 0.72, 0.22, "墙钟变化", f"{wall_change:+.1f}%", "越久", AMBER, AMBER_LIGHT)
    pill(fig, 0.553, 0.72, 0.18, "草稿接受率", f"{acceptance:.1f}%", "467 / 938", PURPLE_DARK, LAVENDER_2)
    pill(fig, 0.755, 0.72, 0.18, "峰值内存", f"+{memory_delta:.2f}", "GiB", PURPLE_DARK, LAVENDER_2)

    ax1 = fig.add_axes([0.12, 0.24, 0.31, 0.38])
    ax2 = fig.add_axes([0.57, 0.24, 0.31, 0.38])
    for ax, values, title, unit in [
        (ax1, [off_decode, on_decode], "Decode速度", "token/s"),
        (ax2, [off_wall, on_wall], "整次墙钟", "秒"),
    ]:
        bars = ax.bar([0, 1], values, color=[PURPLE_LIGHT, PURPLE], width=0.55)
        ax.set_xticks([0, 1], ["MTP OFF", "MTP ON"])
        ax.set_ylabel(unit)
        ax.set_title(title, fontsize=19, fontweight="bold", pad=14)
        clean_axis(ax)
        ax.tick_params(labelsize=13)
        ax.set_ylim(0, max(values) * 1.25)
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, value + max(values) * 0.04,
                    f"{value:.2f}", ha="center", fontsize=16, fontweight="bold", color=PURPLE_DARK)
    footer(fig, "结论只适用于这次Q8单次8K正式配对；MTP确实产生并接受草稿，但不足以抵消验证开销。")
    save(fig, "MTP开关对比.png")


def chart_frontend() -> None:
    rows = read_csv("前端测试成绩.csv")
    assert len(rows) == 7 and all(float(row["功能分"]) == 100 for row in rows)
    rows = sorted(rows, key=lambda row: float(row["视觉分"]))
    names = [row["项目"] for row in rows]
    visual = [float(row["视觉分"]) for row in rows]
    minutes = [float(row["墙钟秒"]) / 60 for row in rows]
    total_output = sum(int(row["输出tokens"]) for row in rows)
    total_hours = sum(float(row["墙钟秒"]) for row in rows) / 3600
    average_visual = statistics.mean(visual)

    fig = frame("前端 Agent：7个项目全部功能通过", "真实网页生成任务 · 独立功能评分 + 视觉评分 · 可直接打开成品")
    pill(fig, 0.065, 0.72, 0.18, "功能通过", "7 / 7", "100%", GREEN, GREEN_LIGHT)
    pill(fig, 0.267, 0.72, 0.18, "平均视觉分", f"{average_visual:.2f}", "/ 10", PURPLE_DARK, LAVENDER_2)
    pill(fig, 0.469, 0.72, 0.18, "累计输出", f"{total_output / 1000:.0f}K", "tokens", PURPLE_DARK, LAVENDER_2)
    pill(fig, 0.671, 0.72, 0.18, "累计墙钟", f"{total_hours:.1f}", "小时", PURPLE_DARK, LAVENDER_2)

    ax_score = fig.add_axes([0.12, 0.21, 0.37, 0.42])
    y = list(range(len(names)))
    colors = [PURPLE if score >= 8.5 else PURPLE_LIGHT for score in visual]
    bars = ax_score.barh(y, visual, left=0, color=colors, height=0.55)
    ax_score.set_yticks(y, names)
    ax_score.set_xlim(7.0, 9.4)
    ax_score.set_xlabel("视觉评分 / 10（局部轴）")
    ax_score.set_title("视觉质量", fontsize=19, fontweight="bold", pad=14)
    clean_axis(ax_score, "x")
    ax_score.tick_params(labelsize=12.5)
    for bar, score in zip(bars, visual):
        ax_score.text(score + 0.04, bar.get_y() + bar.get_height() / 2, f"{score:.1f}", va="center", fontsize=13, fontweight="bold")

    ax_time = fig.add_axes([0.59, 0.21, 0.34, 0.42])
    bars_time = ax_time.barh(y, minutes, color=LAVENDER, edgecolor=PURPLE_LIGHT, height=0.55)
    ax_time.set_yticks(y, names)
    ax_time.set_xlabel("分钟")
    ax_time.set_title("完成时间", fontsize=19, fontweight="bold", pad=14)
    clean_axis(ax_time, "x")
    ax_time.tick_params(labelsize=12.5, length=0)
    ax_time.set_xlim(0, max(minutes) * 1.18)
    for bar, minute in zip(bars_time, minutes):
        ax_time.text(minute + 2, bar.get_y() + bar.get_height() / 2, f"{minute:.0f}", va="center", fontsize=12.5, color=PURPLE_DARK)
    footer(fig, "视觉评分范围7.5–9.0；所有项目功能分均为100。纵轴按视觉分排序，墙钟包含完整Agent工具过程。")
    save(fig, "前端Agent成绩.png")


def main() -> None:
    configure_style()
    chart_common_context_speed()
    chart_context_throughput()
    chart_context_wait()
    chart_context_yarn()
    chart_multimodal()
    chart_native_video()
    chart_dflash()
    chart_mtp()
    chart_frontend()
    print("\n".join(str(path) for path in sorted(CHARTS.glob("*.png"))))


if __name__ == "__main__":
    main()
