#!/usr/bin/env python3
"""Generate human-readable Markdown report and charts from a benchmark run."""

from __future__ import annotations

import argparse
from collections import defaultdict
import contextlib
import json
import math
import re
from pathlib import Path
from typing import Any

try:
    from scripts.benchmark.benchmark_io import atomic_text, read_json
    from scripts.benchmark.report_charts import add_empty, generate_charts, measured_pass_rate, save  # noqa: F401
except ModuleNotFoundError:
    from benchmark_io import atomic_text, read_json  # type: ignore[no-redef]
    from report_charts import add_empty, generate_charts, measured_pass_rate, save  # noqa: F401  # type: ignore[no-redef]

def rows(path: Path) -> list[dict[str, Any]]:
    """Read the local report's complete event ledger without dropping rows."""
    result = []
    try:
        with path.open(encoding="utf-8") as source:
            for line_number, line in enumerate(source, 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError as error:
                    raise SystemExit(f"{path}:{line_number}: invalid report event JSON") from error
                if not isinstance(row, dict):
                    raise SystemExit(f"{path}:{line_number}: report event must be an object")
                result.append(row)
    except (OSError, UnicodeError) as error:
        raise SystemExit(f"{path}: unable to read the report event ledger") from error
    return result


ROOT = Path(__file__).resolve().parent.parent.parent
RUNS = ROOT / "runs"
RUNS_DIR = RUNS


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


def terminal_rows(
    run: Path, *, include_unfinished: bool = False
) -> list[dict[str, Any]]:
    events = rows(run / "results.jsonl")
    attempts = {"case_start", "case_end"} if include_unfinished else {"case_end"}
    latest_case_index = {}
    latest_observed_index = {}
    for index, row in enumerate(events):
        event = row.get("event")
        if event not in attempts or not row.get("case_id"):
            continue
        case = str(row["case_id"])
        latest_case_index[case] = index
        if (
            include_unfinished
            and event == "case_end"
            and not row.get("dry_run")
            and row.get("status") not in {"skipped", "deferred"}
        ):
            latest_observed_index[case] = index
    # A dry retry or a mode-unknown unfinished start is not a new measurement.
    latest_indices = set(latest_case_index.values()) | set(latest_observed_index.values())
    selected = []
    for index, row in enumerate(events):
        event = row.get("event")
        if event in attempts:
            if index not in latest_indices:
                continue
            if event == "case_start":
                # Report-only status: a start has no terminal event or writer mode.
                row = {**row, "event": "case_unfinished", "status": "unfinished"}
        elif event not in {"case_annotation", "power_sample"}:
            continue
        selected.append(row)
    return selected


def _recorded_digest(run: Path) -> str | None:
    value = read_json(run / "environment.json").get("model_digest")
    if not isinstance(value, str):
        return None
    # Ollama records a full SHA-256; the optional algorithm prefix does not change its identity.
    match = re.fullmatch(r"(?:sha256:)?([0-9a-f]{64})", value.strip(), re.ASCII | re.IGNORECASE)
    return match.group(1).lower() if match else None


def combined_rows(primary: Path, include_ids: list[str]) -> list[dict[str, Any]]:
    digest = _recorded_digest(primary)
    selected = [primary]
    resolved_runs = {primary.resolve()}
    for run_id in include_ids:
        candidate = choose_run(run_id)
        resolved = candidate.resolve()
        if resolved in resolved_runs:
            continue
        candidate_digest = _recorded_digest(candidate)
        if digest is None or candidate_digest is None:
            raise SystemExit(
                f"缺少可核验的模型 digest，不能合并：{primary.name} 与 {candidate.name}"
            )
        if candidate_digest != digest:
            raise SystemExit(
                f"不能合并不同模型 digest：{primary.name} 与 {candidate.name}"
            )
        selected.append(candidate)
        resolved_runs.add(resolved)
    data: list[dict[str, Any]] = []
    for source in selected:
        for row in terminal_rows(source, include_unfinished=True):
            data.append({"source_run": source.name, **row})
    return data


def observed_rows(data: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [row for row in data if not row.get("dry_run")]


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


def format_rate(value: float | None) -> str:
    return "N/A" if value is None else f"{value:.0f}%"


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


def percent(data: list[dict[str, Any]], predicate: Any) -> float | None:
    if not data:
        return None
    return 100 * sum(bool(predicate(row)) for row in data) / len(data)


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
    # A resumed run can change mode. State describes its latest invocation only;
    # the writer's per-event dry_run flag is the historical evidence.
    has_dry_run = state.get("run_mode") == "dry_run" or any(
        row.get("dry_run") for row in data
    )
    is_smoke = state.get("run_mode") == "smoke"
    metrics_data = [row for row in observed_rows(data) if row.get("event") == "case_end"]
    allocation_ok, allocation_fail = allocation_boundary(metrics_data)
    input_processed, input_reliable, input_fail = input_boundary(metrics_data)
    output_ok = output_boundary(metrics_data)
    reasoning_percent = measured_pass_rate(metrics_data, "reasoning", "quality_score", "correct")
    stability_percent = measured_pass_rate(metrics_data, "stability", "retrieval")
    all_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    source_runs = sorted({str(row.get("source_run", run.name)) for row in data})
    for row in data:
        if row.get("event") not in {"case_end", "case_unfinished"}:
            continue
        status = row.get("status")
        if status == "success" and row.get("dry_run"):
            status = "planned"
        all_counts[str(row.get("phase"))][str(status)] += 1

    phase_lines = []
    for phase in sorted(all_counts):
        counts = all_counts[phase]
        phase_lines.append(
            f"| {phase} | {counts.get('success', 0)} | {counts.get('failed', 0)} | "
            f"{counts.get('safety_stop', 0)} | {counts.get('interrupted', 0)} | "
            f"{counts.get('unfinished', 0)} | {counts.get('skipped', 0)} | "
            f"{counts.get('deferred', 0)} | {counts.get('planned', 0)} |"
        )

    notice = ""
    if has_dry_run:
        notice = (
            "> **含 DRY-RUN：演练没有发送模型请求，仅计为计划；性能指标只采纳非演练证据。**\n\n"
            if any(row.get("status") == "success" for row in metrics_data)
            else "> **DRY-RUN：演练未发送模型请求，本报告没有成功测量。**\n\n"
        )
    if is_smoke:
        notice += "> **SMOKE TEST：档位被主动缩小，不能作为能力边界。**\n\n"
    run_status = state.get("run_status") or "未记录"
    report = f"""# {model['model']} 本地能力边界报告

运行编号：`{run.name}`

账本流程状态：`{run_status}`

合并证据来源：{', '.join(f'`{name}`' for name in source_runs)}

{notice}## 结论卡片

- 最大成功 KV 分配：**{k(allocation_ok)}**
- 最小失败 KV 分配：**{k(allocation_fail)}**
- 最大完成处理的实际输入：**{k(input_processed)} tokens**
- 最大完整检索通过输入：**{k(input_reliable)} tokens**
- 首个失败输入目标：**{k(input_fail)}**
- 最大成功连续输出：**{k(output_ok)} tokens**
- 推理题正确率：**{format_rate(reasoning_percent)}**
- 最高档稳定性通过率：**{format_rate(stability_percent)}**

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

| 阶段 | 成功 | 失败 | 安全停止 | 中断 | 未结束 | 跳过 | 延后 | 计划（未请求） |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(phase_lines)}

同一档位可同时保留最近一次真实终态和后来未请求的计划、跳过/延后或未结束的记录。
没有终态的起点不推断演练或正式模式；未结束不算新测量。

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
    atomic_text(run / "REPORT.md", report)

    captures = sorted((run / "captures").glob("*.png")) if (run / "captures").exists() else []
    notable = [
        row
        for row in data
        if row.get("status") in {"failed", "safety_stop", "interrupted", "unfinished"}
        or (not row.get("dry_run") and row.get("case_id", "").startswith("stability-"))
    ]
    if not any(row.get("status") == "success" for row in metrics_data):
        opening = "未记录成功测量；仅介绍计划或中断等已知状态，不作为模型性能。"
    elif any(row.get("status") in {"interrupted", "unfinished"} for row in notable):
        opening = "仅介绍已有终态证据，未完成的档位不按成功呈现。"
    else:
        opening = "这次不只测一个保守的 128K 或 256K 档位，而是把 KV 分配、真实长输入、连续长输出和输入输出组合分别推到这台 Mac 的实际安全边界。"
    notes = f"""# 视频拍摄与剪辑笔记

运行编号：`{run.name}`

## 推荐开场

{opening}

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
    atomic_text(run / "VIDEO_NOTES.md", notes)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id")
    parser.add_argument(
        "--include-run",
        action="append",
        default=[],
        help="merge evidence from another run with the same recorded SHA-256 model digest",
    )
    args = parser.parse_args()
    run = choose_run(args.run_id)
    data = combined_rows(run, args.include_run)
    charts = generate_charts(run, observed_rows(data))
    write_report(run, data, charts)
    print(f"报告：{run / 'REPORT.md'}")
    print(f"视频笔记：{run / 'VIDEO_NOTES.md'}")
    print(f"图表：{run / 'charts'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
