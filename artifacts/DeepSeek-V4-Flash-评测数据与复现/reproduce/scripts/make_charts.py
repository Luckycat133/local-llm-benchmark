#!/usr/bin/env python3
import csv
from pathlib import Path

import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUT = ROOT / "charts"
OUT.mkdir(exist_ok=True)

plt.rcParams.update({"figure.dpi": 160, "font.size": 11})


def rows(name):
    with (DATA / name).open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def save(name):
    plt.tight_layout()
    plt.savefig(OUT / name, bbox_inches="tight")
    plt.close()


ctx = rows("context_preview_q8.csv")
x = [int(r["prompt_tokens"]) / 1024 for r in ctx]

plt.figure(figsize=(9, 5))
plt.plot(x, [float(r["decode_tps"]) for r in ctx], marker="o", linewidth=2.5)
plt.xlabel("Actual prompt length (K tokens)")
plt.ylabel("Decode (tokens/s)")
plt.title("DeepSeek V4 Flash Preview Q8 — Decode vs context")
plt.grid(alpha=.25)
save("01-context-decode-preview-q8.png")

plt.figure(figsize=(9, 5))
plt.plot(x, [float(r["prefill_tps"]) for r in ctx], marker="o", linewidth=2.5, color="#f28e2b")
plt.xlabel("Actual prompt length (K tokens)")
plt.ylabel("Prefill (tokens/s)")
plt.title("DeepSeek V4 Flash Preview Q8 — Prefill vs context")
plt.grid(alpha=.25)
save("02-context-prefill-preview-q8.png")

plt.figure(figsize=(9, 5))
plt.plot(x, [float(r["swap_peak_gib"]) for r in ctx], marker="o", linewidth=2.5, color="#e15759")
plt.xlabel("Actual prompt length (K tokens)")
plt.ylabel("Peak swap (GiB)")
plt.title("DeepSeek V4 Flash Preview Q8 — Swap vs context")
plt.grid(alpha=.25)
save("03-context-swap-preview-q8.png")

agent = [r for r in rows("coding_agent_ab.csv") if r["task"] != "TOTAL"]
labels = [r["task"].replace("_", "\n") for r in agent]
preview = [float(r["preview_seconds"]) for r in agent]
v0731 = [float(r["v0731_seconds"]) for r in agent]
pos = list(range(len(labels)))
width = .36
plt.figure(figsize=(10, 5.5))
plt.bar([p - width / 2 for p in pos], preview, width, label="Preview Q8")
plt.bar([p + width / 2 for p in pos], v0731, width, label="0731 Q8")
plt.xticks(pos, labels)
plt.ylabel("Wall time (seconds)")
plt.title("Five Coding Agent tasks — same tasks, both 5/5")
plt.legend()
plt.grid(axis="y", alpha=.2)
save("04-coding-agent-ab.png")

front = rows("frontend_three_way.csv")
projects = ["Three.js 海洋", "无线耳机落地页", "能源监控仪表盘"]
models = ["Preview 本地 Q8", "云端 Flash", "0731 本地 Q8"]
model_labels = ["Preview local Q8", "Cloud Flash", "0731 local Q8"]
colors = ["#59a14f", "#f28e2b", "#7b6fd0"]
width = .25
plt.figure(figsize=(10, 5.5))
for i, model in enumerate(models):
    vals = []
    for project in projects:
        match = next(r for r in front if r["project"] == project and r["model"] == model)
        vals.append(float(match["visual_score"]))
    plt.bar([p + (i - 1) * width for p in range(3)], vals, width, label=model_labels[i], color=colors[i])
plt.xticks(range(3), ["Three.js ocean", "Product landing", "Energy dashboard"])
plt.ylabel("Visual score / 10")
plt.ylim(0, 10)
plt.title("One-prompt frontend outputs — visual review")
plt.legend()
plt.grid(axis="y", alpha=.2)
save("05-frontend-three-way.png")

cost = rows("cost_energy.csv")
names = [r["model"] for r in cost]
actual = [float(r["actual_cost_cny"]) for r in cost]
api_eq = [float(r["api_equivalent_cny"]) for r in cost]
pos = list(range(len(names)))
plt.figure(figsize=(9, 5.5))
plt.bar([p - .18 for p in pos], actual, .36, label="Actual electricity / bill")
plt.bar([p + .18 for p in pos], api_eq, .36, label="API-equivalent at run pricing")
plt.xticks(pos, ["Preview local", "Cloud Flash", "0731 local\nrecorded segments"])
plt.ylabel("CNY")
plt.title("Three frontend projects — measured cost and API equivalent")
plt.legend()
plt.grid(axis="y", alpha=.2)
save("06-cost-energy.png")

print(f"generated charts in {OUT}")
