#!/usr/bin/env python3
"""
Generate split-hardware benchmark charts:
- Dataset 1: Mac Studio (Apple M2 Ultra 192GB, Batch 256)
- Dataset 2: Mac mini (Apple M5 Pro 64GB, Batch 512)
"""
import json
import math
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

# Styling configuration
plt.rcParams.update({
    'font.family': ['PingFang SC', 'Arial Unicode MS', 'Heiti TC', 'Noto Sans CJK SC', 'Noto Sans CJK JP', 'sans-serif'],
    'axes.unicode_minus': False,
    'font.size': 14,
    'text.color': '#1f2421',
    'axes.labelcolor': '#2c3539',
    'xtick.color': '#2c3539',
    'ytick.color': '#2c3539',
    'figure.autolayout': True,
})

ROOT = Path(__file__).resolve().parents[2]
CHART_DIR = ROOT / 'artifacts/Qwen3.8量化对比/图表'

# Hardware Datasets Definition
# 1. Mac Studio M2 Ultra (192GB, Batch 256)
mac_studio_ctx = [8192, 16384, 32768, 65536]


def studio_q4_rates(dataset):
    # The source is in run order (8, 32, 64, 16K), not chart order.
    rates = {}
    for row in dataset['speed']:
        if row.get('model') != 'Q4 OptiQ' or row.get('target') not in mac_studio_ctx:
            continue
        target = row['target']
        if (type(target) is not int or target in rates or row.get('event') != 'case_end'
                or row.get('mtp_depth') != 0 or row.get('cached_tokens') != 0
                or row.get('actual_prompt_tokens') != target
                or row.get('terminal_event') is not True
                or row.get('output_integrity') is not True
                or row.get('independently_valid_output') is not True):
            raise ValueError(f'Invalid or duplicate Q4 OptiQ result at {target}')
        pair = row['prefill_tok_s'], row['decode_tok_s']
        if not all(type(v) in (int, float) and math.isfinite(v) and v > 0 for v in pair):
            raise ValueError(f'Invalid Q4 OptiQ rate at {target}')
        rates[target] = pair
    if rates.keys() != set(mac_studio_ctx):
        raise ValueError('Incomplete Q4 OptiQ results')
    return tuple(zip(*(rates[t] for t in mac_studio_ctx)))


studio_file = CHART_DIR.parent / '数据与复现/数据/mac_studio_m2ultra_benchmark.json'
mac_studio_q4_prefill, mac_studio_q4_decode = studio_q4_rates(
    json.loads(studio_file.read_text(encoding='utf-8'))
)
mac_studio_q8_dflash_prefill = [252.14, 244.16, 217.82, 186.85]
mac_studio_q8_dflash_decode = [41.36, 38.23, 33.78, 26.70]

# 2. Mini production: target tiers are not the accumulated-token decay series.
def mini_samples(data):
    tiers = {}
    for row in data['cross_validation_overlapping_tiers']:
        target = row['target_tokens']
        if type(target) is not int or target in tiers or target not in (8192, 32768, 65536):
            raise ValueError(f'Unexpected or duplicate comparison tier: {target}')
        rates = row['production_measured_q4_dflash']
        tiers[target] = {**rates, 'warm': rates['ttft_seconds_warm_cache']}
    for row in data['supplementary_ultra_long_context_tiers']:
        target = row['target_tokens']
        if (type(target) is not int or target in tiers or target not in (131072, 196608, 262144)
                or row.get('status') != 'supplemented_verified'):
            raise ValueError(f'Unexpected, duplicate or unverified extended tier: {target}')
        tiers[target] = {**row, 'warm': row['ttft_seconds_warm_cache_mean']}
    if len(tiers) != 6:
        raise ValueError('Missing Mini comparison tier')
    for target, row in tiers.items():
        values = [row[k] for k in ('prefill_tok_s', 'decode_tok_s', 'ttft_seconds_cold', 'warm')]
        if not all(type(v) in (int, float) and math.isfinite(v) and v > 0 for v in values):
            raise ValueError(f'Invalid Mini measurement at {target}')

    limit = tiers[262144]
    if (not isinstance(limit.get('actual_context_range'), str)
            or not limit['actual_context_range'].strip()):
        raise ValueError('Missing measured context range for the 256K tier')
    acceptance = limit.get('speculative_draft_acc_rate')
    if type(acceptance) not in (int, float) or not 0 <= acceptance <= 1:
        raise ValueError('Missing or invalid acceptance at the 256K tier')

    decay = {}
    for row in data['prefill_decay_curve_series']:
        x, y = row['accumulated_context'], row['prefill_tok_s']
        if (type(x) is not int or x <= 0 or x in decay
                or type(y) not in (float, int) or not math.isfinite(y) or y <= 0):
            raise ValueError('Bad or duplicate Mini decay measurement')
        decay[x] = y
    if len(decay) != 9:
        raise ValueError('Incomplete Mini decay series')
    return dict(sorted(tiers.items())), dict(sorted(decay.items()))


mini_file = studio_file.with_name('mac_mini_m5pro_production.json')
tiers, decay = mini_samples(json.loads(mini_file.read_text(encoding='utf-8')))
mac_mini_ctx = list(tiers)
mac_mini_ctx_k = [x / 1024 for x in tiers]
mac_mini_prefill = [row['prefill_tok_s'] for row in tiers.values()]
mac_mini_decode_speeds = [row['decode_tok_s'] for row in tiers.values()]
limit_range = tiers[262144]['actual_context_range']
limit_acceptance = tiers[262144]['speculative_draft_acc_rate']
CHART_DIR.mkdir(parents=True, exist_ok=True)


def chart_prefill_comparison():
    fig, ax = plt.subplots(figsize=(13, 7.5), dpi=300)

    # Plot Mac Studio lines (M2 Ultra 192GB)
    ax.plot([x/1024 for x in mac_studio_ctx], mac_studio_q8_dflash_prefill, 
            color='#5c3d99', marker='s', markersize=9, linewidth=2.6, 
            linestyle='--', label='Mac Studio (M2 Ultra 192GB) - Q8 MLX + DFlash (Batch 256)')
    ax.plot([x/1024 for x in mac_studio_ctx], mac_studio_q4_prefill, 
            color='#9370db', marker='^', markersize=9, linewidth=2.4, 
            linestyle=':', label='Mac Studio (M2 Ultra 192GB) - Q4 OptiQ (Batch 256)')

    # Plot Mac mini M5 Pro line (64GB)
    ax.plot(mac_mini_ctx_k, mac_mini_prefill, 
            color='#008080', marker='o', markersize=10, linewidth=3.2, 
            label='Mac mini (M5 Pro 64GB) - Q4_K_M (Batch 512)')

    # These ratios compare two different systems, not a controlled A/B test.
    def prefill_comparison(target):
        studio = mac_studio_q4_prefill[mac_studio_ctx.index(target)]
        mini = mac_mini_prefill[mac_mini_ctx.index(target)]
        return f'跨平台吞吐差 {mini / studio - 1:+.1%}\n({mini:.1f} vs {studio:.1f})'

    ax.annotate(prefill_comparison(8192),
                xy=(8, mac_mini_prefill[0]), xytext=(16, 400),
                arrowprops=dict(facecolor='#008080', shrink=0.08, width=1.5, headwidth=7),
                fontsize=11, fontweight='bold', color='#006666')

    ax.annotate(prefill_comparison(65536),
                xy=(64, mac_mini_prefill[2]), xytext=(72, 290),
                arrowprops=dict(facecolor='#008080', shrink=0.08, width=1.5, headwidth=7),
                fontsize=11, fontweight='bold', color='#006666')

    # Draw vertical separator for historical boundary (64K)
    ax.axvline(x=64, color='#ba3c3c', linestyle='-.', alpha=0.6, linewidth=1.8)
    ax.text(66, 405, '← 历史 Mac Studio 基准边界 (64K)\n→ Mac mini 补充档位 (128K-256K)',
            fontsize=11, color='#ba3c3c', fontweight='semibold')

    ax.set_title('Qwen 3.8 27B 硬件分立评测：Prefill 处理速度对比\n[分立数据集：Mac Studio M2 Ultra vs Mac mini M5 Pro]', 
                 fontsize=16, fontweight='bold', pad=15)
    ax.set_xlabel('目标上下文档位 (1K = 1,024 tokens)', fontsize=13, labelpad=10)
    ax.set_ylabel('Prefill 速度 (Tokens / Second)', fontsize=13, labelpad=10)
    ax.set_xticks([8, 16, 32, 64, 128, 192, 256])
    ax.set_xlim(0, 270)
    ax.set_ylim(80, 480)
    ax.grid(True, linestyle=':', alpha=0.6)
    ax.legend(frameon=True, facecolor='#f8f9fa', edgecolor='#cccccc', fontsize=11, loc='upper right')

    out_path = CHART_DIR / 'MacStudio_vs_MacMini_Prefill吞吐对比.png'
    try:
        fig.savefig(out_path)
    finally:
        plt.close(fig)
    print(f"Generated: {out_path}")


def chart_decode_comparison():
    fig, ax = plt.subplots(figsize=(13, 7.5), dpi=300)

    # Separate configurations, not paired AR/DFlash trials
    ax.plot([x/1024 for x in mac_studio_ctx], mac_studio_q8_dflash_decode, 
            color='#5c3d99', marker='s', markersize=9, linewidth=2.6, 
            linestyle='--', label='Mac Studio (M2 Ultra 192GB) - Q8 + DFlash 草稿')
    ax.plot([x/1024 for x in mac_studio_ctx], mac_studio_q4_decode, 
            color='#9370db', marker='^', markersize=9, linewidth=2.4, 
            linestyle=':', label='Mac Studio (M2 Ultra 192GB) - Q4 OptiQ 原生 AR')

    # Mac mini M5 Pro
    ax.plot(mac_mini_ctx_k, mac_mini_decode_speeds,
            color='#008080', marker='o', markersize=10, linewidth=3.2, 
            label='Mac mini (M5 Pro 64GB) - Q4_K_M + DFlash')

    ax.axvline(x=64, color='#ba3c3c', linestyle='-.', alpha=0.6, linewidth=1.8)
    ax.text(66, 37, '← Mac Studio 历史测点\n→ Mac mini 补充档位 (128K-256K)',
            fontsize=11, color='#ba3c3c', fontweight='semibold')

    mini, studio = mac_mini_decode_speeds[0], mac_studio_q4_decode[0]
    ax.annotate(f'8K 跨平台 {mini / studio:.2f}×\n{mini:.2f} / {studio:.2f}',
                xy=(8, mini), xytext=(19.5, 26.2),
                arrowprops=dict(facecolor='#008080', shrink=0.08, width=1.5, headwidth=7),
                fontsize=11, fontweight='bold', color='#006666')

    ax.annotate(f'256K 档 {mac_mini_decode_speeds[-1]:.2f} tok/s，草稿接受率 {limit_acceptance:.1%}\n实测区间 {limit_range}',
                xy=(256, mac_mini_decode_speeds[-1]), xytext=(138, 3),
                arrowprops=dict(facecolor='#008080', shrink=0.08, width=1.5, headwidth=7),
                fontsize=11, fontweight='bold', color='#006666')

    ax.set_title('Qwen 3.8 27B 硬件分立评测：Decode 生成速度对比\n[分立数据集：Mac Studio M2 Ultra vs Mac mini M5 Pro]', 
                 fontsize=16, fontweight='bold', pad=15)
    ax.set_xlabel('目标上下文档位 (1K = 1,024 tokens)', fontsize=13, labelpad=10)
    ax.set_ylabel('Decode 生成速度 (Tokens / Second)', fontsize=13, labelpad=10)
    ax.set_xticks([8, 16, 32, 64, 128, 192, 256])
    ax.set_xlim(0, 270)
    ax.set_ylim(0, 48)
    ax.grid(True, linestyle=':', alpha=0.6)
    ax.legend(frameon=True, facecolor='#f8f9fa', edgecolor='#cccccc', fontsize=11, loc='upper right')

    out_path = CHART_DIR / 'MacStudio_vs_MacMini_Decode生成速度对比.png'
    try:
        fig.savefig(out_path)
    finally:
        plt.close(fig)
    print(f"Generated: {out_path}")


def chart_mac_mini_ultra_long_and_kv_cache():
    fig = plt.figure(figsize=(16, 7), dpi=300)
    grid = fig.add_gridspec(2, 2)
    ax1 = fig.add_subplot(grid[0, 0])
    ax_decode = fig.add_subplot(grid[1, 0])
    ax2 = fig.add_subplot(grid[:, 1])

    # The 8K target is not the 10,240-token point in the decay series.
    ax1.plot(list(decay), list(decay.values()), color='#008080', marker='o', linewidth=2.8)
    ax1.set_xlabel('累计上下文 (tokens)', fontsize=12)
    ax1.set_ylabel('Prefill (tok/s)', color='#008080', fontsize=12)
    ax1.set_title('Mac mini M5 Pro：累计上下文与预填充速度', fontsize=14, fontweight='bold')
    ax1.grid(True, linestyle=':', alpha=0.5)

    ax_decode.plot(mac_mini_ctx_k, mac_mini_decode_speeds, color='#d95f02', marker='s', linewidth=2.6)
    ax_decode.set_xticks(mac_mini_ctx_k)
    ax_decode.set_xlabel('目标档位 (1K = 1,024 tokens)', fontsize=12)
    ax_decode.set_ylabel('Decode (tok/s)', color='#d95f02', fontsize=12)
    ax_decode.set_title(f'256K 档实测区间：{limit_range}', fontsize=13, fontweight='bold')
    ax_decode.grid(True, linestyle=':', alpha=0.5)

    # The companion report explicitly labels 128K and 192K cold TTFT as estimates.
    ttft_targets = [65536, 131072, 196608, 262144]
    categories = ['64K', '128K', '192K', '256K']
    cold_ttft = [tiers[t]['ttft_seconds_cold'] for t in ttft_targets]
    warm_ttft = [tiers[t]['warm'] for t in ttft_targets]
    x = np.arange(len(categories))
    width = 0.35

    rects1 = ax2.bar(x - width/2, cold_ttft, width, label='冷启动 TTFT (无缓存)', color='#e74c3c', alpha=0.85)
    rects2 = ax2.bar(x + width/2, warm_ttft, width, label='多轮前缀缓存 TTFT', color='#27ae60', alpha=0.85)

    ax2.set_ylabel('首 Token 延迟 TTFT (秒, 对数刻度)', fontsize=12)
    ax2.set_yscale('log')
    ax2.set_title('冷启动与前缀缓存的首字延迟\n128K、192K 冷启动为估算值', fontsize=14, fontweight='bold')
    ax2.set_xticks(x)
    ax2.set_xticklabels(categories, fontsize=11)
    ax2.set_ylim(top=max(cold_ttft) * 5)
    ax2.legend(frameon=True, facecolor='#ffffff', loc='upper left', fontsize=10)
    ax2.grid(True, axis='y', linestyle=':', alpha=0.5)

    # Value tags on top of bars
    for rect in rects1:
        h = rect.get_height()
        ax2.annotate(f'{h:.0f}s\n(~{h/60:.1f}m)', xy=(rect.get_x() + rect.get_width()/2, h),
                     xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=9, fontweight='bold')
    for rect in rects2:
        h = rect.get_height()
        ax2.annotate(f'{h:.1f}s', xy=(rect.get_x() + rect.get_width()/2, h),
                     xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=9, fontweight='bold', color='#1b5e20')

    out_path = CHART_DIR / 'MacMini_M5Pro_超长上下文衰减与KVCache加速.png'
    try:
        fig.savefig(out_path)
    finally:
        plt.close(fig)
    print(f"Generated: {out_path}")


if __name__ == '__main__':
    chart_prefill_comparison()
    chart_decode_comparison()
    chart_mac_mini_ultra_long_and_kv_cache()
    print("All split hardware charts generated successfully!")
