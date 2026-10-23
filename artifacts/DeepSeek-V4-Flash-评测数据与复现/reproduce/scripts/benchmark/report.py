#!/usr/bin/env python3
"""Generate charts, a Chinese report, and video notes from a benchmark run."""

from __future__ import annotations

import argparse
import contextlib
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent.parent
RUNS = ROOT / "runs"


def read_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def rows(path: Path) -> list[dict[str, Any]]:
    values: list[dict[str, Any]] = []
    if not path.exists():
        return values
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                with contextlib.suppress(json.JSONDecodeError):
                    values.append(json.loads(line))
    return values


def choose_run(run_id: str | None) -> Path:
    if run_id:
        path = RUNS / run_id
        if not path.is_dir():
            raise SystemExit(f"找不到 run：{path}")
        return path
    candidates = sorted(
        (path for path in RUNS.iterdir() if path.is_dir() and (path / "results.jsonl").exists()),
        reverse=True,
    )
    if not candidates:
        raise SystemExit("没有可报告的 run")
    return candidates[0]


def terminal_rows(run: Path) -> list[dict[str, Any]]:
    terminal = [
        row
        for row in rows(run / "results.jsonl")
        if row.get("event") in {"case_end", "case_annotation", "power_sample"}
    ]
    latest_case_index = {
        str(row.get("case_id")): index
        for index, row in enumerate(terminal)
        if row.get("event") == "case_end" and row.get("case_id")
    }
    return [
        row
        for index, row in enumerate(terminal)
        if row.get("event") != "case_end"
        or latest_case_index.get(str(row.get("case_id"))) == index
    ]


def combined_rows(primary: Path, include_ids: list[str]) -> list[dict[str, Any]]:
    primary_environment = read_json(primary / "environment.json")
    digest = primary_environment.get("model_digest")
    selected = [primary]
    for run_id in include_ids:
        candidate = choose_run(run_id)
        environment = read_json(candidate / "environment.json")
        if digest and environment.get("model_digest") != digest:
            raise SystemExit(
                f"不能合并不同模型 digest：{primary.name} 与 {candidate.name}"
            )
        if candidate not in selected:
            selected.append(candidate)
    data: list[dict[str, Any]] = []
    for source in selected:
        for row in terminal_rows(source):
            data.append({"source_run": source.name, **row})
    return data


def successful(data: list[dict[str, Any]], phase: str) -> list[dict[str, Any]]:
    return [row for row in data if row.get("phase") == phase and row.get("status") == "success"]


def k(value: Any) -> str:
    if value is None:
        return "未测得"
    return f"{int(value) / 1024:,.1f}K"


def f(value: Any, digits: int = 1) -> str:
    if value is None:
        return "N/A"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "N/A"
    if not math.isfinite(number):
        return "N/A"
    return f"{number:.{digits}f}"


def allocation_boundary(data: list[dict[str, Any]]) -> tuple[int | None, int | None]:
    phase = [row for row in data if row.get("phase") == "allocation"]
    success = [
        int(row.get("observed_num_ctx") or row.get("parameters", {}).get("requested_num_ctx", 0))
        for row in phase
        if row.get("status") == "success"
    ]
    failures = [
        int(row.get("parameters", {}).get("requested_num_ctx", 0))
        for row in phase
        if row.get("status") in {"failed", "safety_stop"}
    ]
    return max(success) if success else None, min(failures) if failures else None


def input_boundary(
    data: list[dict[str, Any]],
) -> tuple[int | None, int | None, int | None]:
    phase = [
        row
        for row in data
        if row.get("phase") in {"context", "input_memory_boundary"}
        and row.get("case_id") != "context-calibration"
    ]
    success_rows = [row for row in phase if row.get("status") == "success"]
    processed = [int(row.get("actual_prompt_tokens", 0)) for row in success_rows]
    reliable = [
        int(row.get("actual_prompt_tokens", 0))
        for row in success_rows
        if row.get("retrieval", {}).get("full_pass")
    ]
    failures = [
        int(row.get("parameters", {}).get("target_prompt_tokens", 0))
        for row in phase
        if row.get("status") in {"failed", "safety_stop"}
    ]
    return (
        max(processed) if processed else None,
        max(reliable) if reliable else None,
        min(failures) if failures else None,
    )


def output_boundary(data: list[dict[str, Any]]) -> int | None:
    values = [
        int(row.get("actual_output_tokens", 0))
        for row in data
        if row.get("phase") == "output" and row.get("status") == "success"
    ]
    return max(values) if values else None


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
    reasoning_percent = percent(
        reasoning, lambda row: row.get("quality_score", {}).get("correct")
    )
    stability_percent = percent(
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


def percent(data: list[dict[str, Any]], predicate: Any) -> float | None:
    if not data:
        return None
    return 100 * sum(bool(predicate(row)) for row in data) / len(data)


def save(fig: Any, path: Path, plt: Any) -> Path:
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)
    return path


def model_summary(environment: dict[str, Any]) -> dict[str, Any]:
    show = environment.get("ollama_show", {})
    details = show.get("details", {})
    info = show.get("model_info", {})
    context_key = next((key for key in info if key.endswith(".context_length")), None)
    hardware_text = environment.get("hardware", {}).get("stdout", "")
    chip = "Unknown"
    memory = "Unknown"
    with contextlib.suppress(json.JSONDecodeError, KeyError, IndexError):
        hardware = json.loads(hardware_text)["SPHardwareDataType"][0]
        chip = hardware.get("chip_type", hardware.get("machine_model", "Unknown"))
        memory = hardware.get("physical_memory", "Unknown")
    return {
        "model": environment.get("config", {}).get("model", "Unknown"),
        "parameters": details.get("parameter_size", "Unknown"),
        "quantization": details.get("quantization_level", "Unknown"),
        "native_context": info.get(context_key) if context_key else None,
        "ollama": environment.get("ollama_version_api", {}).get("version", "Unknown"),
        "chip": chip,
        "memory": memory,
        "digest": environment.get("model_digest") or "Unknown",
    }


def write_report(run: Path, data: list[dict[str, Any]], charts: list[Path]) -> None:
    environment = read_json(run / "environment.json")
    state = read_json(run / "state.json") if (run / "state.json").exists() else {}
    model = model_summary(environment)
    is_dry_run = state.get("run_mode") == "dry_run" or any(
        row.get("dry_run") for row in data
    )
    is_smoke = state.get("run_mode") == "smoke"
    metrics_data = [] if is_dry_run else data
    allocation_ok, allocation_fail = allocation_boundary(metrics_data)
    input_processed, input_reliable, input_fail = input_boundary(metrics_data)
    output_ok = output_boundary(metrics_data)
    reasoning = successful(metrics_data, "reasoning")
    stability = successful(metrics_data, "stability")
    reasoning_percent = percent(
        reasoning, lambda row: row.get("quality_score", {}).get("correct")
    )
    stability_percent = percent(
        stability, lambda row: row.get("retrieval", {}).get("full_pass")
    )
    all_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    source_runs = sorted({str(row.get("source_run", run.name)) for row in data})
    for row in data:
        if row.get("event") != "case_end":
            continue
        all_counts[str(row.get("phase"))][str(row.get("status"))] += 1

    phase_lines = []
    for phase in sorted(all_counts):
        counts = all_counts[phase]
        phase_lines.append(
            f"| {phase} | {counts.get('success', 0)} | {counts.get('failed', 0)} | "
            f"{counts.get('safety_stop', 0)} | {counts.get('skipped', 0)} | "
            f"{counts.get('deferred', 0)} |"
        )

    dry_notice = (
        "> **DRY-RUN：本报告只验证流程，所有档位均未实际调用模型，不能作为性能数据。**\n\n"
        if is_dry_run
        else (
            "> **SMOKE TEST：本报告只验证真实 API 流程，档位被主动缩小，不能作为能力边界。**\n\n"
            if is_smoke
            else ""
        )
    )
    report = f"""# {model['model']} 本地能力边界报告

运行编号：`{run.name}`

合并证据来源：{', '.join(f'`{name}`' for name in source_runs)}

{dry_notice}## 结论卡片

- 最大成功 KV 分配：**{k(allocation_ok)}**
- 最小失败 KV 分配：**{k(allocation_fail)}**
- 最大完成处理的实际输入：**{k(input_processed)} tokens**
- 最大完整检索通过输入：**{k(input_reliable)} tokens**
- 首个失败输入目标：**{k(input_fail)}**
- 最大成功连续输出：**{k(output_ok)} tokens**
- 推理题正确率：**{f(reasoning_percent, 0)}%**
- 最高档稳定性通过率：**{f(stability_percent, 0)}%**

以上数字只代表本次运行。只有成功复测三次的档位才能称为“稳定通过”；单次成功不会自动升级为稳定边界。

## 环境

| 项目 | 值 |
|---|---|
| 芯片 | {model['chip']} |
| 内存 | {model['memory']} |
| 模型 | {model['model']} |
| 参数量 | {model['parameters']} |
| 量化 | {model['quantization']} |
| 模型元数据上下文 | {k(model['native_context'])} |
| Ollama | {model['ollama']} |
| 模型 digest | `{model['digest']}` |

## 各阶段状态

| 阶段 | 成功 | 失败 | 安全停止 | 跳过 | 延后 |
|---|---:|---:|---:|---:|---:|
{chr(10).join(phase_lines)}

## 指标解释

- “KV 分配成功”只说明 Ollama 能为该 `num_ctx` 装载模型，不等于能填入同样长度的真实 prompt。
- “实际输入”使用 Ollama 返回的 `prompt_eval_count`，不是脚本估算值或档位标签。
- 连续输出使用实际 `eval_count`；请求上限不等于完成输出量。
- 第一次 OOM、连接断开或持续 critical 只定义失败上界，最大稳定档还需要复测。
- Claude Code 结果属于模型、适配层、工具协议和客户端的系统表现，不与纯模型结果混合。

## 图表

"""
    for path in charts:
        report += f"![{path.stem}](charts/{path.name})\n\n"
    report += "## 原始证据\n\n完整事件流见 `results.jsonl`，资源采样、压缩 prompt 与完整响应见 `raw/`。\n"
    annotations = [row for row in data if row.get("event") == "case_annotation"]
    if annotations:
        report += "\n## 恢复后测量标记\n\n"
        for row in annotations:
            if row.get("classification") == "recovery_reprefill_second_cold":
                report += (
                    f"- `{row.get('case_id')}`：恢复后重新预填充，"
                    f"`n_prompt_tokens_cache={row.get('n_prompt_tokens_cache')}`；"
                    "不计为有效 warm-cache 结果。\n"
                )
    (run / "REPORT.md").write_text(report, encoding="utf-8")

    captures = sorted((run / "captures").glob("*.png")) if (run / "captures").exists() else []
    notable = [
        row
        for row in data
        if row.get("status") in {"failed", "safety_stop"}
        or row.get("case_id", "").startswith("stability-")
    ]
    notes = f"""# 视频拍摄与剪辑笔记

运行编号：`{run.name}`

## 推荐开场

这次不只测一个保守的 128K 或 256K 档位，而是把 KV 分配、真实长输入、连续长输出和输入输出组合分别推到这台 Mac 的实际安全边界。

## 建议章节

1. 机器、模型和 Ollama 配置
2. 为什么“标称上下文”不等于实际输入 token
3. KV Cache 能分配到哪里
4. 真实 Needle 和多跳检索能用到哪里
5. 冷缓存、热缓存和 prefill 衰减
6. 8K 到 256K 连续输出及速度曲线
7. 大输入加大输出的组合压力
8. 逻辑、找 Bug 和六文件代码库
9. Claude Code 实战
10. OOM、安全停止和恢复结果
11. 最终适用场景

## 屏幕数据卡

- 最大成功 KV 分配：{k(allocation_ok)}
- 最小失败 KV 分配：{k(allocation_fail)}
- 最大完成处理的实际输入：{k(input_processed)}
- 最大完整检索通过输入：{k(input_reliable)}
- 最大成功连续输出：{k(output_ok)}
- 模型：{model['model']} / {model['quantization']}
- 硬件：{model['chip']} / {model['memory']}

## 需要录制或补录的画面

- `python3 benchmark.py doctor`
- `python3 benchmark.py plan`
- 最后稳定上下文档位的终端结果
- 第一个失败或安全停止档位及资源变化
- 长输出曲线滚动片段
- `raw/agent_workspace/` 中的 Claude Code 修复过程
- 修复后的单元测试输出

## 已有周期截图

{chr(10).join(f'- `{path.relative_to(run)}`' for path in captures) or '- 本次运行没有启用全屏周期截图'}

## 关键事件时间点

{chr(10).join(f"- {row.get('timestamp')} — {row.get('case_id')} — {row.get('status')}" for row in notable) or '- 尚无失败或稳定性事件'}

## 措辞边界

- 单次成功说“本次通过”。
- 三次成功才说“稳定通过”。
- 失败档说“首次受控失败”，不要说模型官方上限。
- 所有结论必须带上本机、该量化、该模型 digest 和 Ollama 版本。
"""
    (run / "VIDEO_NOTES.md").write_text(notes, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id")
    parser.add_argument(
        "--include-run",
        action="append",
        default=[],
        help="merge evidence from another run with the same model digest",
    )
    args = parser.parse_args()
    run = choose_run(args.run_id)
    data = combined_rows(run, args.include_run)
    charts = generate_charts(run, data)
    write_report(run, data, charts)
    print(f"报告：{run / 'REPORT.md'}")
    print(f"视频笔记：{run / 'VIDEO_NOTES.md'}")
    print(f"图表：{run / 'charts'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
