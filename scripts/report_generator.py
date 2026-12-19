#!/usr/bin/env python3
"""Generate the final video-oriented benchmark report from reviewed results."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter


ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "artifacts" / "deepseek-v4-evaluation-20260821"
DATA = OUT / "data"
CHARTS = OUT / "charts"

CONTEXT = [
    {"prompt_tokens": 1077, "prefill_tps": 262.552, "decode_tps": 19.609, "ttft_s": 61.640, "swap_peak_gib": 0.730, "memory_free_min_pct": 12},
    {"prompt_tokens": 8092, "prefill_tps": 253.411, "decode_tps": 21.381, "ttft_s": 39.969, "swap_peak_gib": 0.730, "memory_free_min_pct": 13},
    {"prompt_tokens": 32096, "prefill_tps": 158.242, "decode_tps": 19.203, "ttft_s": 210.834, "swap_peak_gib": 0.730, "memory_free_min_pct": 13},
    {"prompt_tokens": 64094, "prefill_tps": 101.781, "decode_tps": 18.157, "ttft_s": 638.209, "swap_peak_gib": 0.730, "memory_free_min_pct": 13},
    {"prompt_tokens": 127968, "prefill_tps": 57.996, "decode_tps": 15.026, "ttft_s": 2216.212, "swap_peak_gib": 6.318, "memory_free_min_pct": 5},
    {"prompt_tokens": 191920, "prefill_tps": 45.617, "decode_tps": 14.487, "ttft_s": 4217.394, "swap_peak_gib": 9.328, "memory_free_min_pct": 4},
    {"prompt_tokens": 255873, "prefill_tps": 40.896, "decode_tps": 13.410, "ttft_s": 6266.845, "swap_peak_gib": 11.695, "memory_free_min_pct": 6},
]

FRONTEND = [
    {"project": "Three.js 海洋", "local_time_s": 1192, "cloud_time_s": 1983, "local_output": 18718, "cloud_output": 184101, "local_score": 4.0, "cloud_score": 8.3},
    {"project": "无线耳机落地页", "local_time_s": 1105, "cloud_time_s": 381, "local_output": 16497, "cloud_output": 54787, "local_score": 8.5, "cloud_score": 5.8},
    {"project": "能源监控仪表盘", "local_time_s": 1155, "cloud_time_s": 661, "local_output": 14758, "cloud_output": 72758, "local_score": 8.7, "cloud_score": 9.2},
]

BLIND_DETAIL = [
    {"project": "Three.js 海洋", "candidate": "A", "revealed": "本地 Q8/high", "polish": 1.2, "composition": 1.0, "responsive": 0.9, "usability": 0.9, "total": 4.0, "note": "可运行且自适应，但天空光点和低对比度海面削弱真实感，缺少明确构图重点。"},
    {"project": "Three.js 海洋", "candidate": "B", "revealed": "云端 Flash/max", "polish": 3.6, "composition": 1.8, "responsive": 1.3, "usability": 1.6, "total": 8.3, "note": "水面高光、雾化和参数面板明显更完整；手机端面板占屏较大。"},
    {"project": "无线耳机落地页", "candidate": "A", "revealed": "本地 Q8/high", "polish": 3.4, "composition": 1.8, "responsive": 1.7, "usability": 1.6, "total": 8.5, "note": "层级、留白和移动布局完整，产品图形较抽象但整体可交付。"},
    {"project": "无线耳机落地页", "candidate": "B", "revealed": "云端 Flash/max", "polish": 3.2, "composition": 1.6, "responsive": 0.4, "usability": 0.6, "total": 5.8, "note": "视觉语言成熟，但默认展开的移动菜单遮挡首屏，桌面和手机均受影响。"},
    {"project": "能源监控仪表盘", "candidate": "A", "revealed": "本地 Q8/high", "polish": 3.4, "composition": 1.8, "responsive": 1.8, "usability": 1.7, "total": 8.7, "note": "信息密度高、图表清楚，移动端收敛合理。"},
    {"project": "能源监控仪表盘", "candidate": "B", "revealed": "云端 Flash/max", "polish": 3.7, "composition": 1.9, "responsive": 1.8, "usability": 1.8, "total": 9.2, "note": "桌面信息架构与细节最佳，移动底栏和卡片布局完整。"},
]

AGENT = [
    {"task": "修复失败测试", "solved": True, "seconds": 148.061},
    {"task": "新增 REST endpoint", "solved": True, "seconds": 210.670},
    {"task": "跨文件流程修复", "solved": True, "seconds": 124.098},
    {"task": "SQL 注入修复", "solved": True, "seconds": 104.827},
    {"task": "大型仓库跨文件改动", "solved": True, "seconds": 897.619},
]

COSTS = [
    {"mode": "本地实测电费", "cny": 0.0722},
    {"mode": "本地 token 的 API 价格折算估值", "cny": 0.35833055},
    {"mode": "云端 API 实际扣费", "cny": 3.12},
]


def setup() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    CHARTS.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({
        "font.sans-serif": ["PingFang SC", "Arial Unicode MS", "Heiti TC", "DejaVu Sans"],
        "axes.unicode_minus": False,
        "figure.dpi": 150,
        "axes.titleweight": "bold",
    })


def save_csv(name: str, rows: list[dict]) -> None:
    with (DATA / name).open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def finish(fig, name: str) -> None:
    fig.tight_layout()
    try:
        fig.savefig(CHARTS / name, bbox_inches="tight", facecolor="white")
    finally:
        plt.close(fig)


def charts() -> None:
    x = [r["prompt_tokens"] / 1024 for r in CONTEXT]

    fig, ax = plt.subplots(figsize=(9, 5.2))
    ax.plot(x, [r["decode_tps"] for r in CONTEXT], marker="o", lw=2.4, color="#2563eb")
    ax.set(title="上下文增长时 Decode 速度下降", xlabel="实际 Prompt 长度（Ki tokens）", ylabel="Decode（tok/s）")
    ax.grid(alpha=.22)
    finish(fig, "01-context-decode.png")

    fig, ax = plt.subplots(figsize=(9, 5.2))
    ax.plot(x, [r["prefill_tps"] for r in CONTEXT], marker="o", lw=2.4, color="#0f766e")
    ax.set(title="上下文增长时 Prefill 吞吐下降", xlabel="实际 Prompt 长度（Ki tokens）", ylabel="Prefill（tok/s）")
    ax.grid(alpha=.22)
    finish(fig, "02-context-prefill.png")

    fig, ax = plt.subplots(figsize=(9, 5.2))
    ax.plot(x, [r["swap_peak_gib"] for r in CONTEXT], marker="o", lw=2.4, color="#dc2626")
    ax.set(title="长上下文开始明显占用 Swap", xlabel="实际 Prompt 长度（Ki tokens）", ylabel="峰值 Swap（GiB）")
    ax.grid(alpha=.22)
    finish(fig, "03-context-swap.png")

    fig, ax = plt.subplots(figsize=(9, 3.8))
    labels = ["明确成功下界", "失败目标档"]
    vals = [355325, 393216]
    colors = ["#16a34a", "#dc2626"]
    bars = ax.barh(labels, vals, color=colors, height=.55)
    ax.bar_label(bars, labels=[f"{v:,}" for v in vals], padding=6)
    ax.set(title="冷输入边界区间", xlabel="tokens", xlim=(0, 430000))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v/1000:.0f}K"))
    configured = 365 * 1024
    ax.axvline(configured, color="#7c3aed", ls="--", lw=2)
    ax.text(configured, 1.01, "365K 工程配置", transform=ax.get_xaxis_transform(), ha="center", va="bottom", color="#7c3aed", weight="bold")
    finish(fig, "04-input-boundary.png")

    fig, ax = plt.subplots(figsize=(9, 5.2))
    pos = range(len(FRONTEND))
    width = .36
    ax.bar([p - width/2 for p in pos], [r["local_score"] for r in FRONTEND], width, label="本地 Q8/high", color="#2563eb")
    ax.bar([p + width/2 for p in pos], [r["cloud_score"] for r in FRONTEND], width, label="云端 Flash/max", color="#f97316")
    ax.set(title="前端成品截图复核分数", ylabel="视觉与可用性（10 分）", ylim=(0, 10), xticks=list(pos), xticklabels=[r["project"] for r in FRONTEND])
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=.2)
    finish(fig, "05-frontend-review.png")

    fig, ax = plt.subplots(figsize=(9, 4.6))
    bars = ax.barh([r["mode"] for r in COSTS], [r["cny"] for r in COSTS], color=["#16a34a", "#2563eb", "#f97316"])
    ax.bar_label(bars, labels=[f"¥{r['cny']:.4f}" if r["cny"] < 1 else f"¥{r['cny']:.2f}" for r in COSTS], padding=5)
    ax.set(title="三项前端任务的实测与折算成本", xlabel="人民币", xlim=(0, 3.5))
    ax.grid(axis="x", alpha=.2)
    finish(fig, "06-cost-comparison.png")


def report_markdown() -> str:
    return """# Mac Studio 本地 DeepSeek V4 Flash Q8 评测总结

## Executive Summary

这台 M2 Ultra 192GB Mac Studio 能完整驻留本地 DeepSeek V4 Flash Q8，并在常规 Agent 工作中维持约 **21 tok/s** 的生成速度。随着冷 Prompt 从约 1K 增长到 256K，Decode 从 19.61 降至 13.41 tok/s，Prefill 从 262.55 降至 40.90 tok/s；Prefill 与首 token 等待是长上下文的主要耗时。

冷输入边界结果：**355,325 tokens 已成功并进入不限 token 输出；393,216 目标档失败**。crouter 日常配置采用 **365K**，位于成功档与失败档之间。

真实 Coding Agent 五题最终 **5/5 通过**。三项一句话前端任务揭示了更直观的差异：本地 Q8 的结构化 UI 很强，但 Three.js 写实海洋明显落后；云端 Flash 在海洋与仪表盘上更精致，却在落地页留下默认展开菜单的运行态 Bug。

## 关键发现

### 1. 上下文越长，先慢在“读”，再慢在“写”

![Decode 曲线](../charts/01-context-decode.png)

![Prefill 曲线](../charts/02-context-prefill.png)

从 64K 以后，Prefill 和 TTFT 增长非常明显。255,873-token 档的首 chunk 等待约 104.4 分钟，生成速度仍有 13.41 tok/s；长上下文的主要体验瓶颈在读入和首 token 等待。

### 2. 128K 后 Swap 开始成为重要变量

![Swap 曲线](../charts/03-context-swap.png)

128K、192K、256K 档峰值 Swap 分别约 6.32、9.33、11.70GiB，显示 128K 以后内存压力持续上升。

### 3. 输入边界：355K 成功，393K 失败

![输入边界](../charts/04-input-boundary.png)

- 323,231 tokens：冷输入成功并进入不限输出。
- 355,325 tokens：冷输入成功并进入不限输出。
- 393,216 目标档：运行 11,504 秒后流结束但无 terminal done，判定失败。
- 365K：crouter 日常配置值，位于成功档与失败档之间。

### 4. Agent 任务完成率高，但耗时差异很大

五项独立评分任务全部通过。四个小中型任务耗时 105–211 秒；大型跨文件改动用 898 秒完成并通过测试。

### 5. 前端成品：功能与视觉一起看

![前端复核](../charts/05-frontend-review.png)

三项本地成品自动功能均通过，视觉分从 4.0 到 8.7；云端落地页功能 100%，但默认展开菜单遮挡首屏。截图复核补充了最终成品的视觉与运行状态。

| 项目 | 本地时间 | 云端时间 | 本地输出 | 云端输出 | 本地复核 | 云端复核 |
|---|---:|---:|---:|---:|---:|---:|
| Three.js 海洋 | 19m52s | 33m03s | 18,718 | 184,101 | 4.0 | 8.3 |
| 无线耳机落地页 | 18m25s | 6m21s | 16,497 | 54,787 | 8.5 | 5.8 |
| 能源监控仪表盘 | 19m15s | 11m01s | 14,758 | 72,758 | 8.7 | 9.2 |

### 6. 本地电费很低，硬件成本才是大头

![成本对比](../charts/06-cost-comparison.png)

三项本地任务实测能耗 108.914Wh。按深圳居民第一档平期 ¥0.66286875/kWh，电费约 **¥0.0722**。按本次账单对应的单价（缓存命中 ¥0.05/百万、未命中 ¥1.5/百万、输出 ¥4.5/百万），本地 token 的 API 价格折算为 **¥0.3583**；云端三项逐类计算为 ¥3.1236，账户实扣 **¥3.12**。设备折旧在讲解页单独计算。

## 建议的视频结论

1. M2 Ultra 192GB 跑 Q8 的短中上下文 Decode 很稳定，真实 Agent 约 21 tok/s。
2. 128K 以后，Prefill、TTFT 和 Swap 才是主要体验瓶颈；256K 可跑但等待很长。
3. 355,325 tokens 已成功，393,216 目标档失败，日常配置取 365K。
4. 本地模型做落地页、仪表盘已经接近可交付；写实 Three.js 场景更能暴露质量损失。
5. Agent 成功率、功能分和运行态截图共同说明真实交付能力。

## 数据来源

- `runs/evening-useful-20260810/results.jsonl`
- `runs/medium-tail-20260814/results.jsonl`
- `runs/medium-after-192k-20260814/results.jsonl`
- `runs/boundary-320k-cold-20260813/`
- `runs/boundary-352k-cold-20260813/`
- `runs/boundary-384k-cold-retry3-20260811/`
- `runs/coding-agent-20260810/raw/agent_tasks/scorecard.json`
- `runs/coding-agent-large-unlimited-20260811/raw/agent_tasks/scorecard.json`
- `frontend-comparison/docs/FRONTEND_RESULTS_CN.md`
"""


def video_notes() -> str:
    return """# 视频提纲

## 推荐标题

《192GB Mac Studio 本地跑 DeepSeek V4 Flash：21 tok/s、355K 输入、真实 Agent 到底能不能用？》

## 8–12 分钟结构

1. **00:00 结论先行**：Q8 可完整驻留，真实前端 Agent 约 21 tok/s；355,325 输入成功，393,216 目标失败。
2. **00:35 测试环境**：M2 Ultra 192GB、本地 Ollama、Claude Code 外壳。
3. **01:20 性能曲线**：依次展示 Decode、Prefill、Swap 三张图；点明长上下文主要慢在读入和首 token。
4. **03:10 边界测试**：展示 320K、352K 成功记录和 384K 目标失败；日常配置取 365K。
5. **04:30 Coding Agent**：五题 5/5，大型跨文件任务 14m58s 完成。
6. **05:30 前端三连**：海洋、落地页、仪表盘各放本地/云端桌面和手机成品；海洋是最大质量差，落地页展示云端菜单 Bug。
7. **08:00 成本与功耗**：本地 108.914Wh、深圳电费 ¥0.0722；云端实际扣费 ¥3.12；再加入设备折旧情景。
8. **09:10 结论**：适合隐私代码、长时间 Agent、结构化 UI；256K 以上更适合离线排队任务。

## 必放 B-roll

- Claude Code 实际执行与工具调用片段。
- mactop 中 llama-server、GPU active、整机功耗和内存占用。
- 三组桌面/手机截图并排。
- 320K/352K 成功日志与 384K 失败归档。
- 五题 scorecard 的通过结果。

"""


def blind_review() -> str:
    lines = [
        "# 前端成品截图 A/B 复核", "",
        "评分维度为视觉精度 4 分、构图层级 2 分、响应式 2 分、可用性与明显 Bug 2 分。桌面与手机最终截图完成评分后再写入模型映射。", "",
        "| 项目 | 编号 | 揭盲 | 精度/4 | 构图/2 | 响应式/2 | 可用性/2 | 总分/10 | 观察 |", "|---|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for r in BLIND_DETAIL:
        lines.append(f"| {r['project']} | {r['candidate']} | {r['revealed']} | {r['polish']:.1f} | {r['composition']:.1f} | {r['responsive']:.1f} | {r['usability']:.1f} | {r['total']:.1f} | {r['note']} |")
    lines += ["", "结论：云端在写实海洋和复杂仪表盘上更强；本地在常规产品页上更稳。云端落地页的默认展开菜单说明最终页面仍要做运行态检查。", ""]
    return "\n".join(lines)


def artifact() -> dict:
    generated = datetime.now(timezone.utc).isoformat()
    summary = [{
        "stable_input": 355325,
        "configured_context": 365 * 1024,
        "agent_success": 1.0,
        "local_energy_wh": 108.914,
        "cloud_cost": 3.12,
    }]
    charts_def = [
        ("decode", "上下文增长时 Decode 速度下降", "context", "line", "prompt_k", "decode_tps", "Ki tokens", "tok/s", None),
        ("prefill", "上下文增长时 Prefill 吞吐下降", "context", "line", "prompt_k", "prefill_tps", "Ki tokens", "tok/s", None),
        ("swap", "长上下文开始明显占用 Swap", "context", "line", "prompt_k", "swap_peak_gib", "Ki tokens", "GiB", None),
        ("boundary", "冷输入边界区间", "boundary", "bar", "label", "tokens", "档位", "tokens", None),
        ("frontend", "前端成品截图复核分数", "frontend_scores", "bar", "project", "score", "项目", "分数", "series"),
        ("cost", "三项前端任务的实测与折算成本", "costs", "bar", "mode", "cny", "项目", "人民币", None),
    ]
    chart_objs = []
    for cid, title, dataset, ctype, xfield, yfield, xlabel, ylabel, color in charts_def:
        enc = {
            "x": {"field": xfield, "type": "quantitative" if xfield == "prompt_k" else "nominal", "label": xlabel},
            "y": {"field": yfield, "type": "quantitative", "label": ylabel},
        }
        if color:
            enc["color"] = {"field": color, "type": "nominal", "label": "配置"}
        chart_objs.append({"id": cid, "title": title, "type": ctype, "dataset": dataset, "sourceId": "benchmark_archive", "encodings": enc, "layout": "full"})
    return {
        "surface": "report",
        "manifest": {
            "version": 1, "surface": "report", "title": "Mac Studio 本地 DeepSeek V4 Flash Q8 评测", "description": "视频制作使用的可复核工程评测总结。", "generatedAt": generated,
            "cards": [
                {"id": "boundary_card", "description": "已确认的最大成功冷输入。", "dataset": "summary", "sourceId": "benchmark_archive", "metrics": [{"label": "成功输入下界", "field": "stable_input", "format": "number"}]},
                {"id": "agent_card", "description": "独立测试评分。", "dataset": "summary", "sourceId": "benchmark_archive", "metrics": [{"label": "Coding Agent 成功率", "field": "agent_success", "format": "percent"}]},
                {"id": "energy_card", "description": "三项本地前端任务。", "dataset": "summary", "sourceId": "frontend_archive", "metrics": [{"label": "本地能耗 Wh", "field": "local_energy_wh", "format": "number"}]},
                {"id": "cost_card", "description": "用户提供的账户实际扣费。", "dataset": "summary", "sourceId": "frontend_archive", "metrics": [{"label": "云端 API 实付 ¥", "field": "cloud_cost", "format": "number"}]},
            ],
            "charts": chart_objs,
            "tables": [{
                "id": "context_table", "title": "上下文性能明细", "dataset": "context", "sourceId": "benchmark_archive", "layout": "full",
                "columns": [
                    {"field": "prompt_tokens", "label": "Prompt tokens", "format": "number"}, {"field": "prefill_tps", "label": "Prefill tok/s", "format": "number"},
                    {"field": "decode_tps", "label": "Decode tok/s", "format": "number"}, {"field": "ttft_s", "label": "首 chunk 秒", "format": "number"},
                    {"field": "swap_peak_gib", "label": "峰值 Swap GiB", "format": "number"},
                ],
            }],
            "sources": [
                {"id": "benchmark_archive", "label": "本地 benchmark 归档的已复核快照", "path": "provenance/benchmark_snapshot.sql"},
                {"id": "frontend_archive", "label": "前端 Agent 归档的已复核快照", "path": "provenance/frontend_snapshot.sql"},
            ],
            "blocks": [
                {"id": "title", "type": "markdown", "body": "# Mac Studio 本地 DeepSeek V4 Flash Q8 评测"},
                {"id": "executive", "type": "markdown", "body": "## Executive Summary\n\nQ8 可完整驻留，真实 Agent Decode 约 21 tok/s；355,325 tokens 冷输入成功，393,216 目标档失败。五项 Coding Agent 最终 5/5。长上下文主要受 Prefill、TTFT 与 Swap 限制。"},
                {"id": "metrics", "type": "metric-strip", "cardIds": ["boundary_card", "agent_card", "energy_card", "cost_card"]},
                *[{"id": f"chart_{c[0]}", "type": "chart", "chartId": c[0], "layout": "full"} for c in charts_def],
                {"id": "detail", "type": "table", "tableId": "context_table", "layout": "full"},
                {"id": "next", "type": "markdown", "body": "## 视频重点\n\n展示 365K 工程配置、三项前端成品、Coding Agent 5/5、功耗与 API 成本。"},
            ],
        },
        "snapshot": {
            "version": 1, "generatedAt": generated, "status": "ready",
            "datasets": {
                "summary": summary,
                "context": [{**r, "prompt_k": round(r["prompt_tokens"] / 1024, 3)} for r in CONTEXT],
                "boundary": [{"label": "明确成功下界", "tokens": 355325}, {"label": "失败目标档", "tokens": 393216}],
                "frontend_scores": [{"project": r["project"], "series": series, "score": r[field]} for r in FRONTEND for series, field in [("本地 Q8/high", "local_score"), ("云端 Flash/max", "cloud_score")]],
                "costs": COSTS,
            },
        },
        "sources": [
            {"id": "benchmark_archive", "query": {"engine": "snapshot", "description": "Reviewed benchmark JSONL and scorecards.", "tables_used": ["context", "boundary", "agent"]}},
            {"id": "frontend_archive", "query": {"engine": "snapshot", "description": "Reviewed frontend run summaries, screenshots, logs, and cost note.", "tables_used": ["frontend", "costs"]}},
        ],
        "package_info": {"root": "deepseek-v4-evaluation-20260821", "manifestPath": "artifact.json", "snapshotPath": "artifact.json"},
    }


def main() -> None:
    setup()
    save_csv("context-performance.csv", CONTEXT)
    save_csv("frontend-comparison.csv", FRONTEND)
    save_csv("frontend-blind-review.csv", BLIND_DETAIL)
    save_csv("coding-agent.csv", AGENT)
    save_csv("costs.csv", COSTS)
    charts()
    (OUT / "report" / "report_cn.md").write_text(report_markdown(), encoding="utf-8")
    (OUT / "report" / "video_notes.md").write_text(video_notes(), encoding="utf-8")
    (OUT / "report" / "blind_review_cn.md").write_text(blind_review(), encoding="utf-8")
    (OUT / "report" / "chart_map.md").write_text("""# 图表映射\n\n- 01：上下文对 Decode，来源为三次续跑的 `depth_decode` 成功记录。\n- 02：同一批记录的 Prefill。\n- 03：同一批记录的峰值 Swap。\n- 04：352K 冷输入成功实际值与 384K 失败目标。\n- 05：桌面/手机截图 A/B 复核。\n- 06：深圳电费、本地 token 的 API 价格折算估值、云端实际扣费。\n""", encoding="utf-8")
    (OUT / "artifact.json").write_text(json.dumps(artifact(), ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
