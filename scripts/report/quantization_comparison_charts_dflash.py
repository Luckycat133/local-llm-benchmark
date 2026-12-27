"""DFlash and Bonsai chart builders for quantization comparison reports."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

try:
    import scripts.report.quantization_comparison_charts as _parent
except ModuleNotFoundError:
    import quantization_comparison_charts as _parent

DATA_OUT = _parent.DATA_OUT
DFLASH_COLORS = _parent.DFLASH_COLORS
DFLASH_RUNS = _parent.DFLASH_RUNS
Q8_DATA_OUT = _parent.Q8_DATA_OUT
Q8_OUT = _parent.Q8_OUT
ROOT = _parent.ROOT
events = _parent.events
frame = _parent.frame
read = _parent.read
save = _parent.save

def dflash_data():
    cross_quant = []
    q8_long = []
    for model, run_id in DFLASH_RUNS.items():
        run = ROOT / 'runs' / run_id
        state = json.loads(read(run / 'state.json'))
        score = json.loads(read(run / 'score.json'))
        assert state.get('status') == 'complete' and state.get('worker_finished') is True
        assert score.get('passed') is True
        if model == 'Q8 MLX':
            targets = score['targets']
            assert len(targets) == 4 and all(row['passed'] for row in targets)
            terminal = [row for row in events(run/'results.jsonl')
                        if row.get('event') == 'case_end' and row.get('target', 0) > 0]
            by_case = {(row['target'], row['arm']): row for row in terminal}
            for row in targets:
                assert all(row['checks'][key] for key in (
                    'both_terminal', 'actual_prompt_in_range', 'cold_kv', 'token_parity',
                    'token_count_matches', 'output_integrity', 'draft_rounds_observed',
                    'accepted_drafts_observed'))
                metrics = dict(row['metrics'])
                metrics['end_to_end_speedup'] = (
                    by_case[(row['target'], 'ar')]['wall_seconds'] /
                    by_case[(row['target'], 'dflash')]['wall_seconds'])
                q8_long.append(dict(metrics, target=row['target'], run_id=run_id))
            metrics = next(row['metrics'] for row in targets if row['target'] == 8192)
        else:
            assert score['dflash_compatibility_passed'] is True
            assert all(score['checks'][key] for key in (
                'both_present', 'both_terminal', 'actual_prompt_8k', 'cold_kv',
                'token_parity', 'token_count_matches', 'draft_rounds_observed',
                'accepted_drafts_observed'))
            metrics = score['metrics']
        cross_quant.append(dict(metrics, model=model, run_id=run_id))
    assert [row['target'] for row in q8_long] == [8192, 16384, 32768, 65536]
    return cross_quant, q8_long


def dflash_cross_quant_speed(data):
    order = ['Q2', 'Q4 OptiQ', 'Bonsai', 'Q8 MLX']
    rows = [next(row for row in data if row['model'] == model) for model in order]
    fig = frame('DFlash2 跨量化生成速度', '8K 冷输入 · 官方采样 · Prefill 256 · 并发 1 · 无 KV 量化')
    ax = fig.add_axes([.09, .24, .84, .56])
    xs = list(range(len(rows)))
    ar = [row['ar_decode_tok_s'] for row in rows]
    accelerated = [row['dflash_decode_tok_s'] for row in rows]
    ax.plot(xs, ar, color='#b6a6d7', marker='o', markersize=12, linewidth=3.5,
            label='原生 AR', zorder=3)
    ax.plot(xs, accelerated, color='#6f49ba', marker='o', markersize=12, linewidth=3.5,
            label='DFlash2', zorder=3)
    for x, row in zip(xs, rows):
        ar_y = row['ar_decode_tok_s']
        dflash_y = row['dflash_decode_tok_s']
        ar_offset = -1.45 if abs(ar_y-dflash_y) < 5 else .9
        ax.text(x, ar_y+ar_offset, f'{ar_y:.1f}', ha='center',
                va='bottom' if ar_offset > 0 else 'top', fontsize=17,
                fontweight='bold', color='#645770')
        ax.text(x, dflash_y+.9, f'{dflash_y:.1f}', ha='center', va='bottom',
                fontsize=17, fontweight='bold', color='#51308d')
        change = (row['decode_speedup']-1)*100
        badge_color = '#3f7d65' if change > 0 else '#a34f5d'
        ax.text(x, 49.0, f'{change:+.1f}%', ha='center', va='center', fontsize=18,
                fontweight='bold', color=badge_color,
                bbox={'boxstyle':'round,pad=.28', 'fc':'#f7f3fa', 'ec':badge_color, 'lw':1.2})
    ax.set_ylim(8, 53)
    ax.set_xticks(xs, order, fontsize=19)
    ax.set_ylabel('生成 token / 秒 · 越高越好', labelpad=14)
    ax.tick_params(axis='y', labelsize=17)
    ax.grid(axis='y', color='#e9e4ef', linewidth=.8)
    ax.set_axisbelow(True)
    ax.spines[['top', 'right']].set_visible(False)
    ax.spines[['left', 'bottom']].set_color('#c2b8cf')
    fig.legend(handles=[plt.Line2D([0],[0], color='#b6a6d7', marker='o', lw=3.5, label='原生 AR'),
                        plt.Line2D([0],[0], color='#6f49ba', marker='o', lw=3.5, label='DFlash2')],
               loc='upper center', bbox_to_anchor=(.5,.845), ncol=2,
               frameon=False, fontsize=16)
    fig.text(.065, .15, '结论：低位量化不自动等于 DFlash 更快；收益取决于草稿接受率和批量验证内核。',
             fontsize=16, color='#5c496b', fontweight='bold')
    fig.text(.065, .105, 'Q2 / Q4 / Bonsai 固定输出 1024 token；Q8 自然结束于 1276 token。每个模型内部 AR 与 DFlash 逐 token 一致。',
             fontsize=13, color='#857b90')
    fig.text(.065, .065, 'Q4 为 OptiQ 混合 4/8-bit 权重经标准 MLX-VLM DFlash 路径，不代表 OptiQ 原生引擎或所有 Q4 实现。',
             fontsize=13, color='#857b90')
    fig.text(.065, .03, '2026-10-04 · 数值均来自完整终态与独立评分。', fontsize=12, color='#857b90')
    save(fig, 'DFlash跨量化生成速度.png')


def dflash_efficiency(data):
    order = ['Q2', 'Q4 OptiQ', 'Bonsai', 'Q8 MLX']
    rows = [next(row for row in data if row['model'] == model) for model in order]
    fig = frame('DFlash2 接受效率', '为什么相同草稿头在不同量化上表现不同')
    ax = fig.add_axes([.09, .25, .82, .53])
    xs = list(range(len(rows)))
    acceptance = [row['acceptance_rate']*100 for row in rows]
    committed = [row['completion_tokens_per_round'] for row in rows]
    bars_ = ax.bar(xs, acceptance, width=.56,
                   color=[DFLASH_COLORS[model] for model in order], alpha=.9)
    for bar, value in zip(bars_, acceptance):
        ax.text(bar.get_x()+bar.get_width()/2, value+2.0, f'{value:.1f}%',
                ha='center', fontsize=19, fontweight='bold', color='#3f3150')
    ax.set_ylim(0, 108)
    ax.set_ylabel('草稿接受率', labelpad=14)
    ax.set_yticks([0,20,40,60,80,100], [f'{v}%' for v in [0,20,40,60,80,100]])
    ax.set_xticks(xs, order, fontsize=19)
    ax.tick_params(axis='y', labelsize=17)
    ax.grid(axis='y', color='#e9e4ef', linewidth=.8)
    ax.set_axisbelow(True)
    ax.spines[['top', 'right']].set_visible(False)
    ax.spines[['left', 'bottom']].set_color('#c2b8cf')
    ax2 = ax.twinx()
    ax2.plot(xs, committed, color='#db7c36', marker='o', markersize=11, linewidth=3.2,
             label='每轮实际完成 token')
    for x, value in zip(xs, committed):
        ax2.text(x, value-.32, f'{value:.2f}', ha='center', va='top', fontsize=17,
                 fontweight='bold', color='#9b4f1d')
    ax2.set_ylim(0, 5.4)
    ax2.set_ylabel('每轮实际完成 token', labelpad=14, color='#9b4f1d')
    ax2.tick_params(axis='y', labelsize=17, colors='#9b4f1d')
    ax2.spines['top'].set_visible(False)
    ax2.spines['right'].set_color('#d6a27e')
    fig.legend(handles=[Patch(color='#8057ce', label='草稿接受率'),
                        plt.Line2D([0],[0], color='#db7c36', marker='o', lw=3,
                                   label='每轮实际完成 token')],
               loc='upper center', bbox_to_anchor=(.5,.855), ncol=2, frameon=False, fontsize=16)
    fig.text(.065, .15, 'Q2：接受率低，草稿开销无法摊薄。Q8：接受率最高，单轮兑现最多，因此加速最大。',
             fontsize=16, color='#5c496b', fontweight='bold')
    fig.text(.065, .105, 'Q4 接受率并不低但仍变慢，说明主要瓶颈在这条 MLX-VLM 混合量化批量验证路径，而不是答案不一致。',
             fontsize=13, color='#857b90')
    fig.text(.065, .065, 'Bonsai 的自定义量化内核能摊薄草稿成本，因此获得约 24.7% Decode 提升。',
             fontsize=13, color='#857b90')
    save(fig, 'DFlash跨量化接受效率.png')


def dflash_q8_long_context(data):
    fig = frame('Q8 · DFlash2 长上下文表现', '8K–64K 冷输入 · 每档独立 KV · 输出完整 · AR 与 DFlash 逐 token 一致')
    ax = fig.add_axes([.09, .25, .58, .53])
    xs = [row['target'] for row in data]
    ar = [row['ar_decode_tok_s'] for row in data]
    accelerated = [row['dflash_decode_tok_s'] for row in data]
    ax.plot(xs, ar, color='#b6a6d7', marker='o', markersize=10, linewidth=3.2, label='原生 AR')
    ax.plot(xs, accelerated, color='#6f49ba', marker='o', markersize=10, linewidth=3.2, label='DFlash2')
    for x, a, d in zip(xs, ar, accelerated):
        ax.text(x, a-1.3, f'{a:.1f}', ha='center', va='top', fontsize=16, color='#645770')
        ax.text(x, d+1.0, f'{d:.1f}', ha='center', va='bottom', fontsize=16,
                fontweight='bold', color='#51308d')
    ax.set_xscale('log', base=2)
    ax.set_xticks(xs, ['8K','16K','32K','64K'])
    ax.set_ylim(10, 46)
    ax.set_ylabel('生成 token / 秒 · 越高越好', labelpad=14)
    ax.tick_params(axis='both', labelsize=18)
    ax.grid(axis='y', color='#e9e4ef', linewidth=.8)
    ax.set_axisbelow(True)
    ax.spines[['top','right']].set_visible(False)
    ax.spines[['left','bottom']].set_color('#c2b8cf')
    ax.legend(loc='upper right', frameon=False, fontsize=16)
    side = fig.add_axes([.72, .27, .22, .48])
    side.axis('off')
    side.text(0, .96, 'Decode 加速倍数', fontsize=20, fontweight='bold', color='#403277')
    for i, row in enumerate(data):
        y = .78-i*.2
        side.text(0, y, f"{row['target']//1024}K", fontsize=17, color='#756983')
        side.text(.34, y, f"{row['decode_speedup']:.2f}×", fontsize=25,
                  fontweight='bold', color='#6f49ba')
        side.text(.72, y+.01, f"端到端 {row.get('end_to_end_speedup', float('nan')):.2f}×"
                  if 'end_to_end_speedup' in row else '', fontsize=12, color='#857b90')
    fig.text(.065, .15, '上下文越长，Prefill 占比越高：Decode 仍有 1.70×–2.22×，但端到端收益从 1.60×降到 1.11×。',
             fontsize=16, color='#5c496b', fontweight='bold')
    fig.text(.065, .105, 'DFlash 不加速 Prefill；峰值 MLX 内存相对 AR 增加约 1.52 / 2.34 / 3.74 / 6.59 GB。',
             fontsize=13, color='#857b90')
    fig.text(.065, .065, '已验证到 64K，不外推 128K 或并发吞吐。', fontsize=13, color='#857b90')
    save(fig, 'Q8-DFlash长上下文.png', Q8_OUT)


def dflash_q8_table(data):
    fig = frame('Q8 · DFlash2 长上下文数据表', '正式配对结果 · 8K–64K 冷输入 · 独立评分 4/4 通过')
    ax = fig.add_axes([.055, .25, .89, .53])
    ax.axis('off')
    columns = ['上下文', '原生 AR\ntok/s', 'DFlash2\ntok/s', 'Decode\n加速', '端到端\n加速',
               '接受率', '额外峰值\nMLX 内存']
    rows = []
    for row in data:
        extra_memory = row['dflash_peak_memory_gb'] - row['ar_peak_memory_gb']
        rows.append([
            f"{row['target']//1024}K",
            f"{row['ar_decode_tok_s']:.2f}",
            f"{row['dflash_decode_tok_s']:.2f}",
            f"{row['decode_speedup']:.2f}×",
            f"{row['end_to_end_speedup']:.2f}×",
            f"{row['acceptance_rate']*100:.2f}%",
            f"+{extra_memory:.2f} GB",
        ])
    table = ax.table(cellText=rows, colLabels=columns, cellLoc='center', colLoc='center',
                     loc='center', bbox=[0, 0, 1, 1],
                     colWidths=[.11,.14,.14,.14,.14,.14,.19])
    table.auto_set_font_size(False)
    table.set_fontsize(17)
    for (r, c), cell in table.get_celld().items():
        cell.set_edgecolor('white')
        cell.set_linewidth(2.0)
        if r == 0:
            cell.set_facecolor('#6f49ba')
            cell.get_text().set_color('white')
            cell.get_text().set_fontweight('bold')
            cell.get_text().set_fontsize(16)
        else:
            cell.set_facecolor('#f2edf8' if r % 2 else '#e6dcf2')
            cell.get_text().set_color('#40364c')
            if c in (0, 3, 4):
                cell.get_text().set_fontweight('bold')
                cell.get_text().set_color('#5c37a3')
    fig.text(.065, .16, 'Decode 提升随上下文增长从 2.22×降到 1.70×；端到端提升从 1.60×降到 1.11×。',
             fontsize=16, color='#5c496b', fontweight='bold')
    fig.text(.065, .11, 'DFlash 不缩短 Prefill；上下文越长，Prefill 在总耗时中的占比越高。',
             fontsize=14, color='#857b90')
    fig.text(.065, .065, '全部输出自然结束并通过 128 行完整性检查；AR 与 DFlash 逐 token 一致。',
             fontsize=13, color='#857b90')
    save(fig, 'Q8-DFlash长上下文数据表.png', Q8_OUT)


def write_dflash_csv(cross_quant, q8_long):
    cross_fields = ['model','actual_prompt_tokens','actual_output_tokens','ar_decode_tok_s',
                    'dflash_decode_tok_s','decode_speedup','end_to_end_speedup','acceptance_rate',
                    'completion_tokens_per_round','ar_peak_memory_gb','dflash_peak_memory_gb','run_id']
    DATA_OUT.mkdir(parents=True, exist_ok=True)
    with (DATA_OUT/'DFlash跨量化数据.csv').open('w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=cross_fields, extrasaction='ignore')
        writer.writeheader(); writer.writerows(cross_quant)
    long_fields = ['target','actual_prompt_tokens','actual_output_tokens','ar_prefill_tok_s',
                   'dflash_prefill_tok_s','ar_decode_tok_s','dflash_decode_tok_s','decode_speedup',
                   'end_to_end_speedup','acceptance_rate','completion_tokens_per_round',
                   'ar_peak_memory_gb','dflash_peak_memory_gb','run_id']
    Q8_DATA_OUT.mkdir(parents=True, exist_ok=True)
    with (Q8_DATA_OUT/'Q8-DFlash长上下文数据.csv').open('w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=long_fields, extrasaction='ignore')
        writer.writeheader(); writer.writerows(q8_long)


def bonsai_repeat_checks(data, sources):
    def read_repeat(path):
        return read(path, sources)

    def events_repeat(path):
        return [json.loads(line) for line in read_repeat(path).splitlines()]

    repeats=[]
    repeat_id='bonsai-speed-16k-repeat-20261002-1538'
    repeat_run=ROOT/'runs'/repeat_id
    if (repeat_run/'state.json').exists():
        state=json.loads(read_repeat(repeat_run/'state.json'))
        if state.get('worker_finished'):
            original=next(r for r in data if r['display_model']=='Bonsai' and r['target']==16384)
            original_run=ROOT/'runs'/original['run_id']
            config=json.loads(read_repeat(repeat_run/'config.snapshot.json'))
            prior_config=json.loads(read_repeat(original_run/'config.snapshot.json'))
            for field in ('model_path','sampler','seed','prefill_step_size','metal_submission','thinking_budget','mtp','cache_scope','script_sha256'):
                assert config[field]==prior_config[field]
            env=json.loads(read_repeat(repeat_run/'environment.json'))
            prior_env=json.loads(read_repeat(original_run/'environment.json'))
            assert env['weight_sha256']==prior_env['weight_sha256'] and env['versions']==prior_env['versions']
            assert read_repeat(repeat_run/'raw/16384.prompt.txt')==read_repeat(original_run/'raw/16384.prompt.txt')
            cases=[r for r in events_repeat(repeat_run/'results.jsonl') if r.get('event')=='case_end']
            assert len(cases)==1
            row=cases[0]
            tokens=events_repeat(repeat_run/'raw/16384.tokens.jsonl')
            assert row['finish_reason']=='stop' and len(tokens)==row['actual_output_tokens'] and tokens[-1]['done']
            assert row['actual_prompt_tokens']==16384 and row['cached_tokens']==0
            for speed,duration,count in [('prefill_tok_s','prefill_seconds','actual_prompt_tokens'),('decode_tok_s','decode_seconds','actual_output_tokens')]:
                assert abs(row[speed]-row[count]/row[duration])<1e-6
            response=read_repeat(repeat_run/'raw/16384.response.txt')
            assert response==read_repeat(original_run/'raw/16384.response.txt')
            body=response.split('</think>')[-1].strip()
            assert body.splitlines()==[f'{i:03d} | RETAIN' for i in range(1,129)] and not row['output_integrity']
            repeats.append({'model':'Bonsai','target':16384,'run_id':repeat_id,
                'prefill_tok_s':row['prefill_tok_s'],'decode_tok_s':row['decode_tok_s'],
                'prefill_change_percent':100*(row['prefill_tok_s']/original['prefill_tok_s']-1),
                'decode_change_percent':100*(row['decode_tok_s']/original['decode_tok_s']-1),
                'same_prompt_weights_config_and_response':True,'output_integrity':False,
                'classification':'natural stop; all numbered lines present, ROW prefix absent',
                'primary_curve_policy':'retain original single-run point; repeat is verification, not replacement'})
    return repeats
