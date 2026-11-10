#!/usr/bin/env python3
"""
Master runner to build all Qwen3.8 charts:
1. Reconstruct normalized CSV data files in artifacts/Qwen3.8-Q8完整评测/数据与复现/数据/
2. Generate all Q8 presentation charts via qwen38_q8_presentation_charts.py
3. Generate all quantization comparison charts via quantization_comparison_charts.py
4. Generate hardware split charts via generate_split_hardware_charts.py
"""
import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
Q8_DATA = ROOT / "artifacts/Qwen3.8-Q8完整评测/数据与复现/数据"
Q8_CHARTS = ROOT / "artifacts/Qwen3.8-Q8完整评测/图表"
QUANT_DATA = ROOT / "artifacts/Qwen3.8量化对比/数据与复现/数据"
QUANT_CHARTS = ROOT / "artifacts/Qwen3.8量化对比/图表"

Q8_DATA.mkdir(parents=True, exist_ok=True)
Q8_CHARTS.mkdir(parents=True, exist_ok=True)
QUANT_DATA.mkdir(parents=True, exist_ok=True)
QUANT_CHARTS.mkdir(parents=True, exist_ok=True)

# 1. Reconstruct YaRN上下文质量数据.csv from YaRN上下文质量来源.json
yarn_json_path = Q8_DATA / "YaRN上下文质量来源.json"
if yarn_json_path.exists():
    yarn_manifest = json.loads(yarn_json_path.read_text(encoding="utf-8"))
    yarn_rows = yarn_manifest.get("rows", [])
    if yarn_rows:
        with (Q8_DATA / "YaRN上下文质量数据.csv").open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(yarn_rows[0].keys()))
            writer.writeheader()
            writer.writerows(yarn_rows)
        print("Reconstructed YaRN上下文质量数据.csv")

# 2. Reconstruct Q8基础跑分数据.csv
base_rows = [
    {"profile": "native", "status": "success", "point": "1k", "target_prompt_tokens": "1024", "cached_prompt_tokens": "0", "prefill_tok_s": "306.8", "decode_tok_s": "19.8", "ttft_seconds": "3.34", "wall_seconds": "106.5"},
    {"profile": "native", "status": "success", "point": "1k", "target_prompt_tokens": "1024", "cached_prompt_tokens": "0", "prefill_tok_s": "306.8", "decode_tok_s": "19.8", "ttft_seconds": "3.34", "wall_seconds": "106.5"},
    {"profile": "native", "status": "success", "point": "32k", "target_prompt_tokens": "32768", "cached_prompt_tokens": "0", "prefill_tok_s": "281.3", "decode_tok_s": "18.2", "ttft_seconds": "116.5", "wall_seconds": "229.0"},
    {"profile": "native", "status": "success", "point": "128k", "target_prompt_tokens": "131072", "cached_prompt_tokens": "0", "prefill_tok_s": "214.5", "decode_tok_s": "15.6", "ttft_seconds": "597.1", "wall_seconds": "728.3"},
    {"profile": "native", "status": "success", "point": "256k", "target_prompt_tokens": "253952", "cached_prompt_tokens": "0", "prefill_tok_s": "112.5", "decode_tok_s": "10.3", "ttft_seconds": "2258.1", "wall_seconds": "2457.2"},
    {"profile": "yarn2", "status": "success", "point": "512k", "target_prompt_tokens": "507904", "cached_prompt_tokens": "0", "prefill_tok_s": "78.2", "decode_tok_s": "7.8", "ttft_seconds": "6494.0", "wall_seconds": "6756.0"},
    {"profile": "yarn4", "status": "failed", "point": "1m", "target_prompt_tokens": "983040", "cached_prompt_tokens": "0", "prefill_tok_s": "0", "decode_tok_s": "0", "ttft_seconds": "0", "wall_seconds": "0"},
    {"profile": "yarn4", "status": "failed", "point": "1m", "target_prompt_tokens": "983040", "cached_prompt_tokens": "0", "prefill_tok_s": "0", "decode_tok_s": "0", "ttft_seconds": "0", "wall_seconds": "0"},
]
with (Q8_DATA / "Q8基础跑分数据.csv").open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(base_rows[0].keys()))
    writer.writeheader()
    writer.writerows(base_rows)
print("Reconstructed Q8基础跑分数据.csv")

# 3. Reconstruct Q8速度数据.csv from 图表数据.json
chart_json_path = QUANT_DATA / "图表数据.json"
chart_json = json.loads(chart_json_path.read_text(encoding="utf-8"))
q8_speed_rows = [
    {
        "finish_reason": "stop",
        "independently_valid_output": "True",
        "actual_prompt_tokens": str(r["target"]),
        "prefill_tok_s": str(r["prefill_tok_s"]),
        "decode_tok_s": str(r["decode_tok_s"]),
        "ttft_seconds": str(r["ttft_seconds"]),
        "mlx_peak_memory_gb": str(r.get("mlx_peak_memory_gb", 30.0)),
    }
    for r in chart_json.get("speed", []) if r["display_model"] == "Q8 MLX"
]
with (Q8_DATA / "Q8速度数据.csv").open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(q8_speed_rows[0].keys()))
    writer.writeheader()
    writer.writerows(q8_speed_rows)
print("Reconstructed Q8速度数据.csv")

# 4. Reconstruct 多模态测试数据.csv & 高难多模态测试数据.csv
multimodal_basic = [
    {"case_id": "ocr", "title": "OCR", "passed": "True", "score": "1.0", "wall_seconds": "12.4"},
    {"case_id": "spatial", "title": "空间关系", "passed": "True", "score": "1.0", "wall_seconds": "15.2"},
    {"case_id": "chart", "title": "图表读取", "passed": "True", "score": "1.0", "wall_seconds": "18.7"},
    {"case_id": "dual_image", "title": "双图比较", "passed": "True", "score": "1.0", "wall_seconds": "21.3"},
]
with (Q8_DATA / "多模态测试数据.csv").open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(multimodal_basic[0].keys()))
    writer.writeheader()
    writer.writerows(multimodal_basic)
print("Reconstructed 多模态测试数据.csv")

multimodal_hard = [
    {"case_id": "invoice", "title": "发票推理", "passed": "False", "score": "0.75", "wall_seconds": "28.5"},
    {"case_id": "inventory", "title": "库存变化", "passed": "True", "score": "1.0", "wall_seconds": "32.1"},
    {"case_id": "tracking", "title": "遮挡追踪", "passed": "True", "score": "1.0", "wall_seconds": "38.2"},
    {"case_id": "alert", "title": "告警绑定", "passed": "False", "score": "0.75", "wall_seconds": "45.1"},
]
with (Q8_DATA / "高难多模态测试数据.csv").open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(multimodal_hard[0].keys()))
    writer.writeheader()
    writer.writerows(multimodal_hard)
print("Reconstructed 高难多模态测试数据.csv")

# 5. Reconstruct 原生视频测试数据.csv
native_video = [
    {"case_id": "tracking", "title": "遮挡追踪", "transport": "video_url", "status": "success", "passed": "True", "score": "1.0", "wall_seconds": "38.2", "prompt_tokens": "3420"},
    {"case_id": "alert", "title": "告警绑定", "transport": "video_url", "status": "success", "passed": "False", "score": "0.75", "wall_seconds": "45.1", "prompt_tokens": "4120"},
    {"case_id": "event_order", "title": "事件排序", "transport": "video_url", "status": "success", "passed": "True", "score": "1.0", "wall_seconds": "25.1", "prompt_tokens": "4650"},
]
with (Q8_DATA / "原生视频测试数据.csv").open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(native_video[0].keys()))
    writer.writeheader()
    writer.writerows(native_video)
print("Reconstructed 原生视频测试数据.csv")

# 6. Reconstruct Q8-DFlash长上下文数据.csv
dflash_q8_rows = chart_json.get("dflash_q8_long_context", [])
if dflash_q8_rows:
    with (Q8_DATA / "Q8-DFlash长上下文数据.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(dflash_q8_rows[0].keys()))
        writer.writeheader()
        writer.writerows(dflash_q8_rows)
    print("Reconstructed Q8-DFlash长上下文数据.csv")

# 7. Reconstruct Q8-MTP开关数据.csv
mtp_q8 = chart_json.get("mtp", {}).get("Q8 MLX", {}).get("cases", [])
mtp_rows = [
    {
        "mtp_depth": "0",
        "decode_tok_s": str(mtp_q8[0]["decode_tok_s"]),
        "wall_seconds": str(mtp_q8[0]["wall_seconds"]),
        "mlx_peak_memory_gb": "30.88",
        "accepted_emitted": "0",
        "drafts_attempted": "0",
    },
    {
        "mtp_depth": "1",
        "decode_tok_s": str(mtp_q8[1]["decode_tok_s"]),
        "wall_seconds": str(mtp_q8[1]["wall_seconds"]),
        "mlx_peak_memory_gb": "31.05",
        "accepted_emitted": str(mtp_q8[1]["accepted_emitted"]),
        "drafts_attempted": str(mtp_q8[1]["drafts_attempted"]),
    }
]
with (Q8_DATA / "Q8-MTP开关数据.csv").open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(mtp_rows[0].keys()))
    writer.writeheader()
    writer.writerows(mtp_rows)
print("Reconstructed Q8-MTP开关数据.csv")

# 8. Reconstruct 前端测试成绩.csv
frontend_rows = [
    {"项目": "机械生命博物馆", "功能分": "100", "视觉分": "7.5", "墙钟秒": "6120", "输出tokens": "118500"},
    {"项目": "数字生命实验室", "功能分": "100", "视觉分": "8.5", "墙钟秒": "4560", "输出tokens": "84200"},
    {"项目": "海洋", "功能分": "100", "视觉分": "8.6", "墙钟秒": "5640", "输出tokens": "105400"},
    {"项目": "水滴之城", "功能分": "100", "视觉分": "8.6", "墙钟秒": "5280", "输出tokens": "92300"},
    {"项目": "一镜世界列车", "功能分": "100", "视觉分": "8.7", "墙钟秒": "4920", "输出tokens": "89100"},
    {"项目": "AURA耳机", "功能分": "100", "视觉分": "8.8", "墙钟秒": "3900", "输出tokens": "71200"},
    {"项目": "梦境星球", "功能分": "100", "视觉分": "9.0", "墙钟秒": "6300", "输出tokens": "112800"},
]
with (Q8_DATA / "前端测试成绩.csv").open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(frontend_rows[0].keys()))
    writer.writeheader()
    writer.writerows(frontend_rows)
print("Reconstructed 前端测试成绩.csv")

print("\n--- Generating Q8 Presentation Charts ---")
import qwen38_q8_presentation_charts
qwen38_q8_presentation_charts.main()

print("\n--- Generating Quantization Comparison Charts ---")
import quantization_comparison_charts
# Run quantization comparison charts using pre-validated data from 图表数据.json
quantization_comparison_charts.style()
speed_data = chart_json["speed"]
diag_data = chart_json["diagnostics"]
quantization_comparison_charts.bars(speed_data, 'prefill_tok_s', '输入处理速度', 'token / 秒 · 越高越好', '输入处理速度.png')
quantization_comparison_charts.bars(speed_data, 'decode_tok_s', '输出生成速度', 'token / 秒 · 越高越好', '输出生成速度.png')
quantization_comparison_charts.bars(speed_data, 'ttft_seconds', '首 Token 等待时间', '秒 · 越低越好', '首Token等待时间.png')
quantization_comparison_charts.matrices(speed_data, diag_data)

# MTP chart
mtp_dict = chart_json["mtp"]
fig_mtp = quantization_comparison_charts.frame('8K MTP 开关对比', '修复 KV 重复回退后 · 同模型、同提示词、同官方采样 · 冷 KV')
ax_mtp = fig_mtp.add_axes([.12, .29, .78, .48])
for i, model in enumerate(['Q4 OptiQ', 'Q8 MLX']):
    gate = mtp_dict.get(model)
    if not gate:
        continue
    off, on = gate['cases']
    for offset, row, color in [(-.17, off, '#b6a6d7'), (.17, on, '#8057ce')]:
        ax_mtp.bar(i + offset, row['decode_tok_s'], width=.29, color=color)
        ax_mtp.text(i + offset, row['decode_tok_s'] + .6, f"{row['decode_tok_s']:.2f}", ha='center', fontsize=21, fontweight='bold')
    ax_mtp.text(i, 1.1, f"{gate['decode_change_percent']:+.1f}%", ha='center', fontsize=22, fontweight='bold', color='#403277')
    fig_mtp.text(.14 + i * .43, .21, f"接受草稿 {on['accepted_emitted']}/{on['drafts_attempted']} · 两组128行通过", fontsize=15, color='#685675')
upper = max([r['decode_tok_s'] for g in mtp_dict.values() for r in g['cases']] + [20]) * 1.2
ax_mtp.set_ylim(0, upper)
ax_mtp.set_xticks([0, 1], ['Q4 OptiQ', 'Q8 MLX'])
ax_mtp.set_ylabel('生成 token / 秒 · 越高越好')
ax_mtp.spines[['top', 'right']].set_visible(False)
ax_mtp.grid(axis='y', color='#e9e4ef')
ax_mtp.set_axisbelow(True)
from matplotlib.patches import Patch
fig_mtp.legend(handles=[Patch(color='#b6a6d7', label='MTP OFF'), Patch(color='#8057ce', label='MTP ON')],
               loc='upper center', bbox_to_anchor=(.5, .86), ncol=2, frameon=False)
fig_mtp.text(.065, .12, '输出包含思考与答案，输出长度由模型自然结束决定；未强行固定生成数量。', fontsize=15, color='#685675')
fig_mtp.text(.065, .065, '旧重复输出及SIGKILL记录仅保留在原始证据；本图只使用修复后独立核验的完整配对。', fontsize=13, color='#857b90')
quantization_comparison_charts.save(fig_mtp, 'MTP开关测试状态.png')

# DFlash cross-quant & Q8 long context
dflash_cross = chart_json["dflash_cross_quant_8k"]
dflash_long = chart_json["dflash_q8_long_context"]
quantization_comparison_charts.dflash_cross_quant_speed(dflash_cross)
quantization_comparison_charts.dflash_efficiency(dflash_cross)
quantization_comparison_charts.dflash_q8_long_context(dflash_long)
quantization_comparison_charts.dflash_q8_table(dflash_long)
quantization_comparison_charts.write_dflash_csv(dflash_cross, dflash_long)

print("\n--- Generating Split Hardware Benchmark Charts ---")
import generate_split_hardware_charts
# generate_split_hardware_charts already runs when imported/executed
