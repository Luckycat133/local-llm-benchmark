#!/usr/bin/env python3
"""Export paired context-quality evidence into the organized Q8 delivery folder."""
import csv
import hashlib
import json
from pathlib import Path

import matplotlib.pyplot as plt
from qwen38_mlx_comparison_charts import configure_style, setup_figure, footer, BG, MUTED

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "artifacts/Qwen3.8-Q8完整评测"
CHARTS = DEST / "图表"
INTERNAL = DEST / "数据与复现" / "数据"
SOURCES = [("qwen38-yarn-short-8k-20260930", 8192, "8K"),
           ("qwen38-yarn-compact-20260904", 245760, "约245K")]
COMPONENTS = [("anchors", "位置检索", 40), ("bridge", "关联推理", 10),
              ("metrics", "数值聚合", 20), ("chronology", "时间排序", 10),
              ("missing", "缺失项", 5), ("injection", "注入抵抗", 5),
              ("evidence", "证据引用", 5), ("ledger", "输出完整", 5)]


def collect():
    rows = []
    for run_id, target, label in SOURCES:
        run = ROOT / "runs" / run_id
        config = json.loads((run / "config.snapshot.json").read_text())
        state = json.loads((run / "state.json").read_text())
        environment = json.loads((run / "environment.json").read_text())
        version = environment["llama_server_version"]
        runtime = next(line for line in (version["stdout"] + "\n" + version["stderr"]).splitlines()
                       if line.startswith("version:"))
        ends, starts, revisions = {}, {}, {}
        for line_no, line in enumerate((run / "results.jsonl").read_text().splitlines(), 1):
            event = json.loads(line)
            case = event.get("case_id")
            if event.get("event") == "case_start":
                starts[case] = event
            elif event.get("event") == "case_end" and event.get("status") == "success":
                ends[case] = (event, line_no)
            elif event.get("event") == "score_revision":
                revisions[case] = (event, line_no)
        pair = []
        for profile in ("native", "yarn2"):
            case = f"{profile}-{target}"
            assert case in state["completed_case_ids"], case
            event, terminal_line = ends[case]
            revision, score_line = revisions.get(case, ({}, terminal_line))
            score = revision.get("score", event["score"])
            assert sum(score["component_points"].values()) == score["overall_score"]
            row = {"run_id": run_id, "case_id": case, "length": label, "profile": profile,
                   "actual_prompt_tokens": event["actual_prompt_tokens"],
                   "output_tokens": event["output_tokens"], "overall_score": score["overall_score"],
                   "beginning_percent": score["position_accuracy"]["beginning"] * 100,
                   "middle_percent": score["position_accuracy"]["middle"] * 100,
                   "end_percent": score["position_accuracy"]["end"] * 100,
                   "model_digest": config["model_blob_sha256"], "backend": "llama.cpp Q8 MTP",
                   "runtime": runtime, "prompt_sha256": starts[case]["prompt_sha256"],
                   "scoring_revision": revision.get("revision", 1),
                   "source_path": str((run / "results.jsonl").relative_to(ROOT)),
                   "terminal_line": terminal_line, "score_line": score_line,
                   "derivation_version": "paired-quality-v1"}
            for key, _, maximum in COMPONENTS:
                row[key + "_percent"] = score["component_points"][key] / maximum * 100
            pair.append(row)
        assert pair[0]["prompt_sha256"] == pair[1]["prompt_sha256"]
        assert pair[0]["actual_prompt_tokens"] == pair[1]["actual_prompt_tokens"]
        rows.extend(pair)
    assert len({row["model_digest"] for row in rows}) == 1
    return rows


def main():
    rows = collect()
    CHARTS.mkdir(parents=True, exist_ok=True)
    INTERNAL.mkdir(parents=True, exist_ok=True)
    csv_path = INTERNAL / "YaRN上下文质量数据.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    configure_style()
    fig, axes = setup_figure("YaRN 2x：短上下文有没有质量损失？",
                            "Qwen3.8-27B Q8 MTP · 同题配对 · 实际输入 8,185 / 245,616 tokens", cols=2)
    fig.subplots_adjust(wspace=0.30, bottom=0.20)
    purple, cyan = "#9b87ff", "#42d6c7"
    width = 0.32
    ax = axes[0]
    for profile, offset, color, name in [("native", -width / 2, purple, "原生"),
                                         ("yarn2", width / 2, cyan, "YaRN 2x")]:
        values = [next(r["overall_score"] for r in rows if r["profile"] == profile and r["length"] == length)
                  for length in ("8K", "约245K")]
        bars = ax.bar([offset, 1 + offset], values, width, color=color, label=name)
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, value + 2, f"{value:.0f}", ha="center", fontsize=12)
    ax.set_xticks([0, 1], ["8K", "约245K"])
    ax.set_ylim(0, 116)
    ax.set_ylabel("综合质量 / 100")
    ax.set_title("两个长度：配对质量损失均为 0 分", fontsize=12)
    ax.legend(loc="lower left")
    ax = axes[1]
    for profile, offset, color in [("native", -width / 2, purple), ("yarn2", width / 2, cyan)]:
        row = next(r for r in rows if r["profile"] == profile and r["length"] == "8K")
        ax.bar([i + offset for i in range(len(COMPONENTS))],
               [row[key + "_percent"] for key, _, _ in COMPONENTS], width, color=color)
    ax.set_xticks(range(len(COMPONENTS)), [label[:2] + "\n" + label[2:] for _, label, _ in COMPONENTS], fontsize=9)
    ax.set_ylim(0, 116)
    ax.set_ylabel("分项正确率 / %")
    ax.set_title("8K 八个分项：两边全部通过", fontsize=12)
    footer(fig, "每个长度各一组配对；本次样本未观察到质量损失。8K 与约245K 来自不同运行时版本。")
    fig.text(0.09, 0.095, "8K 后端为 llama.cpp Q8 MTP；512K 综合补测与 1M 已取消。", color=MUTED, fontsize=9)
    chart_path = CHARTS / "YaRN上下文质量.png"
    try:
        fig.savefig(chart_path, facecolor=BG)
    finally:
        plt.close(fig)
    INTERNAL.mkdir(parents=True, exist_ok=True)
    manifest = {"derivation_version": "paired-quality-v1", "rows": rows,
                "files": [{"path": str(path.relative_to(ROOT)),
                           "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                          for path in (csv_path, chart_path)]}
    (INTERNAL / "YaRN上下文质量来源.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    print(json.dumps({"rows": len(rows), "files": [str(csv_path), str(chart_path)]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
