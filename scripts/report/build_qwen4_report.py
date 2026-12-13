#!/usr/bin/env python3
"""Build the source-backed Qwen4 report only after seven independent reviews.

Run with the real evaluation venv path, without resolving its Python symlink:
  .venv-qwen4/bin/python scripts/report/build_qwen4_report.py

This is an offline, one-shot artifact builder. It never starts a model or a
browser, changes a submission, reads personal configuration, or publishes.
"""

from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import hashlib
import html
import json
import math
import statistics
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlsplit

REPO = Path(__file__).resolve().parents[2]
RUN = REPO / "runs/qwen4-m5pro-20261208"
PROJECTS = (
    "01-threejs-ocean", "02-product-landing", "04-one-take-worlds",
    "05-mechanical-life-museum", "06-digital-life-lab", "07-droplet-city",
    "08-dreaming-planet",
)
MODES = ("ar", "mtp", "dflash")
MODE_NAMES = {"ar": "AR", "mtp": "官方 MTP 头", "dflash": "DFlash2"}
GRID_NAMES = {
    "primary_11": "11 点主网格", "historical_7": "沿用此前 7 点网格",
    "dense_every_32k": "每 32K 一点（32 点）",
}
REQUIRED_NATIVE = (
    "project", "label", "agent_wall_seconds", "api_requests", "input_tokens",
    "cached_tokens", "output_tokens", "thinking_tokens", "native_prefill_tok_s",
    "native_decode_tok_s", "request_decode_tok_s", "agent_dc_average_w",
    "agent_energy_wh", "gpu_in_use_peak_gib", "build_passed",
    "native_isolation_passed", "acceptance_status", "observations", "interactions",
    "desktop_image", "mobile_image",
)


def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Required JSON is unavailable or incomplete: {path.name}") from exc


def csv_rows(path: Path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def number(value):
    if value is None or value == "":
        return None
    try:
        result = float(value)
    except (ValueError, TypeError):
        return None
    return result if math.isfinite(result) else None


def numeric(row, key):
    value = number(row.get(key))
    if value is None:
        raise ValueError(f"Missing finite {key} in {row.get('project', row.get('case_id', row.get('arm', 'row')))}")
    return value


def fmt(value, places=1):
    value = number(value)
    return "—" if value is None else f"{value:,.{places}f}"


def h(value):
    return html.escape(str(value), quote=True)


def truth(value):
    return value is True or str(value).lower() == "true"


def safe_url(value):
    value = str(value)
    parsed = urlsplit(value)
    private_query = {"token", "access_token", "api_key", "apikey", "key", "signature", "x-amz-signature"}
    if parsed.scheme not in ("https", "http") or parsed.username or parsed.password:
        raise ValueError("Source links must be public HTTP(S) URLs")
    if any(key.lower() in private_query for key, _ in parse_qsl(parsed.query)):
        raise ValueError("An access-bearing source URL cannot be published")
    return value


def source_link(title, url):
    return f'<a href="{h(safe_url(url))}" rel="noreferrer">{h(title)}</a>'


def table(headers, rows):
    return '<div class="table-wrap"><table><thead><tr>' + "".join(
        f"<th>{h(cell)}</th>" for cell in headers
    ) + "</tr></thead><tbody>" + "".join(
        "<tr>" + "".join(f"<td>{h(cell)}</td>" for cell in row) + "</tr>"
        for row in rows
    ) + "</tbody></table></div>"


def paragraphs(values):
    return "".join(f"<p>{h(value)}</p>" for value in values)


def list_html(values):
    return "<ul>" + "".join(
        f"<li>{h(value) if not isinstance(value, (dict, list)) else nested(value)}</li>"
        for value in values
    ) + "</ul>"


def nested(value):
    if isinstance(value, dict):
        return "<dl>" + "".join(
            f"<dt>{h(key)}</dt><dd>{nested(item)}</dd>" for key, item in value.items()
        ) + "</dl>"
    if isinstance(value, list):
        return list_html(value)
    return h(value)


def artifact_image(root: Path, value):
    if not value:
        return None
    relative = Path(str(value))
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Screenshot paths must remain inside the artifact directory")
    image = (root / relative).resolve()
    if not image.is_relative_to(root.resolve()) or not image.is_file():
        raise ValueError(f"Missing independent screenshot: {relative}")
    return relative.as_posix()


def reviewed_native(root: Path):
    raw = read_json(root / "数据与复现/原生前端汇总.json")
    rows = raw.get("projects") if isinstance(raw, dict) else raw
    if not isinstance(rows, list) or len(rows) != 7:
        raise ValueError("Seven completed native cases with independent reviews are required; report was not generated")
    if {row.get("project") for row in rows} != set(PROJECTS):
        raise ValueError("Native project IDs do not match the seven frozen tasks")
    rows = sorted(rows, key=lambda row: PROJECTS.index(row["project"]))
    for row in rows:
        missing = set(REQUIRED_NATIVE) - row.keys()
        if missing:
            raise ValueError(f"Missing native fields for {row['project']}: {sorted(missing)}")
        reviewed = row.get("independent_review_completed") is True
        if not reviewed and row.get("review_path"):
            review = (root / str(row["review_path"])).resolve()
            reviewed = review.is_relative_to(REPO) and review.is_file()
        if not reviewed:
            raise ValueError(f"Independent review is still pending: {row['project']}")
        if row["acceptance_status"] not in ("完整", "部分", "失败"):
            raise ValueError(f"Unresolved acceptance status: {row['project']}")
        if not isinstance(row["observations"], list) or not row["observations"]:
            raise ValueError(f"Independent observations are required: {row['project']}")
        if not isinstance(row["interactions"], list):
            raise TypeError(f"Interaction review must be a list: {row['project']}")
        for key in ("build_passed", "native_isolation_passed"):
            if not isinstance(row[key], bool):
                raise TypeError(f"Native boolean must be explicit: {key}")
        for key in ("agent_wall_seconds", "api_requests", "input_tokens", "cached_tokens", "output_tokens", "thinking_tokens", "agent_dc_average_w", "agent_energy_wh"):
            if numeric(row, key) < 0:
                raise ValueError(f"Negative native metric: {key}")
        row["desktop_image"] = artifact_image(root, row["desktop_image"])
        row["mobile_image"] = artifact_image(root, row["mobile_image"])
        if row["build_passed"] and (not row["desktop_image"] or not row["mobile_image"]):
            raise ValueError(f"Built case needs both independent viewports: {row['project']}")
        if row["acceptance_status"] == "完整" and not (row["build_passed"] and row["native_isolation_passed"]):
            raise ValueError(f"Full acceptance contradicts build/isolation evidence: {row['project']}")
        if not row["build_passed"] and row["acceptance_status"] != "失败":
            raise ValueError(f"A failed build must be reported as failed: {row['project']}")
    return rows


def group_rows(rows, key, expected):
    groups = collections.defaultdict(list)
    for row in rows:
        groups[row[key]].append(row)
    if any(len(group) != expected for group in groups.values()):
        raise ValueError(f"Each {key} group must have exactly {expected} repetitions")
    return groups


def med(rows, key):
    return statistics.median(numeric(row, key) for row in rows)


def setup_plotting():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    chinese = False
    for family in ("PingFang SC", "Heiti SC", "Arial Unicode MS", "Noto Sans CJK SC"):
        try:
            found = font_manager.findfont(family, fallback_to_default=False)
        except ValueError:
            continue
        if Path(found).is_file():
            plt.rcParams["font.family"] = family
            chinese = True
            break
    plt.rcParams.update({"axes.unicode_minus": False, "font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 180})
    return plt, chinese


def draw_charts(root, contexts, speculative, native):
    plt, chinese = setup_plotting()
    chart_dir = root / "图表"
    chart_dir.mkdir(parents=True, exist_ok=True)
    groups = group_rows(contexts, "target_tokens", 3)
    points = sorted(groups, key=int)
    xs = [int(point) / 1024 for point in points]

    def label(zh, en):
        return zh if chinese else en

    def interval(ax, key, color):
        values = [[numeric(row, key) for row in groups[point]] for point in points]
        center = [statistics.median(value) for value in values]
        ax.plot(xs, center, marker="o", color=color, linewidth=2)
        ax.fill_between(xs, [min(value) for value in values], [max(value) for value in values], color=color, alpha=.16)
        ax.set_xticks([8, 32, 64, 128, 192, 256])
        ax.set_xlim(0, 268)
        ax.set_ylim(0, max(max(v) for v in values) * 1.1)
        ax.grid(alpha=.2)
        ax.set_xlabel(label("输入 checkpoint（K tokens）", "Input checkpoint (K tokens)"))

    fig, axes = plt.subplots(1, 3, figsize=(13.6, 4.2), constrained_layout=True)
    for ax, key, title, unit, color in zip(axes,
        ("prefill_tok_s", "decode_tok_s", "ttft_seconds"),
        ("预填", "解码", "后端首字延迟"),
        ("tokens/s", "tokens/s", "s"), ("#2563a6", "#008575", "#ad5b15")):
        interval(ax, key, color)
        ax.set_ylabel(unit)
        ax.set_title(label(title, {"预填":"Prefill", "解码":"Decode", "后端首字延迟":"Backend TTFT"}[title]))
    fig.suptitle(label("Splash：每点 3 次中位数与 min–max 范围（非置信区间）", "Splash: median and min-max of 3 runs (not a confidence interval)"))
    fig.savefig(chart_dir / "长上下文速度与首字延迟.png")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4), constrained_layout=True)
    interval(axes[0], "average_system_power_w", "#9b4d0f")
    axes[0].set_title(label("整次请求平均 DC 输入功耗", "Mean DC input power per request"))
    axes[0].set_ylabel("W")
    memory = [max(numeric(row, "gpu_in_use_peak_gib") for row in groups[point]) for point in points]
    axes[1].plot(xs, memory, marker="o", linewidth=2, color="#7751a8", label=label("有保留缓存的顺序 sweep", "Ordered sweep with retained caches"))
    fresh = read_json(root / "数据与复现/256K新服务补测.json")
    if not truth(fresh.get("valid")):
        raise ValueError("Fresh256K follow-up evidence is not valid")
    peak = numeric(fresh["resources"], "gpu_in_use_peak_gib")
    axes[1].scatter([256], [peak], marker="D", s=60, facecolor="white", edgecolor="#008575", label=label("新服务 + 36G 预算补测", "Fresh server + 36G budget"), zorder=4)
    axes[1].set_xticks([8, 32, 64, 128, 192, 256]); axes[1].set_xlim(0, 268); axes[1].set_ylim(0, max(memory)*1.1)
    axes[1].set_xlabel(label("输入 checkpoint（K tokens）", "Input checkpoint (K tokens)"))
    axes[1].set_ylabel("GiB"); axes[1].grid(alpha=.2); axes[1].legend(fontsize=8)
    axes[1].set_title(label("GPU 驱动 in-use 采样峰值（5 秒采样）", "GPU driver in-use sampled peak (5s cadence)"))
    fig.suptitle(label("DC 传感器非墙插；统一内存包括缓存，非模型独占 VRAM", "DC sensor is not wall power; unified memory includes caches"))
    fig.savefig(chart_dir / "功耗与统一内存.png"); plt.close(fig)

    spec_groups = group_rows(speculative, "mode", 3)
    if set(spec_groups) != set(MODES):
        raise ValueError("Speculative comparison must have AR, MTP and DFlash")
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.4), constrained_layout=True)
    colors = ["#64748b", "#c17423", "#008575"]
    labels = ["AR", "MTP d≤3", "DFlash2"]
    for ax, key, scale, unit in ((axes[0], "decode_tok_s", 1, "tokens/s"), (axes[1], "system_energy_j", 1/3600, "Wh")):
        centers = [med(spec_groups[mode], key) * scale for mode in MODES]
        ax.bar(labels, centers, color=colors, alpha=.82, width=.62)
        for index, mode in enumerate(MODES):
            values = [numeric(row, key) * scale for row in spec_groups[mode]]
            ax.scatter([index-.08, index, index+.08], values, color="#17202a", s=13, zorder=3)
            ax.text(index, max(values)*1.035, fmt(centers[index], 2 if scale != 1 else 1), ha="center", va="bottom")
        ax.set_ylim(0, max(centers)*1.2); ax.set_ylabel(unit); ax.grid(axis="y", alpha=.2); ax.set_axisbelow(True)
    axes[0].set_title(label("32K 解码速度（点为各次实测）", "32K decode (dots are individual runs)"))
    axes[1].set_title(label("ROW128 整次请求 DC 能量", "DC energy per ROW128 request"))
    fig.suptitle(label("oMLX 同后端官方采样：各模式自然输出长度不同", "oMLX same-backend official sampling: output lengths differ by mode"))
    fig.savefig(chart_dir / "32K投机采样比较.png"); plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(14.2, 4.8), constrained_layout=True)
    labels = [row["label"] if chinese else row["project"].split("-", 1)[1].replace("-", " ") for row in native]
    for ax, key, divisor, unit, title, color in (
        (axes[0], "agent_wall_seconds", 60, "min", label("真实生成阶段总耗时", "Full native agent time"), "#2563a6"),
        (axes[1], "agent_dc_average_w", 1, "W", label("生成阶段平均 DC 输入", "Mean DC input during generation"), "#ad5b15"),
        (axes[2], "agent_energy_wh", 1, "Wh", label("生成阶段 DC 能量", "DC energy during generation"), "#008575"),
    ):
        values = [numeric(row, key) / divisor for row in native]
        ax.barh(labels, values, color=color, alpha=.86)
        for index, value in enumerate(values):
            ax.text(value, index, " " + fmt(value), va="center", fontsize=9)
        ax.invert_yaxis(); ax.set_xlim(0, max(values)*1.2 if max(values) else 1); ax.set_xlabel(unit); ax.set_title(title)
        ax.grid(axis="x", alpha=.2); ax.set_axisbelow(True)
    fig.suptitle(label("七题原生 Claude Code：含思考、工具执行与模型自行审图；本图不含独立补验收", "Seven native Claude Code tasks: thinking, tools and self-review; independent acceptance excluded"))
    fig.savefig(chart_dir / "七题真实交付耗时与功耗.png"); plt.close(fig)
    return ["长上下文速度与首字延迟.png", "功耗与统一内存.png", "32K投机采样比较.png", "七题真实交付耗时与功耗.png"]


def figure(name, caption):
    return f'<figure><a href="图表/{quote(name)}"><img src="图表/{quote(name)}" alt="{h(caption)}"></a><figcaption>{h(caption)}</figcaption></figure>'


def research_html(research):
    parts = []
    for section in research.get("sections", []):
        parts.append(f'<h3>{h(section.get("title", "版本变化"))}</h3>')
        parts.append(paragraphs(section.get("paragraphs", [])))
        links = [source_link(source.get("title", source["url"]), source["url"]) for source in section.get("sources", []) if source.get("url")]
        if links:
            parts.append('<p class="sources">来源：' + " · ".join(links) + "</p>")
    for topic in sorted(research.get("topics", []), key=lambda value: value.get("rank", 99)):
        parts.append(f'<article class="topic"><h3>{h(topic.get("rank", ""))}. {h(topic.get("title", "选题"))}</h3>')
        for key, title in (("hook", "开头"), ("thesis", "主论点")):
            if topic.get(key):
                parts.append(f"<p><strong>{title}：</strong>{h(topic[key])}</p>")
        for key, title in (("evidence", "可用证据/画面"), ("limits", "边界")):
            if topic.get(key):
                parts.append(f"<p><strong>{title}</strong></p>" + list_html(topic[key]))
        if topic.get("segments"):
            parts.append(table(("时间", "段落", "内容"), [(item.get("time", ""), item.get("title", ""), item.get("content", "")) for item in topic["segments"]]))
        parts.append("</article>")
    recommendation = research.get("recommended_main_film")
    if recommendation:
        parts.append("<h3>主片录制方案</h3>")
        parts.append(f'<p><strong>{h(recommendation["title"])}</strong></p>')
        parts.append(paragraphs([recommendation["reason"], recommendation["opening"]]))
        parts.append(table(("时间", "段落", "内容"), [(item.get("time", ""), item.get("title", ""), item.get("content", "")) for item in recommendation["structure"]]))
        parts.append('<p><strong>封面候选</strong></p>' + list_html(recommendation["thumbnail_candidates"]))
        parts.append('<p><strong>录制边界</strong></p>' + list_html(recommendation["recording_notes"]))
    if not parts:
        raise ValueError("Research/video sections are present but contain no usable sections or topics")
    return "".join(parts)


def followup_html(root):
    """Rebuild from published, manually reviewed rows. Never replay private runs."""
    data = root / "数据与复现"
    requests = csv_rows(data / "量化与游戏逐请求.csv")
    if (len(requests),sum(x["confirmed"]=="1" for x in requests),sum(x["post_result_notification"]=="1" for x in requests)) != (1758,1725,75):
        raise ValueError("Check per-request evidence and published totals")
    phase = read_json(data / "第二阶段补测.json")
    cache = read_json(data / "真实请求缓存观测.json")
    tail = read_json(data / "长上下文384K至1M补测.json")["cases"]
    if (
        len(tail) != 4
        or not all(
            x["valid"]
            and x["output_integrity"]
            and x["task_valid"]
            and not x["cached_tokens"]
            for x in tail
        )
        or tail[-1]["prompt_tokens"] != 1046527
        or cache["new_requests_sent"] != 0
    ):
        raise ValueError("Cold tail or historical cache cohort changed")
    last = tail[-1]
    note = f"1M 冷启动单次实测，输入 {last['prompt_tokens']:,} tokens，首字 {last['ttft_seconds']:.1f} 秒，生成 {last['decode_tok_s']:.1f} tok/s。缓存观测来自另一批历史请求。"
    parts = [
        '<section id="phase2-increment"><h2>长窗口补测与真实请求缓存</h2><p>384K 至 1M 各一次，Splash 内存预算 36G。下表均为冷启动，与前面的三重复曲线分列。</p>',
        table(
            ["输入 tokens", "预填充 tok/s", "首字 s", "生成 tok/s"],
            [
                [
                    f"{x['prompt_tokens']:,}",
                    fmt(x["prefill_tok_s"]),
                    fmt(x["ttft_seconds"]),
                    fmt(x["decode_tok_s"]),
                ]
                for x in tail
            ],
        ),
    ]
    obs = cache["primary_cohort"]["cache_reused"]
    parts.append(
        f"""<p>另有 {obs["requests"]} 条历史 Agent 缓存复用请求，命中率中位数 {obs["median_cache_hit_fraction"]:.1%}，按输入加权 {obs["token_weighted_cache_hit_fraction"]:.1%}。{obs["ttft_samples"]} 条有首个可见流式输出，TTFT 中位 {obs["ttft_median_seconds"]:.2f} 秒，P90 {obs["ttft_p90_seconds"]:.2f} 秒。最长输入 {obs["prompt_tokens_max"]:,} tokens。包含思考及工具调用，不能据此计算 1M 热缓存加速或多针召回。</p>"""
    )
    specs = []
    if [x["context_tokens"] for x in phase["speculative"]] != [65536, 98304]:
        raise ValueError("Missing 64K or 96K evidence")
    for x in phase["speculative"]:
        arms = {a["mode"]: a for a in x["arms"]}
        ordered = [arms[k] for k in ("ar", "mtp", "dflash")]
        specs.append(
            [
                str(x["context_tokens"] // 1024) + "K",
                *[fmt(a["decode_tok_s"], 2) for a in ordered],
                f"{(ordered[2]['decode_tok_s'] / ordered[1]['decode_tok_s'] - 1):+.1%}",
                " / ".join(fmt(a["mlx_peak_memory_gib"], 2) for a in ordered),
                f"{x['greedy_tokens']:,} tokens 一致"
                if x["greedy_parity"]
                else "未通过",
            ]
        )
    parts.extend(
        [
            "<h3>oMLX 0.8.6rc1 · 长窗口投机</h3><p>正式采样每组一次，T=1。贪心一致性另按 T=0 核验。128K 原尝试在预填充发生 Metal OOM，未继续，不能推断整机容量上限。</p>",
            table(
                [
                    "窗口",
                    "AR tok/s",
                    "MTP tok/s",
                    "DFlash2 tok/s",
                    "相对 MTP",
                    "MLX 峰值 GiB（按列顺序）",
                    "贪心",
                ],
                specs,
            ),
        ]
    )
    dream = phase["low_thinking"]["independent_acceptance"]
    old = dream["baseline"]
    low = dream["metrics"]
    parts.extend(
        [
            "<h3>梦境星球 · 同题降低思考强度</h3>",
            table(
                ["思考", "输出", "思考占比", "分钟", "Wh", "验收"],
                [
                    [
                        "max / xhigh",
                        old["output_tokens"],
                        f"{old['thinking_tokens'] / old['output_tokens']:.1%}",
                        fmt(old["agent_wall_seconds"] / 60, 2),
                        fmt(old["agent_energy_wh"], 2),
                        "部分",
                    ],
                    [
                        "low",
                        low["output_tokens"],
                        f"{low['thinking_percent']:.1f}%",
                        fmt(low["wall_seconds"] / 60, 2),
                        fmt(low["energy_wh"], 2),
                        dream["status"],
                    ],
                ],
            ),
            list_html(dream["observations"]),
            "</section>",
        ]
    )
    pair = read_json(root / "海洋火车Low补测/对照汇总.json")
    q8 = read_json(root / "海洋Q8对照/对照汇总.json")
    if len(pair["projects"]) != 2 or not q8["all_request_metrics_aligned"]:
        raise ValueError("Missing low or Q8 evidence")
    rows = []

    def perf(label, m):
        return [
            label,
            fmt(m["native_prefill_tok_s"], 2),
            fmt(m["native_decode_tok_s"], 2),
            m["output_tokens"],
            f"{m['thinking_tokens'] / m['output_tokens']:.1%}",
            fmt(m["agent_wall_seconds"], 1),
            fmt(m["agent_energy_wh"], 3),
        ]

    for x in pair["projects"]:
        rows.extend(
            [
                perf(x["label"] + " · 首轮", x["baseline"]),
                perf(x["label"] + " · low", x["new"]),
            ]
        )
    headers = ["任务", "预填充 tok/s", "生成 tok/s", "输出", "思考占比", "秒", "Wh"]
    parts.extend(
        [
            '<section id="low-ocean-train-20261212"><h2>海洋与火车 low 补测</h2><p>Unsloth 混合 Q4 + 8bit Engram。与首轮同时改变了权重、输出策略和思考档位。海洋独立 HTML 可用，默认入口未接入。火车原型在双端可滚动通过五幕。</p>',
            table(headers, rows),
            '<p><a href="海洋火车Low补测/对照报告.md">完整对照与效果图</a></p></section>',
            '<section id="q8-ocean-20261212"><h2>完整 Q8 海洋</h2>',
            table(
                headers, [perf(k, q8["metrics"][k]) for k in ["mixed_q4", "full_q8"]]
            ),
            '<p>Q8 的白斑、多边形和低角度条带仍明显，手机拖动触发 pointercancel。两组的存储位置和 Engram 分组有差别。<a href="海洋Q8对照/对照页面.html">截图对照</a> · <a href="海洋Q8对照/对照报告.md">完整报告与成品</a></p></section>',
        ]
    )
    study = read_json(data / "量化草稿与整卷复核.json")
    q, a, P, g, follow = (
        study[k] for k in ("frontends", "aime", "putnam", "game", "game_followup")
    )
    if (
        not g
        or not follow
        or len({(x["project"], x["model"], x["draft"]) for x in q}) != 10
        or len(q) != 10
        or any(
            len(rows) != 4 or len({x["effort"] for x in rows}) != 4 for rows in (a, P)
        )
        or not (data / "Putnam逐题复核.md").is_file()
    ):
        raise ValueError("Incomplete matrix or paper evidence")
    models = dict(
        unsloth="Unsloth", oq4e="oQ4e", done="Donedynamics", standard="MLX 普通版"
    )
    weights = lambda x: (
        models[x["model"]] + " / " + ("RadixArk" if x["draft"] == "radix" else "Inco")
    )
    project = lambda x: "海洋" if x["project"].startswith("01") else "火车"
    rows = []
    for x in q:
        rows.append(
            [
                weights(x),
                project(x),
                f"{x['prefill_tok_s']:,.1f}",
                f"{x['decode_tok_s']:.1f}",
                f"{x['output_tokens']:,}",
                f"{x['minutes']:.2f}",
                f"{x['wh']:.2f}",
                x["rating"] + (" · 续接" if x["resumed"] else ""),
                x["unverified"],
            ]
        )
    parts += [
        "<!-- dec13 begin -->",
        '<section id="dec13"><h2>12 月 13 日复核 · 四种量化与两种草稿</h2><p>固定 Splash 1.7.8、最高思考与 RadixArk DFlash2，四种主模型各做海洋和火车。选出 Unsloth 后，复用原有两题，只追加 Inco 两题。下表的十份作品独立于七题首轮。输入速度只计新读入的内容。整机输入能耗按 macmon 的 dc_in_power 积分。</p>',
        table(
            [
                "量化 / 草稿",
                "题目",
                "输入 tok/s",
                "生成 tok/s",
                "已计输出",
                "分钟",
                "Wh",
                "双端交付",
                "计数缺失请求",
            ],
            rows,
        ),
        "<p>速度只计可核实请求。续接题合并已记录的活动区间。oQ4e 火车受中断影响，不能参加计时排名。Unsloth 的 RadixArk 火车已扣除约 5,179 秒的交卷后空等。普通版海洋与火车各自出现单次超过 100 万思考 token 的请求，不能把这组平均速度当作正常表现。<a href='数据与复现/量化与游戏逐请求.csv'>下载 1,758 条逐请求记录</a>，其中 33 条计数不完整，75 条已标记为交卷后通知。</p>",
        "<p>同一份 Unsloth 权重，换 Inco 后海洋耗时从 10.62 分钟增到 26.79 分钟，火车从 43.01 分钟降到 19.26 分钟。两题合计用时减少约 14%，但生成内容和长度不同，各跑一次不足以断言哪份草稿一定更快。</p>",
        "<details><summary>展开桌面和手机逐题验收记录</summary>"
        + "".join(
            "<p><b>"
            + h(weights(x))
            + " · "
            + project(x)
            + "</b>　"
            + h(x["review"])
            + "</p>"
            for x in q
        )
        + "</details>",
    ]
    if g:
        parts.extend(
            [
                "<h3>独立追加 · 后室恐怖游戏</h3><p>Unsloth + Inco，单句需求，独立新项目。"
                + h(g["review"])
                + "</p>",
                table(
                    ["预填充 tok/s", "生成 tok/s", "输出", "分钟", "Wh", "完成度"],
                    [
                        [
                            f"{g['prefill_tok_s']:,.1f}",
                            f"{g['decode_tok_s']:.1f}",
                            f"{g['output_tokens']:,}",
                            f"{g['seconds'] / 60:.2f}",
                            f"{g['wh']:.2f}",
                            g["rating"],
                        ]
                    ],
                ),
            ]
        )
    parts += [
        "<h3>《坠层》原会话续改</h3><p>" + h(follow["review"]) + "</p>",
        table(
            ["预填充 tok/s", "生成 tok/s", "输出", "分钟", "Wh", "完成度"],
            [
                [
                    f"{follow['prefill_tok_s']:,.1f}",
                    f"{follow['decode_tok_s']:.1f}",
                    f"{follow['output_tokens']:,}",
                    f"{follow['seconds'] / 60:.2f}",
                    f"{follow['wh']:.2f}",
                    follow["rating"],
                ]
            ],
        ),
    ]
    parts += [
        "<h3>四档思考 · 整张试卷一次提交</h3><p>Unsloth + RadixArk，同一张卷的四个会话独立，工具关闭。关闭档客户端标为 high，实际服务端设为 none，独立思考用量为零。关闭思考仍会在正文中写推导。AIME II 以最终整数计分，未采集整卷能耗。每档只测一卷，不能据此确认训练数据收录情况。</p>"
    ]
    test = []
    for name, xx in [("2026 AIME II", a), ("2026 Putnam", P)]:
        for x in xx:
            test.append(
                [
                    name,
                    x["effort"],
                    f"{x['prefill_tok_s']:,.0f}",
                    f"{x['decode_tok_s']:.1f}",
                    f"{x['output_tokens']:,}",
                    f"{x['reasoning_tokens']:,}",
                    f"{x['seconds'] / 60:.2f}",
                    f"{x['wh']:.2f}" if "wh" in x else "—",
                    str(x["correct"]) + "/15"
                    if "correct" in x
                    else str(x["complete"]) + "/12",
                ]
            )
    parts += [
        table(
            [
                "试卷",
                "后端",
                "输入 tok/s",
                "生成 tok/s",
                "总输出",
                "思考",
                "分钟",
                "Wh",
                "答对或证明完整",
            ],
            test,
        )
    ]
    if P:
        parts += [
            '<p>Putnam 按证明完整性逐题复核。只给出正确结果、论证缺步的题不计入完整数。以 high 的 A1 为例，声称构造了 6j + 3，实际相减只有 6j。<a href="数据与复现/Putnam逐题复核.md">逐题复核记录</a> · <a href="https://kskedlaya.org/putnam-archive/2026.pdf">原卷</a> · <a href="https://kskedlaya.org/putnam-archive/2026s.pdf">公开解答</a>。</p>'
        ]
    parts += [
        '<p><a href="数据与复现/量化草稿与整卷复核.json">逐题数据与本地运行编号</a>。上述评测使用标准版 Splash。日用 Songe 的 Burst 和 Draft Ahead 数据另计，未计入这里的提速。</p></section><!-- dec13 end -->'
    ]
    data = read_json(root / "数据与复现/办公四题复核.json")
    if len(data["cases"]) != 4 or any(not x["grade"] for x in data["cases"]):
        raise ValueError("Four manual reviews required")
    content = data
    escape = html.escape
    block = [
        "<!-- office-mac begin -->",
        '<section id="office-mac"><h2>四件真实工作，哪些可以直接交付？</h2>',
        "<p>" + escape(content["runtime"]) + "。" + escape(content["method"]) + "</p>",
    ]
    block.append(
        '<div class="table-wrap"><table><thead><tr>'
        + "".join(
            "<th>" + v + "</th>"
            for v in [
                "任务",
                "预填充 tok/s",
                "生成 tok/s",
                "实际读入",
                "输出",
                "用时",
                "整机 Wh",
                "人工评价",
            ]
        )
        + "</tr></thead><tbody>"
    )
    for x in data["cases"]:
        r = [
            x["label"],
            f"{x['prefill_tok_s']:,.1f}",
            f"{x['decode_tok_s']:.1f}",
            f"{x['input_tokens']:,}",
            f"{x['output_tokens']:,}",
            f"{x['client_seconds'] / 60:.2f} 分",
            f"{x['dc_in_wh']:.2f}",
            x["grade"],
        ]
        block.append(
            "<tr>" + "".join("<td>" + escape(v) + "</td>" for v in r) + "</tr>"
        )
    block.append("</tbody></table></div>")
    for x in data["cases"]:
        block.append(
            "<h3>"
            + escape(x["label"] + "　·　" + x["answer"])
            + "</h3><p>"
            + escape(x["detail"])
            + "</p>"
        )
    block.append(
        '<p><a href="数据与复现/办公四题复核.json">四题脱敏指标与复核记录</a>。独立的邮件接口试跑只验证数据读取，未计入桌面操作成绩。</p></section><!-- office-mac end -->'
    )
    return note, "".join(parts + block)


def build_html(
    root,
    contexts,
    speculative,
    native,
    cap,
    natural,
    greedy,
    sources,
    profile,
    research,
):
    context_groups = group_rows(contexts, "target_tokens", 3)
    spec_groups = group_rows(speculative, "mode", 3)
    context_points = sorted(context_groups, key=int)
    first, last = context_groups[context_points[0]], context_groups[context_points[-1]]
    decode_drop = (1 - med(last, "decode_tok_s") / med(first, "decode_tok_s")) * 100
    dflash_gain = (med(spec_groups["dflash"], "decode_tok_s") / med(spec_groups["mtp"], "decode_tok_s") - 1) * 100
    acceptance = collections.Counter(row["acceptance_status"] for row in native)
    total_minutes = sum(numeric(row, "agent_wall_seconds") for row in native) / 60
    total_wh = sum(numeric(row, "agent_energy_wh") for row in native)
    note, supplements = followup_html(root)
    pieces = [f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Qwen4 本机评测</title><style>
:root{{color-scheme:light;--ink:#18232c;--muted:#52616e;--line:#d6e0e6;--blue:#174f78;--paper:#fff;--soft:#eef4f7}}*{{box-sizing:border-box}}body{{margin:0;background:#e9eff2;color:var(--ink);font:16px/1.72 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}}main{{max-width:1180px;margin:32px auto;background:var(--paper);padding:36px 42px 56px;border-radius:14px;box-shadow:0 8px 40px #16324b0a}}h1{{font-size:36px;line-height:1.2;margin:0 0 10px}}h2{{font-size:25px;margin-top:44px;padding-top:14px;border-top:1px solid var(--line)}}h3{{font-size:20px;margin:24px 0 8px}}p{{margin:12px 0}}a{{color:var(--blue)}}.subtitle,.note,figcaption,.sources{{color:var(--muted)}}.note{{padding:12px 16px;border-left:3px solid #7b9bac;background:var(--soft)}}.lead{{font-size:19px}}.facts{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:24px 0}}.fact{{background:var(--soft);padding:16px;border-radius:9px}}.fact strong{{display:block;font-size:26px;line-height:1.2;color:var(--blue)}}.fact span{{font-size:13px;color:var(--muted)}}.table-wrap{{overflow:auto;margin:18px 0}}table{{border-collapse:collapse;width:100%;font-size:14px}}th,td{{text-align:left;padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top}}th{{background:var(--soft);white-space:nowrap}}td{{font-variant-numeric:tabular-nums}}figure{{margin:24px 0}}figure img{{width:100%;height:auto;border:1px solid var(--line)}}figcaption{{font-size:13px;line-height:1.55;margin-top:7px}}.gallery{{display:grid;grid-template-columns:minmax(0,1fr) 220px;gap:16px;align-items:start}}.gallery img{{display:block;max-width:100%;height:auto;border:1px solid var(--line)}}.topic{{padding:6px 20px 18px;margin:18px 0;border:1px solid var(--line);border-radius:10px}}code{{font:13px/1.5 ui-monospace,SFMono-Regular,monospace;background:var(--soft);padding:2px 5px;overflow-wrap:anywhere}}dl{{display:grid;grid-template-columns:minmax(110px,190px) 1fr;gap:8px 15px}}dt{{font-weight:600}}dd{{margin:0}}li{{margin:5px 0}}footer{{margin-top:38px;padding-top:20px;border-top:1px solid var(--line)}}@media(max-width:700px){{main{{margin:0;padding:24px 18px;border-radius:0}}h1{{font-size:29px}}.facts{{grid-template-columns:repeat(2,1fr)}}.gallery{{grid-template-columns:1fr}}.gallery .mobile{{max-width:280px}}dl{{grid-template-columns:1fr}}h2{{font-size:23px}}}}
</style><main><header><h1>Qwen4 本机评测</h1><p class="subtitle">Mac mini · M5 Pro（20 核 GPU）· 64 GiB · 原生 Claude Code 七题独立验收</p></header>
<p class="lead">长上下文的解码速度保持稳定，但首字等待随输入增长；七题真实交付还包括思考、工具与视觉自查，不能由重复文本码率直接推算。</p>
<div class="facts"><div class="fact"><strong>{fmt(med(last, 'decode_tok_s'))}</strong><span>256K 解码 token/s，中位数 n=3</span></div><div class="fact"><strong>{fmt(med(last, 'ttft_seconds'))} s</strong><span>256K 后端首字延迟，中位数 n=3</span></div><div class="fact"><strong>+{fmt(dflash_gain)}%</strong><span>同后端 32K：DFlash2 对 MTP 默认上限3</span></div><div class="fact"><strong>{fmt(total_minutes)} min</strong><span>七题实际生成阶段合计</span></div></div>
<p>七题独立验收：完整 {acceptance['完整']}，部分 {acceptance['部分']}，失败 {acceptance['失败']}。生成阶段 DC 能量合计 {fmt(total_wh,2)} Wh。验收状态与具体缺陷见成品表，完整表示通过本次任务要求，不等同生产级或对其他模型的胜率。</p>
<p class="note">{note}</p>
<h2>模型、运行时与测量口径</h2>
<p>使用官方原始 Qwen4 模型的 MLX Community oQ4e-mtp 转换，包含 12/7 更新的 MTP。它不是 Qwen 作者直接发布的 MLX 文件；oQ4e 为混合精度，全包约 35.215 GB、有效约 4.958 bit/weight。模型标签的 35B 骨干之外另有大 n-gram 表与 MTP 模块，不把不同统计口径硬相加为精确总参数量。</p>
"""]
    pieces.append(table(("项目", "实际设置/边界"), [
        ("Splash 长曲线", "1.7.8；原始转换权重；DFlash2；KV INT8 / 活跃状态 FP32 / 缓存状态 exact；activations auto；verify_rows all；SSD prefix cache 关闭；PLE 表从 SSD 流式读取；并发 1"),
        ("oMLX 32K 配对", "0.8.6rc1；每臂新进程；Prefill256；BF16 KV、PLE resident、无前缀缓存；DFlash 4-bit group64 / block8；官方新版 MTP 头、自适应上限3；T=1、top_p=.95、top_k=20、seed=380027；三重复平衡顺序"),
        ("七题原生评估", "Claude Code 2.1.339；effort=max（后端映射/固定为xhigh）；每题一次原生会话，非典型日用延迟统计；safe-mode、空 setting sources 与外接 MCP；仓外非 Git 工作区；Bash/Read/Write/Edit/Glob/Grep 六核心工具；保留客户端原生 builtin 目录；后端保留 vision、32G prefix cache、verify_rows auto"),
        ("速度", "长曲线使用后端 request interval 的实际 token 与区间；原生命令计数另存 CSV。后端首 token、客户端首个非空内容 delta 与整题耗时是不同口径，不能混用。无可见内容的请求不把 TTFT 填零"),
        ("功耗与能量", "macmon DC 输入传感器，约 1 Hz；不是墙插功率。按有效覆盖区间积分，W 为功率、Wh 为能量。芯片功率估算与整机 DC 分开；不使用已发现双重相加的 mactop total 作为整机功耗"),
        ("内存", "Apple 统一内存：GPU 驱动 in-use、分配量、整机已用量和进程 RSS 各自保留。5 秒资源采样峰值可能漏尖峰，进程族 RSS 求和可能重复共享页，均非模型独占 VRAM"),
        ("开测状态", "Blender / DaVinci Resolve / Songe / Splash / Ollama 已退出或暂停；正式测速前 GPU Device Utilization=0%，帧缓冲仍约 0.23 GiB。正式长曲线 Swap 基线约 4.90 GiB，未观察到增长"),
    ]))
    source = profile["source"]
    pieces.append('<p>权重固定来源：' + source_link(source["repo"], "https://huggingface.co/" + source["repo"] + "/tree/" + source["revision"]) + '<br><code>' + h(source["revision"]) + '</code><br>草稿模型：' + source_link(source["draft_repo"], "https://huggingface.co/" + source["draft_repo"] + "/tree/" + source["draft_revision"]) + '<br><code>' + h(source["draft_revision"]) + '</code></p>')
    pieces.append('<h2>Splash：8K 到 256K</h2><p>每点三次，唯一 cache_salt 冷缓存、128 行保留任务，实际 token 与终态均留证。标称输入 checkpoint 与兼容 tokenizer 的实际计数存在约 1 token 差异，逐次 CSV 保留真实数值。区间阴影是三次 min–max，不是置信区间。</p>')
    pieces.append(table(("标称输入", "实际输入", "预填 token/s", "解码 token/s", "TTFT s", "DC 平均 W", "GPU 采样峰值 GiB"), [
        (f"{int(point)//1024}K", f"{int(med(context_groups[point], 'prompt_tokens')):,}", fmt(med(context_groups[point], "prefill_tok_s")), fmt(med(context_groups[point], "decode_tok_s")), fmt(med(context_groups[point], "ttft_seconds"), 2), fmt(med(context_groups[point], "average_system_power_w")), fmt(max(numeric(row, "gpu_in_use_peak_gib") for row in context_groups[point]), 2))
        for point in context_points
    ]))
    pieces.append(f'<p>8K 到 256K，解码中位速度下降约 {fmt(decode_drop)}%，256K 后端首字等待约 {fmt(med(last, "ttft_seconds"))} 秒。这里是高可预测的重复文本任务，不能据此宣称所有代码生成都达到相同码率。</p>')
    pieces.append(f'<p>21 次功耗积分的最小覆盖率为 {fmt(min(numeric(row, "coverage_ratio") for row in contexts)*100, 2)}%；未覆盖区间不外推补齐。表中功率取三次中位数，GPU 驱动内存取三次采样峰值的最大值。</p>')
    pieces.append(figure("长上下文速度与首字延迟.png", "实测 21 次请求；标称 checkpoint，实际输入计数及终态详见逐次 CSV。"))
    pieces.append(figure("功耗与统一内存.png", "长曲线的内存包括服务保留的前缀/状态缓存；新服务与 36G 预算的单次补测是另一配置，不能把差值全解释为模型本体内存。"))
    pieces.append('<h2>32K：DFlash2 与新版官方 MTP</h2><p>同一 oMLX 后端、同量化目标、同任务和官方 thinking 采样参数进行配对。三种模式均自然结束且 128 行完整；各模式内部固定 seed 重复，但跨模式采样序列不同。因此采样门禁保留 token_parity=false，不能把它改成“逐 token 相同”。</p>')
    pieces.append(table(("模式", "n", "预填 token/s", "解码 token/s", "解码 min–max", "TTFT s", "请求时间 s", "输出 token", "平均 DC W", "请求能量 Wh", "MLX 峰值 GiB"), [
        (MODE_NAMES[mode], "3", fmt(med(spec_groups[mode], "prefill_tok_s")), fmt(med(spec_groups[mode], "decode_tok_s")), f"{fmt(min(numeric(row,'decode_tok_s') for row in spec_groups[mode]))}–{fmt(max(numeric(row,'decode_tok_s') for row in spec_groups[mode]))}", fmt(med(spec_groups[mode], "ttft_seconds"),2), fmt(med(spec_groups[mode], "wall_seconds"),2), fmt(med(spec_groups[mode], "actual_output_tokens"),0), fmt(med(spec_groups[mode], "average_system_power_w")), fmt(med(spec_groups[mode], "system_energy_j")/3600,3), fmt(med(spec_groups[mode], "mlx_peak_memory_gib"),2))
        for mode in MODES
    ]))
    pieces.append(figure("32K投机采样比较.png", "整次请求能量包括预填与解码，各模式实际输出 token 数不同；不把能量差全归因于投机算法。不同设置的 Splash 与 oMLX 不直接构成引擎优劣对照。"))
    pieces.append(f'<p>九次配对请求功耗积分的最小覆盖率为 {fmt(min(numeric(row, "coverage_ratio") for row in speculative)*100, 2)}%。</p>')
    tuned = read_json(root / "数据与复现/MTP深度补测.json")
    pieces.append('<h3>MTP 深度补测</h3><p>配对矩阵使用实际默认自适应上限3。随后独立新进程测试上限4/7；上限7重复三次，并补贪心一致性。以下是顺序补测，保留为调优证据，未替换原九次配对。</p>')
    pieces.append(table(["自适应上限", "采样重复数", "中位 Decode token/s", "完整输出"],[(str(row["depth"]),str(row["repeats"]),fmt(row["median_decode_tok_s"],2),"通过" if row["all_valid"] else "未通过") for row in tuned["summary"]]))
    pieces.append(f'<p>上限7的贪心输出与原 AR / DFlash2 / 默认 MTP 的1203 token逐一相同：{"通过" if tuned["greedy_token_parity"] else "未通过"}。深度是自适应上限，实际每轮可降低。单一重复文本任务上的小幅变化不代表所有代码任务的最佳值。</p>')

    greedy_ok = greedy.get("scorecard", {}).get("checks", {}).get("token_parity") is True
    pieces.append(f'<p>另做 T=0 贪心一致性诊断（每模式一次）：逐 token 一致性门禁为 <strong>{"通过" if greedy_ok else "未通过"}</strong>。以 config.temperature=0 为准；历史 scorecard.scope 的静态“official sampler”文字不改变实际参数。</p>')
    pieces.append(table(("模式", "实际输入", "实际输出", "解码 token/s", "输出完整"), [(MODE_NAMES.get(row["mode"],row["mode"]), row["actual_prompt_tokens"],row["actual_output_tokens"],fmt(row["decode_tok_s"]),"通过" if row["output_integrity"] else "未通过") for row in greedy.get("summary", [])]))
    pieces.append('<h2>1M 排期历史估算</h2><p>估算时最大实际输入为 262,145 token。以内区间按测点插值，以上按末段预填斜率线性外推，中心解码假设使用末点速度。压力情景假设预填二次增长、解码随长度继续变慢，仅作排期情景。表中均为每点三次的请求时间，不含模型加载、预热、重试、数据构造/验收与超出实测范围的换页或 SSD spill 代价。</p>')
    grid_rows = []
    for key in ("historical_7", "primary_11", "dense_every_32k"):
        upper, observed = cap[key], natural[key]
        grid_rows.append((GRID_NAMES[key], len(upper["points"]), f'{len(upper["points"])*upper["repeats"]}', fmt(observed["central_total_seconds"]/60,1), fmt(upper["central_total_seconds"]/60,1), fmt(upper["pessimistic_scenario_total_seconds"]/60,1)))
    pieces.append(table(("网格", "点数", "总请求数", "同任务自然停止 min", "2048 输出预算 min", "预算压力情景 min"), grid_rows))
    pieces.append('<p>同任务自然停止估算采用已观察到的中位输出约 1,199 token；2048 是输出预算。原生 1,048,576 总上下文的末点保留 2048 输出位置与 2 token 校准余量，输入目标为 1,046,526。外推不验证长上下文答案质量。</p>')
    for key in ("historical_7", "primary_11"):
        pieces.append(f'<details><summary>{h(GRID_NAMES[key])} checkpoint 与逐点预算</summary>')
        pieces.append(table(("checkpoint", "输入目标", "来源", "自然停止中心 min（3次）", "2048预算中心 min（3次）"), [(f'{point["checkpoint"]:,}',f'{point["prompt_tokens_target"]:,}',"测点内插值" if point["source"]=="measured_interpolation" else "外推",fmt(natural[key]["points"][index]["central_seconds"]/60,2),fmt(point["central_seconds"]/60,2)) for index,point in enumerate(cap[key]["points"])]))
        pieces.append('</details>')
    pieces.append('<h2>七题原生 Claude Code：独立验收</h2><p>每题只发送原始 prompt.txt，不附加任务脚手架，不人工替模型修题。模型自己的截图、Read 审图、编辑与构建均计入生成时间。生成阶段的原始请求、工具轨迹、终态、实际 token 和功耗保留在本机 runs。</p><p class="note">验收修正：初始控制器误将 venv Python 的符号链接解析为基础 Python，导致原始浏览器阶段缺少 Playwright；原始缺图的 regex 分数不作为模型质量。原生会话、独立构建和生成阶段功耗记录完整。此处的成品状态、截图与交互结论均来自之后用正确环境完成的独立补验收；补验收与生成阶段分开记录，不伪装成原始同步渲染。</p>')
    pieces.append(table(("项目", "生成 min", "请求数", "输出 token", "思考 token", "后端 decode token/s", "DC W", "Wh", "构建", "隔离", "独立验收"), [
        (row["label"],fmt(row["agent_wall_seconds"]/60,2),fmt(row["api_requests"],0),fmt(row["output_tokens"],0),fmt(row["thinking_tokens"],0),fmt(row["native_decode_tok_s"]),fmt(row["agent_dc_average_w"]),fmt(row["agent_energy_wh"],2),"通过" if row["build_passed"] else "失败","通过" if row["native_isolation_passed"] else "未通过",row["acceptance_status"])
        for row in native
    ]))
    pieces.append('<details><summary>原生请求吞吐、缓存与资源细表</summary><p>输入 token 是各请求未命中缓存、实际处理量之和；缓存读取单列，同一会话的重复上下文不是唯一语料量。命令计时与 request interval 的 token 分子/计时范围不同，因此保留两种解码口径。</p>')
    pieces.append(table(("项目", "已处理输入 token", "缓存读取 token", "后端预填 token/s", "请求区间解码 token/s", "GPU 采样峰值 GiB"), [
        (row["label"], fmt(row["input_tokens"],0), fmt(row["cached_tokens"],0), fmt(row["native_prefill_tok_s"]), fmt(row["request_decode_tok_s"]), fmt(row["gpu_in_use_peak_gib"],2))
        for row in native
    ]))
    pieces.append('</details>')
    pieces.append(figure("七题真实交付耗时与功耗.png", "整题真实代价，包括未产生可见答案的思考、原生客户端重试、自行审图与修正；不是裸模型 decode 时间。"))
    review_fields = ("review_wall_seconds", "review_dc_average_w", "review_energy_wh", "review_coverage_ratio")
    if any(any(row.get(key) is not None for key in review_fields) for row in native):
        pieces.append('<h3>独立补验收阶段</h3><p>该阶段在生成之后单独执行，时间与能量不混入生成阶段码率；缺失项保留为未汇总。它不包含环境安装或原始失败浏览器阶段的全部成本。</p>')
        pieces.append(table(("项目", "补验收时间 s", "平均 DC W", "能量 Wh", "采样覆盖率"), [
            (row["label"], fmt(row.get("review_wall_seconds")), fmt(row.get("review_dc_average_w")), fmt(row.get("review_energy_wh"), 3), "—" if number(row.get("review_coverage_ratio")) is None else fmt(number(row["review_coverage_ratio"])*100, 1)+"%")
            for row in native
        ]))
    else:
        pieces.append('<p class="note">本报告未汇总独立补验收阶段的时间与能量；生成阶段表不可当作从环境准备到验收的完整总能量。</p>')
    pieces.append('<p>海洋题首轮达到 32,000 输出 token 且全部为思考，没有可见答案；原生客户端随后提高下一请求上限并自行恢复。这个案例记录系统的实际交付代价，不能据单例外推所有任务的典型行为，也不是与云端模型的质量胜率对照。</p>')
    for row in native:
        pieces.append(f'<article id="{h(row["project"])}"><h3>{h(row["label"])} · {h(row["acceptance_status"])}</h3>')
        pieces.append(list_html(row["observations"]))
        pieces.append('<p><strong>交互复核</strong></p>' + (list_html(row["interactions"]) if row["interactions"] else '<p>无可执行交互结果；原因见观察记录。</p>'))
        images = []
        for key, title, cls in (("desktop_image", "桌面独立截图", "desktop"), ("mobile_image", "手机独立截图", "mobile")):
            if row[key]:
                url = quote(row[key], safe="/")
                images.append(f'<figure class="{cls}"><a href="{url}"><img loading="lazy" src="{url}" alt="{h(row["label"]+title)}"></a><figcaption>{title}</figcaption></figure>')
            else:
                images.append(f'<p>{title}未生成，按实际失败状态保留。</p>')
        pieces.append('<div class="gallery">'+"".join(images)+'</div></article>')
    pieces.append('<p>各题原始模型源码位于对应成品目录的“源码”子目录；哈希清单与运行方法见数据和复现说明。</p>')
    visual_path = root / "数据与复现/视觉评分-20261211.json"
    if visual_path.exists():
        visual = read_json(visual_path)
        visual_url = quote(visual_path.relative_to(root).as_posix(), safe="/")
        pieces.append(f'<h3>视觉评分（十分制，非盲评补评）</h3><p>2026-12-11 由本会话模型单评者按历史十分制量表（真实感/4 + 构图层次/2 + 响应式/2 + 可用性与可见缺陷/2）对桌面与手机截图打分；Round 1 七题均分 {fmt(visual.get("round1_mean_visual_score"), 1)}。评分者已知产物模型身份，非盲评，不可冒充原 scorecard 预留的 blinded local-versus-cloud 对比；逐题分项、依据与局限见 <a href="{visual_url}">视觉评分 JSON</a>。静帧评分不直接覆盖运动中画面。</p>')
        visual_rows = []
        for vp in visual.get("projects", []):
            r1 = vp["round1"]
            rub = r1["rubric"]
            r2 = vp.get("round2")
            visual_rows.append((vp["label"], fmt(r1["visual_score"], 1), fmt(rub["visual_fidelity_out_of_4"], 1), fmt(rub["composition_hierarchy_out_of_2"], 1), fmt(rub["responsive_out_of_2"], 1), fmt(rub["usability_and_visible_bugs_out_of_2"], 1), r1["acceptance_status"], fmt(r2["visual_score"], 1) if r2 else "—"))
        pieces.append(table(("项目", "视觉分 /10", "真实感 /4", "构图 /2", "响应式 /2", "可用性 /2", "独立验收", "Round2 视觉分"), visual_rows))
    pieces.append(supplements)
    pieces.append('<h2>版本变化与视频选题</h2>')
    pieces.append(research_html(research))
    pieces.append('<h2>数据、来源与复现边界</h2><p>以下文件保留逐次测量、独立复核和外推假设。原始 SSE、完整原生请求、配置目录与未脱敏的运行时记录只保留在本机 runs，不把这些路径当成推送后可公开下载的附件。</p><ul>')
    pieces.append('<p><a href="数据与复现/复现说明.md">复现说明</a> · <a href="../../scripts/report/build_qwen4_report.py">报告生成器</a></p>')
    for path in sorted((root / "数据与复现").iterdir()):
        if path.is_file() and path.suffix in (".json", ".csv"):
            rel = path.relative_to(root).as_posix()
            pieces.append(f'<li><a href="{quote(rel,safe="/")}">{h(path.name)}</a></li>')
    pieces.append('</ul><p>本机原始证据定位：<code>runs/qwen4-splash-context-20261209</code>、<code>runs/qwen4-omlx-32k-pair-20261209</code>、<code>runs/qwen4-omlx-32k-greedy-20261209</code>、<code>runs/qwen4-native-clean-frontends-20261209</code>。父仓库 Git 状态污染的早期试跑已排除，不混入七题正式结果。</p><ul>')
    seen = set()
    for source_item in sources:
        if source_item.get("url") and source_item["url"] not in seen:
            seen.add(source_item["url"])
            pieces.append('<li>' + source_link(source_item.get("topic", "来源"), source_item["url"]) + ' · ' + h(source_item.get("tier", "")) + '</li>')
    pieces.append('</ul><p>官方基准与社区讨论用于解释版本变化和选题环境，不替代本机证据；未对 B 站实时热度、播放量或其他模型的七题成绩作排名。</p></main></html>')
    result = "".join(pieces)
    if "/Users/" in result or "file://" in result:
        raise ValueError("Report contains an absolute personal filesystem path; sanitize inputs before publishing")
    return result


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024*1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-root", type=Path, default=REPO / "artifacts/Qwen4本机评测")
    args = parser.parse_args()
    root = args.artifact_root.resolve()
    data = root / "数据与复现"
    if any(p.is_symlink() for p in root.rglob("*")):
        raise ValueError("Artifact tree must not contain symlinks")
    native = reviewed_native(root)  # Gate before drawing or writing any report.
    contexts = csv_rows(data / "长上下文逐次数据.csv")
    speculative = csv_rows(data / "32K投机采样逐次数据.csv")
    if len(contexts) != 21 or any(not truth(row.get("output_integrity")) or row.get("cached_tokens") != "0" for row in contexts):
        raise ValueError("The 21-case cold complete long-context evidence gate failed")
    if len(speculative) != 9 or any(not truth(row.get("output_integrity")) or row.get("finish_reason") != "stop" or row.get("cached_tokens") != "0" for row in speculative):
        raise ValueError("The nine-case speculative evidence gate failed")
    cap = read_json(data / "1M多网格耗时估算.json")
    natural = read_json(data / "1M同任务自然停止耗时估算.json")
    greedy = read_json(data / "32K贪心一致性门禁.json")
    sources = read_json(data / "sources.json")
    registry = read_json(REPO / "configs/mlx_speedbench_profiles.json")
    profile = registry["models"]["qwen4-splash-q4"]
    research = read_json(data / "视频选题方案.json")
    report = build_html(root, contexts, speculative, native, cap, natural, greedy, sources, profile, research)
    for path in data.iterdir():
        if path.is_file() and path.suffix in (".csv", ".json"):
            text = path.read_text(encoding="utf-8")
            if "/Users/" in text or "file://" in text:
                raise ValueError(f"Personal path remains in export: {path.name}")
    charts = draw_charts(root, contexts, speculative, native)
    report_path = root / "评测报告.html"
    report_path.write_text(report, encoding="utf-8")
    manifest = {
        "schema_version": 1,
        "generated_at_utc": dt.datetime.now(dt.UTC).isoformat(),
        "hardware": "Mac mini M5 Pro, 20 GPU cores, 64 GiB unified memory",
        "model_source": profile["source"],
        "measurement_counts": {"splash_context": 21, "omlx_official_sampling": 9, "greedy_diagnostic": 3, "mtp_depth_followups": 5, "native_frontends_independently_reviewed": 7},
        "native_acceptance_counts": dict(collections.Counter(row["acceptance_status"] for row in native)),
        "postreview_power_rows": sum(all(number(row.get(key)) is not None for key in ("review_wall_seconds", "review_dc_average_w", "review_energy_wh", "review_coverage_ratio")) for row in native),
        "power": "macmon DC input sensor, not wall outlet; about1Hz; time-weighted integration with explicit coverage",
        "memory": "GPU driver in-use sampled peaks include retained caches; not model-exclusive VRAM",
        "unmeasured": [],
        "acceptance_correction": "Original browser phase used base Python after a venv-symlink resolution mistake. Independent post-render acceptance supersedes missing-screenshot regex scores; original generation and power evidence remain unchanged.",
        "raw_evidence": "Local runs only; not distributed by this artifact manifest",
        "builder_sha256": sha256(Path(__file__)),
        "charts": charts,
        **{'incremental_evidence': {'second_stage': '数据与复现/第二阶段补测.json', 'real_request_observation': '数据与复现/真实请求缓存观测.json', 'new_requests_for_cache_observation': 0, 'scope': 'Original128K rerun and synthetic cache/multi-needle cancelled; no1Mhot or recall accuracy claimed', 'low_ocean_train_20261212': {'source': '海洋火车Low补测/对照汇总.json', 'run_id': 'qwen4-native-unsloth-engram8-low-ocean-train-20261212-isolated', 'separate_quantization': True, 'no_overwrite_of_seven_task_baseline': True}, 'full_q8_low_ocean_20261212': {'run_id': 'qwen4-native-fullq8-low-ocean-20261212', 'report': '海洋Q8对照/对照报告.md', 'visual_comparison': '海洋Q8对照/对照页面.html', 'summary': '海洋Q8对照/对照汇总.json', 'status': 'completed_and_independently_reviewed', 'formal_requests': 2, 'quality': '可运行；视觉效果与手机拖动存在缺陷，未改善Q4海洋', 'strict_baseline_scores_unchanged': True}}, 'supplement_20261213': {'quantization_and_draft_cases': 10, 'additional_game': 1, 'game_followup': 1, 'aime_papers': 4, 'putnam_papers': 4}, 'office_dec13': {'formal': 4, 'extra_interface_check': 1, 'scoring': 'manual'}},
        "files": [],
    }
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path == root / "manifest.json" or path.name.startswith("."):
            continue
        manifest["files"].append({"path": path.relative_to(root).as_posix(), "bytes": path.stat().st_size, "sha256": sha256(path)})
    (root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"report": report_path.name, "native_reviews": len(native), "charts": charts, "manifest_files": len(manifest["files"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
