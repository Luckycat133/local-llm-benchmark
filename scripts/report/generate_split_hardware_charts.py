#!/usr/bin/env python3
"""
Generate split-hardware benchmark charts:
- Dataset 1: Mac Studio (Apple M2 Ultra 192GB, Batch 256)
- Dataset 2: Mac mini (Apple M5 Pro 64GB, Batch 512)
"""
import os
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

# Styling configuration
plt.rcParams.update({
    'font.family': ['PingFang SC', 'Arial Unicode MS', 'Heiti TC', 'sans-serif'],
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
CHART_DIR.mkdir(parents=True, exist_ok=True)

# Hardware Datasets Definition
# 1. Mac Studio M2 Ultra (192GB, Batch 256)
mac_studio_ctx = [8192, 16384, 32768, 65536]
mac_studio_ctx_labels = ['8K', '16K', '32K', '64K']
mac_studio_q4_prefill = [215.80, 206.18, 224.43, 168.71]
mac_studio_q4_decode = [12.89, 15.35, 21.78, 15.24]
mac_studio_q8_dflash_prefill = [252.14, 244.16, 217.82, 186.85]
mac_studio_q8_dflash_decode = [41.36, 38.23, 33.78, 26.70]

# 2. Mac mini M5 Pro (64GB, Batch 512)
mac_mini_ctx = [2048, 8192, 32768, 65536, 98304, 131072, 163840, 196608, 213000]
mac_mini_ctx_k = [x / 1024 for x in mac_mini_ctx]
mac_mini_prefill = [488.1, 363.4, 287.3, 231.2, 197.0, 171.7, 151.1, 133.8, 126.8]

mac_mini_decode_tiers = [8192, 32768, 65536, 131072, 196608, 213000]
mac_mini_decode_speeds = [30.87, 19.13, 16.11, 12.49, 10.16, 8.12]


def chart_prefill_comparison():
    fig, ax = plt.subplots(figsize=(13, 7.5), dpi=300)

    # Plot Mac Studio lines (M2 Ultra 192GB)
    ax.plot([x/1024 for x in mac_studio_ctx], mac_studio_q8_dflash_prefill, 
            color='#5c3d99', marker='s', markersize=9, linewidth=2.6, 
            linestyle='--', label='Mac Studio (M2 Ultra 192GB) - Q8 MLX (Batch 256)')
    ax.plot([x/1024 for x in mac_studio_ctx], mac_studio_q4_prefill, 
            color='#9370db', marker='^', markersize=9, linewidth=2.4, 
            linestyle=':', label='Mac Studio (M2 Ultra 192GB) - Q4 OptiQ (Batch 256)')

    # Plot Mac mini M5 Pro line (64GB)
    ax.plot(mac_mini_ctx_k, mac_mini_prefill, 
            color='#008080', marker='o', markersize=10, linewidth=3.2, 
            label='Mac mini (M5 Pro 64GB) - Q4_K_M (Batch 512, 实测延伸至256K)')

    # Add speedup annotations
    ax.annotate('+68.4% 吞吐提升\n(363.4 vs 215.8)', 
                xy=(8, 363.4), xytext=(12, 420),
                arrowprops=dict(facecolor='#008080', shrink=0.08, width=1.5, headwidth=7),
                fontsize=11, fontweight='bold', color='#006666')

    ax.annotate('+37.0% 吞吐提升\n(231.2 vs 168.7)', 
                xy=(64, 231.2), xytext=(72, 290),
                arrowprops=dict(facecolor='#008080', shrink=0.08, width=1.5, headwidth=7),
                fontsize=11, fontweight='bold', color='#006666')

    # Draw vertical separator for historical boundary (64K)
    ax.axvline(x=64, color='#ba3c3c', linestyle='-.', alpha=0.6, linewidth=1.8)
    ax.text(66, 450, '← 历史 Mac Studio 基准边界 (64K)\n→ Mac mini M5 Pro 补充超长区间 (128K-256K)', 
            fontsize=11, color='#ba3c3c', fontweight='semibold')

    ax.set_title('Qwen 3.8 27B 硬件分立评测：Prefill 处理速度对比\n[分立数据集：Mac Studio M2 Ultra vs Mac mini M5 Pro]', 
                 fontsize=16, fontweight='bold', pad=15)
    ax.set_xlabel('上下文长度 (Context Length, K tokens)', fontsize=13, labelpad=10)
    ax.set_ylabel('Prefill 速度 (Tokens / Second)', fontsize=13, labelpad=10)
    ax.set_xlim(0, 230)
    ax.set_ylim(80, 520)
    ax.grid(True, linestyle=':', alpha=0.6)
    ax.legend(frameon=True, facecolor='#f8f9fa', edgecolor='#cccccc', fontsize=11, loc='upper right')

    out_path = CHART_DIR / 'MacStudio_vs_MacMini_Prefill吞吐对比.png'
    fig.savefig(out_path)
    plt.close(fig)
    print(f"Generated: {out_path}")


def chart_decode_comparison():
    fig, ax = plt.subplots(figsize=(13, 7.5), dpi=300)

    # Mac Studio AR vs DFlash
    ax.plot([x/1024 for x in mac_studio_ctx], mac_studio_q8_dflash_decode, 
            color='#5c3d99', marker='s', markersize=9, linewidth=2.6, 
            linestyle='--', label='Mac Studio (M2 Ultra 192GB) - Q8 + DFlash 草稿')
    ax.plot([x/1024 for x in mac_studio_ctx], mac_studio_q4_decode, 
            color='#9370db', marker='^', markersize=9, linewidth=2.4, 
            linestyle=':', label='Mac Studio (M2 Ultra 192GB) - Q4 OptiQ 原生 AR')

    # Mac mini M5 Pro
    ax.plot([x/1024 for x in mac_mini_decode_tiers], mac_mini_decode_speeds, 
            color='#008080', marker='o', markersize=10, linewidth=3.2, 
            label='Mac mini (M5 Pro 64GB) - Q4_K_M + DFlash (实测延伸至256K)')

    ax.axvline(x=64, color='#ba3c3c', linestyle='-.', alpha=0.6, linewidth=1.8)
    ax.text(66, 38, '← Mac Studio 历史测点\n→ Mac mini M5 Pro 补充超长区间 (128K-256K)', 
            fontsize=11, color='#ba3c3c', fontweight='semibold')

    ax.annotate('8K 投机加速 2.39x\n(30.87 vs 12.89)', 
                xy=(8, 30.87), xytext=(15, 33),
                arrowprops=dict(facecolor='#008080', shrink=0.08, width=1.5, headwidth=7),
                fontsize=11, fontweight='bold', color='#006666')

    ax.annotate('213K+ 极限上下文仍维持 8.12 tok/s\n(草稿接受率 42.1%)', 
                xy=(208, 8.12), xytext=(125, 4),
                arrowprops=dict(facecolor='#008080', shrink=0.08, width=1.5, headwidth=7),
                fontsize=11, fontweight='bold', color='#006666')

    ax.set_title('Qwen 3.8 27B 硬件分立评测：Decode 生成速度对比\n[分立数据集：Mac Studio M2 Ultra vs Mac mini M5 Pro]', 
                 fontsize=16, fontweight='bold', pad=15)
    ax.set_xlabel('上下文长度 (Context Length, K tokens)', fontsize=13, labelpad=10)
    ax.set_ylabel('Decode 生成速度 (Tokens / Second)', fontsize=13, labelpad=10)
    ax.set_xlim(0, 230)
    ax.set_ylim(0, 48)
    ax.grid(True, linestyle=':', alpha=0.6)
    ax.legend(frameon=True, facecolor='#f8f9fa', edgecolor='#cccccc', fontsize=11, loc='upper right')

    out_path = CHART_DIR / 'MacStudio_vs_MacMini_Decode生成速度对比.png'
    fig.savefig(out_path)
    plt.close(fig)
    print(f"Generated: {out_path}")


def chart_mac_mini_ultra_long_and_kv_cache():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 7), dpi=300)

    # Panel 1: Prefill & Decode decay across ultra-long context
    ax1_twin = ax1.twinx()
    p1 = ax1.plot(mac_mini_ctx_k, mac_mini_prefill, color='#008080', marker='o', linewidth=2.8, label='Prefill 吞吐 (tok/s)')
    p2 = ax1_twin.plot([x/1024 for x in mac_mini_decode_tiers], mac_mini_decode_speeds, color='#d95f02', marker='s', linewidth=2.6, linestyle='--', label='Decode 速度 (tok/s)')
    
    ax1.set_xlabel('上下文长度 (K tokens)', fontsize=12)
    ax1.set_ylabel('Prefill 吞吐 (tok/s)', color='#008080', fontsize=12)
    ax1_twin.set_ylabel('Decode 速度 (tok/s)', color='#d95f02', fontsize=12)
    ax1.set_title('Mac mini (M5 Pro 64GB) 全程上下文衰减曲线\n(2K → 251.6K tokens)', fontsize=14, fontweight='bold')
    ax1.grid(True, linestyle=':', alpha=0.5)

    lines = p1 + p2
    labels = [l.get_label() for l in lines]
    ax1.legend(lines, labels, loc='center right', frameon=True, facecolor='#ffffff')

    # Panel 2: Cold start TTFT vs Warm Cache TTFT (Log scale)
    categories = ['64K 档位', '128K 档位', '192K 档位', '256K 极限档 (215K)']
    cold_ttft = [283.46, 763.38, 1469.42, 1698.0]
    warm_ttft = [9.99, 11.81, 17.10, 20.97]
    x = np.arange(len(categories))
    width = 0.35

    rects1 = ax2.bar(x - width/2, cold_ttft, width, label='冷启动 TTFT (无缓存)', color='#e74c3c', alpha=0.85)
    rects2 = ax2.bar(x + width/2, warm_ttft, width, label='多轮前缀缓存 TTFT (命中率>98.7%)', color='#27ae60', alpha=0.85)

    ax2.set_ylabel('首 Token 延迟 TTFT (秒, 对数刻度)', fontsize=12)
    ax2.set_yscale('log')
    ax2.set_title('KV Cache 常驻对首字延迟的压制收益\n(累计复用 664 万 tokens，省时 12.3 小时)', fontsize=14, fontweight='bold')
    ax2.set_xticks(x)
    ax2.set_xticklabels(categories, fontsize=11)
    ax2.legend(frameon=True, facecolor='#ffffff', loc='upper left')
    ax2.grid(True, axis='y', linestyle=':', alpha=0.5)

    # Value tags on top of bars
    for rect in rects1:
        h = rect.get_height()
        ax2.annotate(f'{int(h)}s\n(~{h/60:.1f}m)', xy=(rect.get_x() + rect.get_width()/2, h),
                     xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=9, fontweight='bold')
    for rect in rects2:
        h = rect.get_height()
        ax2.annotate(f'{h:.1f}s', xy=(rect.get_x() + rect.get_width()/2, h),
                     xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=9, fontweight='bold', color='#1b5e20')

    out_path = CHART_DIR / 'MacMini_M5Pro_超长上下文衰减与KVCache加速.png'
    fig.savefig(out_path)
    plt.close(fig)
    print(f"Generated: {out_path}")


if __name__ == '__main__':
    chart_prefill_comparison()
    chart_decode_comparison()
    chart_mac_mini_ultra_long_and_kv_cache()
    print("All split hardware charts generated successfully!")
