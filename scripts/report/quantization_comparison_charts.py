#!/usr/bin/env python3
"""Static figures from immutable local evidence; no model requests."""
import hashlib
import csv
import json
import math
from pathlib import Path
import re
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Rectangle

REPORT_DIR = Path(__file__).resolve().parent
if str(REPORT_DIR) not in sys.path:
    sys.path.insert(0, str(REPORT_DIR))
import chart_theme  # noqa: E402
BENCH_DIR = Path(__file__).resolve().parents[1] / 'benchmark'
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))
import dflash_common  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT_ROOT = ROOT / 'artifacts/Qwen3.8量化对比'
OUT = OUT_ROOT / '图表'
DATA_OUT = OUT_ROOT / '数据与复现' / '数据'
Q8_ROOT = ROOT / 'artifacts/Qwen3.8-Q8完整评测'
Q8_OUT = Q8_ROOT / '图表'
Q8_DATA_OUT = Q8_ROOT / '数据与复现' / '数据'
MODELS = ['Bonsai', 'Q2', 'Q4 OptiQ', 'Q8 MLX']
COLORS = ['#403277', '#b6a6d7', '#8057ce', '#b85ab2']
RUNS = {
    'Bonsai': ['bonsai-speed-remainder-default-metal-20261002-1407', 'bonsai-speed-remainder-16k-20261002-1518'],
    'Q2': ['q2-speed-remainder-default-metal-20261002-1407', 'q2-speed-remainder-16k-20261002-1518'],
    'Q4 OptiQ': ['qwen-q4-optiq-speed-20261002-0953', 'q4-speed-remainder-20261002-110447', 'q4-speed-remainder-20261002-123214', 'q4-speed-remainder-16k-20261002-1518'],
    'Q8 MLX': ['q8-speed-remainder-20261002-110447', 'q8-speed-remainder-20261002-123214', 'q8-speed-remainder-16k-20261002-1518'],
}
SOURCES = {}

DFLASH_RUNS = {
    'Q2': 'qwen38-q2-dflash2-bounded-20261004-2228',
    'Q4 OptiQ': 'qwen38-q4-optiq-dflash2-bounded-20261004-2228',
    'Bonsai': 'qwen38-bonsai-dflash2-bounded-20261004-2235',
    'Q8 MLX': 'qwen38-q8-dflash2-long-context-20261004-134109',
}
DFLASH_COLORS = {
    'Q2': '#b6a6d7',
    'Q4 OptiQ': '#8057ce',
    'Bonsai': '#403277',
    'Q8 MLX': '#b85ab2',
}


def read(path, sources=None):
    ledger = SOURCES if sources is None else sources
    ledger[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return path.read_text()


def events(path):
    return [json.loads(line) for line in read(path).splitlines()]


def normalize():
    output = []
    for model, runs in RUNS.items():
        for run_id in runs:
            run = ROOT / 'runs' / run_id
            if not (run / 'environment.json').exists() or not (run / 'results.jsonl').exists():
                continue
            state = json.loads(read(run / 'state.json'))
            snapshot = json.loads(read(run / 'config.snapshot.json'))
            environment = json.loads(read(run / 'environment.json'))
            # Q8's later MTP interruption left a stale child state; preceding
            # OFF cases have their own terminal/raw evidence and remain valid.
            if not state.get('worker_finished'):
                if run_id == 'q8-speed-remainder-20261002-110447':
                    read(ROOT/'runs/quantization-speed-queue-20261002-110447/runtime-incident-mtp.json')
                else:
                    assert snapshot.get('metal_submission') in ('default', 'MLX defaults; no Bonsai repair caps')
            for line, row in enumerate(events(run / 'results.jsonl'), 1):
                if row.get('event') != 'case_end' or row.get('mtp_depth', 0) != 0:
                    continue
                target = row['actual_prompt_tokens']
                name = f'{target}-mtp0' if 'mtp_depth' in row else str(target)
                rows = dflash_common.parse_retain_rows(read(run / 'raw' / f'{name}.response.txt'))
                passed = rows == list(dflash_common.EXPECTED_RETAIN_ROWS)
                assert passed == row['output_integrity']
                assert row['finish_reason'] == 'stop'
                assert abs(row['prefill_tok_s'] - target / row['prefill_seconds']) < 1e-6
                assert abs(row['decode_tok_s'] - row['actual_output_tokens'] / row['decode_seconds']) < 1e-6
                token_file = run / 'raw' / f'{name}.tokens.jsonl'
                if token_file.exists():
                    token_rows = events(token_file)
                    assert len(token_rows) == row['actual_output_tokens'] and token_rows[-1]['done']
                output.append(dict(row, display_model=model, run_id=run_id, source_line=line,
                                   source_path=f'runs/{run_id}/results.jsonl', independently_valid_output=passed))
                output[-1]['identity'] = {k:snapshot.get(k) for k in ['revision','quantization','backend','sampler','prefill_step_size',
                    'metal_max_ops_per_buffer','metal_max_mb_per_buffer','metal_submission']}
                output[-1]['identity']['weight_sha256'] = environment.get('weight_sha256',environment.get('model_sha256'))
    assert len({(r['display_model'], r['actual_prompt_tokens']) for r in output}) == len(output)
    return output


def style():
    chart_theme.configure_cjk_style({
        'font.size': 17, 'text.color': '#282138', 'axes.labelcolor': '#50465e',
        'xtick.color': '#50465e', 'ytick.color': '#50465e',
        'figure.facecolor': 'white', 'axes.facecolor': 'white',
        'hatch.linewidth': .9, 'svg.fonttype': 'none',
    })


def frame(title, subtitle):
    return chart_theme.make_widescreen_frame(
        title, subtitle, badge_text='Qwen3.8 · 27B', badge_color='#8057ce', title_y=0.935, subtitle_y=0.88
    )


def save(fig, name, destination=OUT):
    chart_theme.save_figure(fig, destination / name, facecolor='white', dpi=180)


def bars(data, key, title, unit, name):
    subtitle = '8K / 16K / 32K / 64K 冷输入 · MTP OFF · 每个点单次实测'
    if key == 'decode_tok_s':
        subtitle += ' · 输出包含思考与答案'
    fig = frame(title, subtitle)
    ax = fig.add_axes([.08, .23, .86, .55])
    maximum = max(r[key] for r in data)
    minimum = min(r[key] for r in data)
    span = maximum - minimum
    if key in ('prefill_tok_s', 'decode_tok_s'):
        step = 10 if key == 'prefill_tok_s' else 5
        lower = max(0, math.floor((minimum - span * .08) / step) * step)
        upper = math.ceil((maximum + span * .18) / step) * step
    else:
        lower, upper = 0, maximum * 1.25
    label_span = upper - lower
    for i, model in enumerate(MODELS):
        records = sorted((r for r in data if r['display_model'] == model), key=lambda r: r['actual_prompt_tokens'])
        lookup = {r['actual_prompt_tokens']: r for r in records}
        xs = [8192, 16384, 32768, 65536]
        vals = [lookup[x][key] if x in lookup else float('nan') for x in xs]
        ax.plot(xs, vals, color=COLORS[i], linewidth=3.3,
                linestyle='--' if model == 'Q2' else '-', label=model)
        for record in records:
            ax.scatter(record['actual_prompt_tokens'], record[key], s=95,
                       facecolors=COLORS[i] if record['independently_valid_output'] else 'white',
                       edgecolors=COLORS[i], linewidths=1.8, zorder=4)
    min_gap = label_span * 0.075

    for x in [8192, 16384, 32768, 65536]:
        pts = sorted([(r[key], MODELS.index(r['display_model'])) for r in data if r['actual_prompt_tokens'] == x], key=lambda t: t[0])
        
        target_ys = [v for v, _ in pts]
        assigned_ys = list(target_ys)
        
        for j in range(1, len(assigned_ys)):
            if assigned_ys[j] < assigned_ys[j-1] + min_gap:
                assigned_ys[j] = assigned_ys[j-1] + min_gap
        
        if assigned_ys[-1] > upper - label_span * 0.03:
            shift = assigned_ys[-1] - (upper - label_span * 0.03)
            assigned_ys = [y - shift for y in assigned_ys]
            for j in range(len(assigned_ys)-2, -1, -1):
                if assigned_ys[j] > assigned_ys[j+1] - min_gap:
                    assigned_ys[j] = assigned_ys[j+1] - min_gap

        is_left_side = (x == 65536)
        x_text = x * (2 ** -0.09) if is_left_side else x * (2 ** 0.09)
        ha_align = 'right' if is_left_side else 'left'

        for (val, i), y_pos in zip(pts, assigned_ys):
            ax.annotate(f'{val:.1f}', (x, val), xytext=(x_text, y_pos),
                        ha=ha_align, va='center', fontsize=13.5, fontweight='bold', color=COLORS[i],
                        bbox={'boxstyle': 'round,pad=.18', 'fc': 'white', 'ec': COLORS[i], 'lw': 0.85, 'alpha': 0.95},
                        arrowprops={'arrowstyle': '->', 'color': COLORS[i], 'linewidth': 0.85, 'alpha': 0.6,
                                    'connectionstyle': 'arc3,rad=0.05' if not is_left_side else 'arc3,rad=-0.05'})

    ax.set_ylim(lower, upper)
    ax.set_xscale('log', base=2)
    ax.set_xlim(7000, 78000)
    ax.set_xticks([8192, 16384, 32768, 65536], ['8K', '16K', '32K', '64K'])
    ax.set_ylabel(unit, labelpad=14, fontsize=16)
    ax.tick_params(axis='both', labelsize=17)
    ax.grid(axis='y', color='#e9e4ef', linewidth=.8)
    ax.set_axisbelow(True)
    ax.spines[['top', 'right']].set_visible(False)
    ax.spines[['left', 'bottom']].set_color('#c2b8cf')
    from matplotlib.lines import Line2D
    fig.legend(handles=[Line2D([0],[0],color=c,marker='o',linestyle='--' if m=='Q2' else '-',
                              label=m + ('（待测）' if not any(r['display_model']==m for r in data) else '')) for m,c in zip(MODELS,COLORS)],
               loc='upper center', bbox_to_anchor=(.5,.858), ncol=4, frameon=False, fontsize=16)
    axis_note = f'纵轴局部放大：{lower:g}–{upper:g}，不从0开始。' if lower>0 else ''
    fig.text(.065, .145, axis_note+'空心点：输出校验未通过。', fontsize=16, color='#685675')
    fig.text(.065, .11, '横轴每格输入长度翻倍；数值为原始实测，未调整。', fontsize=14, color='#857b90')
    fig.text(.065, .075, '全部默认Metal提交；Bonsai/Q2：MLX-VLM，Q4/Q8：OptiQ。', fontsize=13, color='#857b90')
    fig.text(.065, .04, '2026-10-02 · Q4混合4/8-bit；Prefill256，无思考预算；64K使用完整上下文短query补丁。', fontsize=13, color='#857b90')
    save(fig, name)


def grid(fig, position, row_names, cols, values, labels):
    ax = fig.add_axes(position)
    fills = {'pass':'#e7dcf7', 'fail':'#f4e6dc', 'interrupted':'#e6e5ec', 'pending':'#e6e5ec'}
    inks = {'pass':'#6644a7', 'fail':'#925634', 'interrupted':'#686471', 'pending':'#686471'}
    for y, row in enumerate(values):
        for x, status in enumerate(row):
            ax.add_patch(Rectangle((x-.46,y-.4),.92,.8,facecolor=fills[status],edgecolor='none'))
            ax.text(x,y,labels[y][x],ha='center',va='center',color=inks[status],fontsize=15)
    ax.set_xlim(-.5,len(cols)-.5)
    ax.set_ylim(len(row_names)-.5,-.75)
    ax.set_xticks(range(len(cols)),cols)
    ax.xaxis.tick_top()
    ax.set_yticks(range(len(row_names)),row_names)
    ax.tick_params(length=0,pad=12,labelsize=15)
    ax.spines[:].set_visible(False)


def diagnostic_rows():
    runs = [
        ('Q2 · 思考开','q2-short-diagnosis-20261002-1302-q2'),
        ('Q2 · 思考关','q2-short-diagnosis-followup-20261002-1310-q2'),
        ('Bonsai · 思考开','q2-short-diagnosis-followup-20261002-1310-bonsai'),
        ('Q8 · 思考开','q2-short-diagnosis-followup-20261002-1310-q8')]
    normalized = []
    expected = {'count':'1,2,3,4,5,6,7,8,9,10','format':'ROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN','arithmetic':'400'}
    for label, run_id in runs:
        for row in events(ROOT/'runs'/run_id/'results.jsonl'):
            text = read(ROOT/'runs'/run_id/'raw'/f"{row['case']}.response.txt")
            body = re.sub(r'<\|[^>]+\|>','',text.split('</think>')[-1]).strip()
            case = row['case'].split('-')[0]
            if case=='count':
                body = re.sub(r'\s+','',body)
            passed = body==expected[case]
            assert passed==row['score']['pass']
            normalized.append(dict(row, display_model=label, source_run=run_id, status='pass' if passed else 'fail'))
    interruption = json.loads(read(ROOT/'runs/q2-short-diagnosis-20261002-1302/diagnostic-interruption.json'))
    assert interruption['classification']=='operator_diagnostic_interruption'
    normalized.append({'display_model':'Q2 · 思考开','case':'arithmetic-thinking1','status':'interrupted',
                       'source_run':'q2-short-diagnosis-20261002-1302-q2'})
    assert len(normalized)==12
    return normalized


def matrices(data, diagnostics):
    fig = frame('输出完整性与短题诊断', '左：速度测试答案校验   /   右：三道短题独立诊断，不代表综合能力评分')
    fig.text(.075,.79,'固定 ROW128 输出',fontsize=21,fontweight='bold')
    fig.text(.57,.79,'短题诊断',fontsize=21,fontweight='bold')
    lookup = {(r['display_model'],r['target']):r for r in data}
    speed_values = [[('pass' if lookup[m,t]['independently_valid_output'] else 'fail') if (m,t) in lookup else 'pending' for t in [8192,16384,32768,65536]] for m in MODELS]
    grid(fig,[.15,.29,.33,.43],MODELS,['8K','16K','32K','64K'],speed_values,
         [[{'pass':'通过','fail':'失败','pending':'待测'}[s] for s in row] for row in speed_values])
    names=['Q2 · 思考开','Q2 · 思考关','Bonsai · 思考开','Q8 · 思考开']
    vals=[[next(r for r in diagnostics if r['display_model']==m and r['case'].startswith(c))['status'] for c in ['count','format','arithmetic']] for m in names]
    grid(fig,[.655,.29,.28,.43],names,['计数','格式','算术'],vals,
         [[{'pass':'通过','fail':'失败','interrupted':'中断*'}[s] for s in row] for row in vals])
    fig.text(.065,.19,'* Q2算术开启思考：7747个记录token后人工停止，仅记诊断中断，不当成自然失败。',fontsize=15,color='#685675')
    fig.text(.065,.13,'Q2关闭思考：计数/格式恢复；算术仍错答399（正确值400）。正式测试配置与成绩未改。',fontsize=15,color='#685675')
    fig.text(.065,.075,'本次诊断使用同提示词、同采样、同MLX-VLM版本；Q8诊断后端与速度图的OptiQ后端不同。',fontsize=13,color='#857b90')
    save(fig,'输出完整性与短题诊断.png')


def mtp_chart():
    pairs = {}
    for model, run_id in [('Q4 OptiQ','q4-mtp-single-trim-pair-20261002-1737'),
                          ('Q8 MLX','q8-mtp-single-trim-pair-20261002-1745')]:
        path = ROOT/'runs'/run_id/'independent-pair-gate.json'
        if path.exists():
            gate = json.loads(read(path))
            assert gate['passed'] and gate['actual_drafts_accepted'] > 0
            pairs[model] = gate
    fig=frame('8K MTP 开关对比','修复 KV 重复回退后 · 同模型、同提示词、同官方采样 · 冷 KV')
    ax=fig.add_axes([.12,.29,.78,.48])
    for i, model in enumerate(['Q4 OptiQ','Q8 MLX']):
        gate=pairs.get(model)
        if not gate:
            ax.text(i,10,'验证中',ha='center',color='#857b90',fontsize=21)
            continue
        off,on=gate['cases']
        for offset,row,color in [(-.17,off,'#b6a6d7'),(.17,on,'#8057ce')]:
            ax.bar(i+offset,row['decode_tok_s'],width=.29,color=color)
            ax.text(i+offset,row['decode_tok_s']+.6,f"{row['decode_tok_s']:.2f}",ha='center',fontsize=21,fontweight='bold')
        ax.text(i,1.1,f"{gate['decode_change_percent']:+.1f}%",ha='center',fontsize=22,fontweight='bold',color='#403277')
        fig.text(.14+i*.43,.21,f"接受草稿 {on['accepted_emitted']}/{on['drafts_attempted']} · 两组128行通过",fontsize=15,color='#685675')
    upper=max([r['decode_tok_s'] for g in pairs.values() for r in g['cases']]+[20])*1.2
    ax.set_ylim(0,upper); ax.set_xticks([0,1],['Q4 OptiQ','Q8 MLX']); ax.set_ylabel('生成 token / 秒 · 越高越好')
    ax.spines[['top','right']].set_visible(False); ax.grid(axis='y',color='#e9e4ef'); ax.set_axisbelow(True)
    fig.legend(handles=[Patch(color='#b6a6d7',label='MTP OFF'),Patch(color='#8057ce',label='MTP ON')],
               loc='upper center',bbox_to_anchor=(.5,.86),ncol=2,frameon=False)
    fig.text(.065,.12,'输出包含思考与答案，输出长度由模型自然结束决定；未强行固定生成数量。',fontsize=15,color='#685675')
    fig.text(.065,.065,'旧重复输出及SIGKILL记录仅保留在原始证据；本图只使用修复后独立核验的完整配对。',fontsize=13,color='#857b90')
    save(fig,'MTP开关测试状态.png')
    return pairs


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


def main():
    style()
    data=normalize()
    diagnostics=diagnostic_rows()
    repeat_sources = {}
    repeats = bonsai_repeat_checks(data, repeat_sources)
    bars(data,'prefill_tok_s','输入处理速度','token / 秒 · 越高越好','输入处理速度.png')
    bars(data,'decode_tok_s','输出生成速度','token / 秒 · 越高越好','输出生成速度.png')
    bars(data,'ttft_seconds','首 Token 等待时间','秒 · 越低越好','首Token等待时间.png')
    matrices(data,diagnostics)
    mtp=mtp_chart()
    dflash_cross, dflash_long = dflash_data()
    dflash_cross_quant_speed(dflash_cross)
    dflash_efficiency(dflash_cross)
    dflash_q8_long_context(dflash_long)
    dflash_q8_table(dflash_long)
    write_dflash_csv(dflash_cross, dflash_long)
    # Keep the provenance key order of established healthy reports.
    SOURCES.update(repeat_sources)
    payload={'scope':'Default Metal MTP OFF terminal speed observations; pending points omitted; diagnostics separate',
             'speed':data,'repeat_checks':repeats,'diagnostics':diagnostics,'mtp':mtp,'source_sha256':SOURCES,
             'dflash_cross_quant_8k':dflash_cross,'dflash_q8_long_context':dflash_long,
             'renderer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
             'date':'2026-10-05','chart_files':['artifacts/Qwen3.8量化对比/图表/输入处理速度.png',
                 'artifacts/Qwen3.8量化对比/图表/输出生成速度.png',
                 'artifacts/Qwen3.8量化对比/图表/首Token等待时间.png',
                 'artifacts/Qwen3.8量化对比/图表/输出完整性与短题诊断.png',
                 'artifacts/Qwen3.8量化对比/图表/MTP开关测试状态.png',
                 'artifacts/Qwen3.8量化对比/图表/DFlash跨量化生成速度.png',
                 'artifacts/Qwen3.8量化对比/图表/DFlash跨量化接受效率.png'],
             'q8_chart_files':['artifacts/Qwen3.8-Q8完整评测/图表/Q8-DFlash长上下文.png',
                 'artifacts/Qwen3.8-Q8完整评测/图表/Q8-DFlash长上下文数据表.png']}
    DATA_OUT.mkdir(parents=True, exist_ok=True)
    (DATA_OUT/'图表数据.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2))
    print(f'Validated {len(data)} current speed records and {len(dflash_cross)} DFlash quantizations. Rendered 9 static PNGs.')


if __name__=='__main__':
    main()
