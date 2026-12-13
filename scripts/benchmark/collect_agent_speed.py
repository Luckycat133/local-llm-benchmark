#!/usr/bin/env python3
"""Read-only MLX Agent log collector; no model requests or runtime changes."""
import argparse
import csv
import hashlib
import json
import re
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
VERSION = 'agent-log-v2'


def parse_log(lines):
    requests, windows = [], []
    active = None
    for number, line in enumerate(lines, 1):
        stamp = re.match(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d+)', line)
        if not stamp:
            continue
        timestamp = datetime.strptime(stamp[1], '%Y-%m-%d %H:%M:%S,%f').replace(
            tzinfo=ZoneInfo('Asia/Shanghai')).isoformat()
        if 'Generation queued:' in line:
            if active is not None:
                raise ValueError('interleaved requests need explicit request-ID joins')
            match = re.search(r'request=(\w+) prompt_tokens=(\d+)', line)
            if not match:
                continue
            # Store each occurrence: server object IDs can be reused.
            active = {'request_id': match[1], 'request_sequence': len(requests) + 1,
                      'started_at': timestamp, 'prompt_tokens': int(match[2]),
                      'status': 'started', 'source_start_line': number}
            requests.append(active)
        if active is None:
            continue
        rid = re.search(r'request=(\w+)', line)
        if rid and rid[1] != active['request_id']:
            raise ValueError('interleaved requests need explicit request-ID joins')
        if 'Prefill completed:' in line:
            m = re.search(r'cached_tokens=(\d+) elapsed=([\d.]+)s rate=([\d.]+)', line)
            if m:
                active.update(cached_tokens=int(m[1]), prefill_seconds=float(m[2]),
                              prefill_tok_s=float(m[3]))
                active['uncached_prompt_tokens'] = active['prompt_tokens'] - int(m[1])
                active['uncached_prefill_tok_s'] = active['uncached_prompt_tokens'] / float(m[2]) if float(m[2]) > 0 else None
        elif 'Decode started:' in line:
            m = re.search(r'time_to_first_token=([\d.]+)s', line)
            if m:
                active.update(server_ttft_seconds=float(m[1]), status='first_token')
        elif 'Decode progress:' in line:
            m = re.search(r'generated_tokens=(\d+) elapsed=([\d.]+)s rate=([\d.]+)', line)
            if m:
                windows.append({'request_sequence': active['request_sequence'],
                                'generated_tokens': int(m[1]), 'decode_elapsed_seconds': float(m[2]),
                                'reported_instantaneous_tok_s': float(m[3]), 'source_line': number})
        elif 'Decode completed:' in line:
            m = re.search(r'generated_tokens=(\d+) elapsed=([\d.]+)s rate=([\d.]+)', line)
            if m:
                active.update(output_tokens=int(m[1]), decode_seconds=float(m[2]),
                              decode_tok_s=float(m[3]), status='decode_complete')
        elif 'Request completed:' in line:
            m = re.search(r'elapsed=([\d.]+)s .*finish_reason=(\w+)', line)
            if m:
                active.update(request_seconds=float(m[1]), finish_reason=m[2],
                              status='terminal_success', ended_at=timestamp, source_end_line=number)
                active['speed_eligible'] = bool(active.get('decode_seconds', 0) > 0
                                                and active.get('output_tokens', 0) > 0)
            active = None
        elif 'Request failed:' in line:
            active.update(status='terminal_failure', ended_at=timestamp, source_end_line=number,
                          failure_kind='metal_interactivity' if 'Impacting Interactivity' in line
                          else 'runtime_request_failure')
            active = None
    return requests, windows


def csv_write(path, rows):
    keys = list(dict.fromkeys(key for row in rows for key in row)) or ['status']
    temp = path.with_suffix(path.suffix + '.tmp')
    with temp.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)


def collect(control, output):
    config = json.loads((control / 'config.snapshot.json').read_text())
    if config.get('provider') == 'bonsai' and Path(output).resolve() == (ROOT / 'artifacts/Qwen3.8-Q8完整评测').resolve():
        raise ValueError('Bonsai data belongs in the separate quantization directory, not the Q8 main video')
    state = json.loads((control / 'state.json').read_text())
    log = control / 'server.log'
    with log.open(errors='replace') as handle:
        requests, windows = parse_log(handle)
    # Join by harness time intervals, not task order or guessed request counts.
    folders = {ROOT / path for entry in state.get('completed', []) for path in entry['run_paths']}
    task = state.get('current_task')
    if task:
        candidates = sorted((ROOT / 'frontend-comparison/runs').glob(
            f'{task}-local-{config["provider"]}-27b-mlx-2bit-max-*'))
        if candidates:
            folders.add(candidates[-1])
    agents = []
    for folder in sorted(folders):
        start_path = folder / 'run.started-at'
        if not start_path.exists():
            continue
        start = datetime.fromisoformat(start_path.read_text().strip().replace('Z', '+00:00'))
        end_path = folder / 'run.completed-at'
        end = datetime.fromisoformat(end_path.read_text().strip().replace('Z', '+00:00')) if end_path.exists() else None
        selected = [r for r in requests if datetime.fromisoformat(r['started_at']) >= start
                    and (end is None or datetime.fromisoformat(r['started_at']) <= end)]
        if not selected:
            continue
        for row in selected:
            if 'agent_run' in row:
                raise ValueError('overlapping harness intervals')
            row['agent_run'] = str(folder.relative_to(ROOT))
        # A terminal response proves completion even without usable decode timing.
        done = [r for r in selected if r['status'] == 'terminal_success']
        tokens = [r['output_tokens'] for r in done if 'output_tokens' in r]
        timed = [r for r in done if r['speed_eligible']]
        duration = sum(r['decode_seconds'] for r in timed)
        row = {'agent_run': str(folder.relative_to(ROOT)), 'harness_terminal': end is not None,
               'request_count': len(selected), 'completed_requests': len(done),
               'failed_requests': sum(r['status'] == 'terminal_failure' for r in selected),
               'completed_output_tokens': sum(tokens) if tokens or not done else None,
               'weighted_decode_tok_s': sum(r['decode_tok_s'] * r['decode_seconds'] for r in timed) / duration if duration else None}
        score_path = folder / 'scorecard.json'
        if score_path.exists():
            score = json.loads(score_path.read_text())
            row.update(functional_score_percent=score.get('functional_score_percent'),
                       visual_score=score.get('visual_score'), score_source=str(score_path.relative_to(ROOT)))
        summary_path = folder / 'run-summary.json'
        if summary_path.exists():
            summary = json.loads(summary_path.read_text())
            row.update(agent_exit_code=summary.get('agent_exit_code'),
                       agent_wall_seconds=summary.get('resources', {}).get('wall_seconds'),
                       tool_calls=summary.get('tool_calls'), build_exit_code=summary.get('build_exit_code'))
            for key in ('average_total_watts', 'maximum_memory_gib', 'maximum_swap_gib',
                        'maximum_soc_celsius', 'energy_wh_for_agent'):
                row[key] = summary.get('mactop', {}).get(key)
            row['summary_source'] = str(summary_path.relative_to(ROOT))
        agents.append(row)
    digest_path = control / 'model.sha256'
    digest = digest_path.read_text().strip() if digest_path.exists() else ''
    transition_path = control / 'request-cache-switch.json'
    transition = json.loads(transition_path.read_text()) if transition_path.exists() else {}
    cache_from = transition.get('apc_enabled_from')
    fix_path = control / 'request-cache-hash-fix.json'
    fix = json.loads(fix_path.read_text()) if fix_path.exists() else {}
    fix_from = fix.get('apc_enabled_from') if fix.get('text_embedding_hash_fix') else None
    prefill_path = control / 'request-prefill-restore.json'
    prefill_transition = json.loads(prefill_path.read_text()) if prefill_path.exists() else {}
    prefill_from = prefill_transition.get('apc_enabled_from')
    for row in requests:
        row.update(model=config['model'], model_sha256=digest, suite_run=control.name,
                   source_log=str(log.relative_to(ROOT)), derivation=VERSION,
                   workload='agent_observed', ttft_scope='generation_queued_to_first_token',
                   config_source=str((control / 'config.snapshot.json').relative_to(ROOT)),
                   config_sha256=hashlib.sha256((control / 'config.snapshot.json').read_bytes()).hexdigest())
        changed = cache_from is not None and datetime.fromisoformat(row['started_at']) >= datetime.fromisoformat(cache_from)
        row['apc_enabled'] = bool(changed or config.get('apc_enabled', False))
        row['runtime_transition_source'] = str(transition_path.relative_to(ROOT)) if changed else ''
        fixed = fix_from is not None and datetime.fromisoformat(row['started_at']) >= datetime.fromisoformat(fix_from)
        row['text_embedding_hash_fix'] = bool(fixed or config.get('prepared_profile', {}).get('common', {}).get(
            'mlx_vlm_environment', {}).get('APC_TEXT_EMBED_HASH_FIX') == '1')
        if fixed:
            row['runtime_transition_source'] = str(fix_path.relative_to(ROOT))
        restored = prefill_from is not None and datetime.fromisoformat(row['started_at']) >= datetime.fromisoformat(prefill_from)
        row['effective_prefill_step_size'] = (prefill_transition.get('effective_prefill_step_size') if restored else
            config.get('prepared_profile', {}).get('common', {}).get('prefill_step_size'))
        if restored:
            row['text_embedding_hash_fix'] = bool(prefill_transition.get('text_embedding_hash_fix'))
            row['runtime_transition_source'] = str(prefill_path.relative_to(ROOT))
    for row in windows:
        request = requests[row['request_sequence'] - 1]
        row.update(agent_run=request.get('agent_run', ''), source_log=str(log.relative_to(ROOT)),
                   model=config['model'], model_sha256=digest, suite_run=control.name, derivation=VERSION)
    previous = {}
    for row in windows:
        key = row['request_sequence']
        last = previous.get(key)
        if last and row['decode_elapsed_seconds'] > last['decode_elapsed_seconds']:
            row['interval_decode_tok_s'] = (row['generated_tokens'] - last['generated_tokens']) / (
                row['decode_elapsed_seconds'] - last['decode_elapsed_seconds'])
        previous[key] = row
    output.mkdir(parents=True, exist_ok=True)
    prefix = config.get('display_model', '') + ' ' if config.get('comparison_group') == 'quantization_compact' else ''
    if prefix and config.get('display_model') not in ('Bonsai', 'Q2', 'Q4', 'Q8'):
        raise ValueError('unknown compact comparison model label')
    csv_write(output / (prefix + 'Agent逐请求速度.csv'), requests)
    csv_write(output / (prefix + 'Agent输出速度变化.csv'), windows)
    csv_write(output / (prefix + 'Agent任务效率.csv'), agents)
    # Preserve every suite's normalized snapshot as well as the current display.
    # A later model must not erase the previous model's derived evidence.
    canonical = control / 'speed-data'
    canonical.mkdir(exist_ok=True)
    csv_write(canonical / 'requests.csv', requests)
    csv_write(canonical / 'decode-progress.csv', windows)
    csv_write(canonical / 'tasks.csv', agents)
    metadata = {'derivation': VERSION, 'updated_at': datetime.now().astimezone().isoformat(),
                'suite_run': control.name, 'queue_status': state['status'],
                'requests': len(requests), 'terminal_success': sum(r['status'] == 'terminal_success' for r in requests),
                'terminal_failure': sum(r['status'] == 'terminal_failure' for r in requests),
                'notes': ['Agent真实工作负载，不能代替固定输入长度的同题速度对照。',
                          'TTFT是服务端等待，不是客户端首字等待。输出包含思考和工具内容，未拆分正文。',
                          'Decode按服务端报告的速率乘持续时间加权；与服务端一致排除首块时间。',
                          '进度日志rate是瞬时token速度；曲线窗口应由相邻累计tokens和elapsed之差计算。',
                          '已完成请求数按成功终态计，输出 token 仅累加成功请求中有记录的数量。',
                          '速度均值只计有正数输出和有效解码时长的成功请求，与任务评分分开。',
                          '内存为整机已用内存；功耗/能耗为mactop硬件总量口径，不是墙插功耗。',
                          '缺失指标留空；历史原始证据不改动。']}
    temp = output / (prefix + 'Agent速度口径.json.tmp')
    temp.write_text(json.dumps(metadata, ensure_ascii=False, indent=2))
    temp.replace(output / (prefix + 'Agent速度口径.json'))
    return state['status'], metadata


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--watch', action='store_true')
    parser.add_argument('--interval', type=float, default=60)
    args = parser.parse_args()
    if Path(args.run_id).name != args.run_id or args.run_id in {'.', '..'}:
        parser.error('run-id must be a directory name')
    if args.interval < 10:
        parser.error('interval must be at least 10 seconds')
    while True:
        status, metadata = collect(ROOT / 'runs' / args.run_id, args.output)
        print(json.dumps(metadata, ensure_ascii=False), flush=True)
        if not args.watch or status not in {'starting', 'running'}:
            break
        time.sleep(args.interval)


if __name__ == '__main__':
    main()
