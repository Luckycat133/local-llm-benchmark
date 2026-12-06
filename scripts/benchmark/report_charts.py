#!/usr/bin/env python3
"""Matplotlib chart generation for run-level benchmark reports."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

def percent(data: list[dict[str, Any]], predicate: Any) -> float | None:
    if not data:
        return None
    return 100 * sum(bool(predicate(row)) for row in data) / len(data)


def successful(data: list[dict[str, Any]], phase: str) -> list[dict[str, Any]]:
    return [row for row in data if row.get("phase") == phase and row.get("status") == "success"]


def k(value: Any) -> str:
    if value is None:
        return "未测得"
    return f"{int(value) / 1024:,.1f}K"


def add_empty(ax: Any, title: str) -> None:
    ax.set_title(title)
    ax.text(0.5, 0.5, "No completed data", ha="center", va="center", transform=ax.transAxes)
    ax.set_xticks([])
    ax.set_yticks([])


def generate_charts(run: Path, data: list[dict[str, Any]]) -> list[Path]:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise SystemExit(
            "缺少 matplotlib。请运行：python3 -m pip install -r requirements.txt"
        ) from exc

    chart_dir = run / "charts"
    chart_dir.mkdir(exist_ok=True)
    created: list[Path] = []

    context = successful(data, "context")
    context = [row for row in context if row.get("retrieval")]
    context.sort(key=lambda row: row.get("actual_prompt_tokens", 0))

    fig, ax = plt.subplots(figsize=(10, 5.6))
    if context:
        xs = [row["actual_prompt_tokens"] / 1024 for row in context]
        ys = [row["retrieval"]["retrieval_accuracy"] * 100 for row in context]
        ax.plot(xs, ys, "o-", linewidth=2, label="7-anchor retrieval")
        ax.legend()
    aggregation = successful(data, "aggregation")
    aggregation = [row for row in aggregation if row.get("aggregation")]
    if aggregation:
        ax.plot(
            [row.get("actual_prompt_tokens", 0) / 1024 for row in aggregation],
            [100 if row["aggregation"].get("full_pass") else 0 for row in aggregation],
            "s--",
            linewidth=2,
            label="Multi-needle aggregation full pass",
        )
        ax.legend()
    if context or aggregation:
        ax.set_ylim(-3, 103)
        ax.set_xlabel("Actual prompt tokens (K)")
        ax.set_ylabel("Accuracy / pass (%)")
        ax.grid(alpha=0.25)
        ax.set_title("Long-context retrieval and aggregation")
    else:
        add_empty(ax, "Long-context retrieval and aggregation")
    created.append(save(fig, chart_dir / "01-context-retrieval.png", plt))

    fig, ax = plt.subplots(figsize=(10, 5.6))
    if context:
        xs = [row["actual_prompt_tokens"] / 1024 for row in context]
        ys = [row.get("prefill_tokens_per_second", 0) for row in context]
        ax.plot(xs, ys, "o-", color="#e07a5f", linewidth=2)
        ax.set_xlabel("Actual prompt tokens (K)")
        ax.set_ylabel("Prefill tokens/s")
        ax.grid(alpha=0.25)
        ax.set_title("Cold prefill throughput versus context")
    else:
        add_empty(ax, "Cold prefill throughput versus context")
    created.append(save(fig, chart_dir / "02-prefill.png", plt))

    fig, ax = plt.subplots(figsize=(10, 5.6))
    perf = successful(data, "depth_decode")
    perf = [row for row in perf if row.get("decode_tokens_per_second")]
    if not perf:
        perf = [
            row
            for row in data
            if row.get("status") == "success"
            and row.get("decode_tokens_per_second")
        ]
    if perf:
        perf.sort(key=lambda row: row.get("actual_prompt_tokens", 0))
        xs = [row.get("actual_prompt_tokens", 0) / 1024 for row in perf]
        ys = [row["decode_tokens_per_second"] for row in perf]
        ax.scatter(xs, ys, alpha=0.75, color="#3d405b")
        ax.set_xlabel("Actual prompt tokens (K)")
        ax.set_ylabel("Decode tokens/s")
        ax.grid(alpha=0.25)
        ax.set_title("Decode throughput versus active context")
    else:
        add_empty(ax, "Decode throughput versus active context")
    created.append(save(fig, chart_dir / "03-decode.png", plt))

    fig, ax = plt.subplots(figsize=(10, 5.6))
    cache = successful(data, "cache")
    grouped: dict[int, dict[str, float]] = defaultdict(dict)
    for row in cache:
        target = int(row.get("parameters", {}).get("target_prompt_tokens", 0))
        mode = str(row.get("parameters", {}).get("mode"))
        grouped[target][mode] = float(row.get("time_to_first_chunk_seconds", 0))
    if grouped:
        targets = sorted(grouped)
        x = list(range(len(targets)))
        width = 0.38
        ax.bar([v - width / 2 for v in x], [grouped[t].get("cold", 0) for t in targets], width, label="Cold")
        ax.bar([v + width / 2 for v in x], [grouped[t].get("warm", 0) for t in targets], width, label="Warm")
        ax.set_xticks(x, [f"{target / 1024:.0f}K" for target in targets])
        ax.set_ylabel("Time to first output chunk (seconds)")
        ax.set_title("Cold versus warm TTFT")
        ax.legend()
        ax.grid(axis="y", alpha=0.25)
    else:
        add_empty(ax, "Cold versus warm prefix processing")
    created.append(save(fig, chart_dir / "04-cache.png", plt))

    fig, ax = plt.subplots(figsize=(10, 5.6))
    outputs = successful(data, "output")
    plotted = False
    for row in outputs:
        windows = row.get("stream_windows", [])
        if not windows:
            continue
        xs = [window["chunk_end"] / 1024 for window in windows]
        ys = [window["chunks_per_second"] for window in windows]
        ax.plot(xs, ys, linewidth=1.4, label=row.get("case_id"))
        plotted = True
    if plotted:
        ax.set_xlabel("Generated stream chunks (K)")
        ax.set_ylabel("Chunks/s (token proxy)")
        ax.set_title("Continuous-output decode rate")
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8)
    else:
        add_empty(ax, "Continuous-output decode rate")
    created.append(save(fig, chart_dir / "05-output-decay.png", plt))

    fig, left = plt.subplots(figsize=(10, 5.6))
    memory_rows = [
        row
        for row in data
        if row.get("status") == "success"
        and row.get("actual_prompt_tokens")
        and row.get("resource_summary")
    ]
    memory_rows.sort(key=lambda row: row.get("actual_prompt_tokens", 0))
    if memory_rows:
        xs = [row["actual_prompt_tokens"] / 1024 for row in memory_rows]
        free = [row["resource_summary"].get("memory_free_min_percent") for row in memory_rows]
        swap = [row["resource_summary"].get("swap_peak_gib") for row in memory_rows]
        left.plot(xs, free, "o-", color="#2a9d8f", label="Minimum free memory %")
        left.set_xlabel("Actual prompt tokens (K)")
        left.set_ylabel("Minimum free memory (%)", color="#2a9d8f")
        right = left.twinx()
        right.plot(xs, swap, "s--", color="#e76f51", label="Peak swap GiB")
        right.set_ylabel("Peak swap (GiB)", color="#e76f51")
        left.grid(alpha=0.25)
        left.set_title("Memory and swap versus context")
    else:
        add_empty(left, "Memory and swap versus context")
    created.append(save(fig, chart_dir / "06-memory-swap.png", plt))

    fig, ax = plt.subplots(figsize=(10, 5.6))
    reasoning = successful(data, "reasoning")
    stability = successful(data, "stability")
    _reasoning_percent = percent(
        reasoning, lambda row: row.get("quality_score", {}).get("correct")
    )
    _stability_percent = percent(
        stability, lambda row: row.get("retrieval", {}).get("full_pass")
    )
    repo = successful(data, "repo")
    aggregation_percent = percent(
        aggregation, lambda row: row.get("aggregation", {}).get("full_pass")
    )
    agent_events = successful(data, "agent_tasks")
    agent_percent = None
    if agent_events:
        agent_percent = 100 * float(
            agent_events[-1].get("agent_tasks", {}).get("success_rate") or 0
        )
    values = [
        percent(reasoning, lambda row: row.get("quality_score", {}).get("correct")),
        percent(context, lambda row: row.get("retrieval", {}).get("full_pass")),
        aggregation_percent,
        percent(repo, lambda row: row.get("repo_score", {}).get("full_pass")),
        agent_percent,
    ]
    labels = ["Reasoning", "Context", "Aggregation", "Repo patch", "Agent tasks"]
    if any(value is not None for value in values):
        plotted_values = [value or 0 for value in values]
        bars = ax.bar(
            labels,
            plotted_values,
            color=["#81b29a", "#f2cc8f", "#e07a5f", "#3d405b", "#6d597a"],
        )
        ax.bar_label(bars, fmt="%.0f%%")
        ax.set_ylim(0, 110)
        ax.set_ylabel("Pass rate (%)")
        ax.set_title("Quality and stability summary")
        ax.grid(axis="y", alpha=0.25)
    else:
        add_empty(ax, "Quality and stability summary")
    created.append(save(fig, chart_dir / "07-summary.png", plt))

    fig, ax = plt.subplots(figsize=(10, 5.6))
    power = [row for row in data if row.get("event") == "power_sample"]
    if power:
        labels = [str(row.get("case_id")) for row in power]
        watts = [float(row.get("average_power_watts") or 0) for row in power]
        bars = ax.bar(labels, watts, color="#6d597a")
        ax.bar_label(bars, fmt="%.1f W")
        ax.set_ylabel("Average reported power (W)")
        ax.set_title("Representative workload power samples")
        ax.tick_params(axis="x", rotation=20)
        ax.grid(axis="y", alpha=0.25)
    else:
        add_empty(ax, "Representative workload power samples")
    created.append(save(fig, chart_dir / "08-power.png", plt))
    return created


def save(fig: Any, path: Path, plt: Any) -> Path:
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)
    return path
