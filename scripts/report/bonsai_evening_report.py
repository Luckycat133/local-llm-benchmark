#!/usr/bin/env python3
"""Derive a compact report without changing benchmark events."""
import csv
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / 'runs/bonsai-2-27b-evening-20260930'
sys.path.insert(0, str(ROOT / 'scripts/benchmark'))
import yarn_context_eval as quality


def main():
    global RUN
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', default=RUN.name)
    args = parser.parse_args()
    if Path(args.run_id).name != args.run_id:
        raise ValueError('run id must be a directory name')
    RUN = ROOT / 'runs' / args.run_id
    events = [json.loads(line) for line in (RUN / 'results.jsonl').read_text().splitlines()]
    cases = [e for e in events if e['event'] == 'case_end' and e['status'] == 'success']
    for revision in events:
        if revision['event'] == 'score_revision':
            for case in cases:
                if case['case_id'] == revision['case_id']:
                    case['score'] = revision['score']
    start_events = {e['case_id']: e for e in events if e['event'] == 'case_start'}
    for row in cases:
        text = quality.read_gzip(Path(row['response']['path']))
        if row['case_id'].startswith('quality'):
            target = start_events[row['case_id']]['target_prompt_tokens']
            expected = quality.read_json(RUN / f'raw/prompts/target-{target}.expected.json')
            revised = quality.score_composite(text, expected)
            if row['finish_reason'] == 'length' and '</think>' not in text:
                revised['evaluation_note'] = 'Thinking consumed output budget; no delivered final answer. Do not infer retrieval failure from this score.'
        elif row['case_id'].startswith('output'):
            final_text = text.rsplit('</think>', 1)[-1]
            observed = re.findall(r'ROW (\d+) \| RETAIN', final_text)
            revised = row['score'] | {'observed_complete_row_strings': len(observed),
                                      'observed_unique_row_numbers': len(set(observed)),
                                      'finish_reason': row['finish_reason']}
        else:
            continue
        if revised != row['score']:
            quality.append_jsonl(RUN / 'results.jsonl', {'event': 'score_revision',
                'timestamp': quality.utc_now(), 'case_id': row['case_id'],
                'reason': 'Respect prefilled thinking opener; retain partial output observations without marking JSON complete.',
                'previous_score': row['score'], 'score': revised})
            row['score'] = revised
    quality.atomic_json(RUN / 'scorecard.json', {'cases': cases, 'scoring_version': 'thinking-boundary-v3'})
    power_samples = quality.read_mactop_samples(RUN / 'raw/mactop.json')
    starts = {e['case_id']: dt.datetime.fromisoformat(e['timestamp']).timestamp()
              for e in events if e['event'] == 'case_start'}
    env = json.loads((RUN / 'environment.json').read_text())
    state = json.loads((RUN / 'state.json').read_text())
    normalized = []
    lines = ['# Bonsai 2 27B 今晚实测', '',
             'MLX 2-bit Hadamard 包；串行、无提示词缓存复用。所有数值来自终态与运行时统计。', '',
             f'模型加载 {env["load_seconds"]:.2f} 秒（新进程，文件系统缓存未清空）。', '',
             '| 测试 | 实际输入 | 实际输出 | Prefill tok/s | Decode tok/s | TTFT s | 峰值进程 GiB | 质量 |',
             '|---|---:|---:|---:|---:|---:|---:|---|']
    for row in cases:
        score = row['score']
        value = score.get('overall_score', score.get('full_pass', score.get('passed')))
        if score.get('evaluation_note'):
            value = '未交付完整答案'
        lines.append(f'| {row["case_id"]} | {row["actual_prompt_tokens"]} | {row["actual_output_tokens"]} '
                     f'| {row["prefill_tok_s"]:.2f} | {row["decode_tok_s"]:.2f} | {row["ttft_seconds"]:.2f} '
                     f'| {row["resources"]["server_rss_peak_gib"]:.2f} | {value} |')
        windows = row['rolling_decode']
        power = quality.power_summary(power_samples, starts[row['case_id']],
                                      dt.datetime.fromisoformat(row['timestamp']).timestamp())
        normalized.append({k: row[k] for k in ('case_id', 'actual_prompt_tokens', 'actual_output_tokens',
                           'prefill_tok_s', 'decode_tok_s', 'ttft_seconds', 'wall_seconds', 'finish_reason')}
                          | {'quality': value, 'rss_gib': row['resources']['server_rss_peak_gib'],
                             'swap_peak_gib': row['resources']['swap_peak_gib'],
                             'average_system_power_w': power.get('average_total_power_w'),
                             'system_energy_j': power.get('system_energy_estimate_j'),
                             'first_window_tok_s': windows[0]['decode_tok_s'] if windows else None,
                             'last_window_tok_s': windows[-1]['decode_tok_s'] if windows else None,
                             'source': str((RUN / 'results.jsonl').relative_to(ROOT))})
    lines += ['', f'运行状态：{state["status"]}。', '', '## 逐项质量与输出', '']
    for row in cases:
        lines += [f'- {row["case_id"]}：{json.dumps(row["score"], ensure_ascii=False)}']
        if row['rolling_decode']:
            windows = row['rolling_decode']
            lines += [f'  首/末 256-token 窗口：{windows[0]["decode_tok_s"]:.2f} / {windows[-1]["decode_tok_s"]:.2f} tok/s。']
    skipped = [e for e in events if e['event'] == 'case_skipped']
    if skipped:
        lines += ['', '## 当晚未启动的测试', '']
        lines += [f'- {e["case_id"]}：保守预计 {e["estimated_seconds"]/60:.1f} 分钟，剩余 {e["remaining_seconds"]/60:.1f} 分钟。' for e in skipped]
    lines += ['', '输出测试目标为1024条有序记录，输出上限8192 token；达到上限只证明持续生成，完整性由独立评分判断。',
              '原始提示词、回答、资源采样、滚动Decode与整机功耗采样在 raw/ 和 results.jsonl。',
              '本次实测后端与旧 Qwen 服务不同，速度不能直接解释为压缩带来的净收益。',
              f'权重 SHA256：{env["model_sha256"]}。', '']
    lines += ['## 整机功耗', '', '功耗为 mactop 整机采样，不能归因于模型进程本身。', '']
    for row in normalized:
        power = row['average_system_power_w']
        lines.append(f'- {row["case_id"]}：平均 {power:.1f} W。' if power is not None
                     else f'- {row["case_id"]}：无有效功耗采样。')
    (RUN / 'REPORT_CN.md').write_text('\n'.join(lines))
    if normalized:
        with (RUN / '数据.csv').open('w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=list(normalized[0]))
            writer.writeheader()
            writer.writerows(normalized)
    print(json.dumps({'status': state['status'], 'completed': len(cases), 'skipped': len(skipped)}))


if __name__ == '__main__':
    main()
