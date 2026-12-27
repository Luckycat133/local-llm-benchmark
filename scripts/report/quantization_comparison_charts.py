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


from quantization_comparison_charts_dflash import (  # noqa: E402,F401
    bonsai_repeat_checks,
    dflash_cross_quant_speed,
    dflash_data,
    dflash_efficiency,
    dflash_q8_long_context,
    dflash_q8_table,
    write_dflash_csv,
)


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
