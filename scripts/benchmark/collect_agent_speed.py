#!/usr/bin/env python3
"""Read-only MLX/Splash Agent metrics collector; no model requests or runtime changes."""
import argparse
import csv
import json
import hashlib
import re
import time
import os
import signal
import subprocess
import threading
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
VERSION = 'agent-log-v1'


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
        done = [r for r in selected if r['status'] == 'terminal_success' and r.get('speed_eligible')]
        duration = sum(r.get('decode_seconds', 0) for r in done)
        row = {'agent_run': str(folder.relative_to(ROOT)), 'harness_terminal': end is not None,
               'request_count': len(selected), 'completed_requests': len(done),
               'failed_requests': sum(r['status'] == 'terminal_failure' for r in selected),
               'completed_output_tokens': sum(r.get('output_tokens', 0) for r in done),
               'weighted_decode_tok_s': sum(r['decode_tok_s'] * r['decode_seconds'] for r in done) / duration if duration else None}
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
                          '任务评分与运行速度分开，失败和未完成请求不进入完整速度均值。',
                          '内存为整机已用内存；功耗/能耗为mactop硬件总量口径，不是墙插功耗。',
                          '缺失指标留空；历史原始证据不改动。']}
    temp = output / (prefix + 'Agent速度口径.json.tmp')
    temp.write_text(json.dumps(metadata, ensure_ascii=False, indent=2))
    temp.replace(output / (prefix + 'Agent速度口径.json'))
    return state['status'], metadata


def _observer_stamp(pid):
    try:
        return subprocess.check_output(['ps', '-p', str(pid), '-o', 'lstart='],
            text=True, stderr=subprocess.DEVNULL,
            env={**os.environ, 'LC_ALL': 'C', 'LANG': 'C'}).strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def _observer_json(path, data):
    name = None
    try:
        with tempfile.NamedTemporaryFile('w', dir=path.parent, prefix='.observer-',
                                         delete=False, encoding='utf-8') as handle:
            name = Path(handle.name)
            json.dump(data, handle, ensure_ascii=False, indent=2)
        name.replace(path)
    finally:
        if name is not None and name.exists():
            name.unlink()


def _stop_splash_observer(run):
    path = run / 'observer.json'
    if not path.exists():
        return {'status': 'not_running', 'run_id': run.name}
    owner = json.loads(path.read_text())
    pid = owner.get('pid')
    if (owner.get('runtime') != 'splash' or not isinstance(pid, int) or isinstance(pid, bool) or pid <= 1
            or not isinstance(owner.get('process_started_at'), str)
            or not owner['process_started_at']
            or owner.get('run_id') != run.name
            or _observer_stamp(pid) != owner.get('process_started_at')):
        return {'status': 'not_running', 'run_id': run.name}
    try:
        command = subprocess.check_output(['ps', '-ww', '-p', str(pid), '-o', 'command='],
                                         text=True, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        return {'status': 'not_running', 'run_id': run.name}
    if ('collect_agent_speed.py' not in command
            or not re.search(r'--runtime(?:=|\s+)splash(?:\s|$)', command)
            or not re.search(r'--run-id(?:=|\s+)' + re.escape(run.name) + r'(?:\s|$)', command)):
        raise RuntimeError('recorded process is not the expected Splash observer; left untouched')
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        return {'status': 'not_running', 'run_id': run.name}
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if _observer_stamp(pid) != owner['process_started_at']:
            return {'status': 'stopped', 'run_id': run.name}
        try:
            state = subprocess.check_output(['ps', '-p', str(pid), '-o', 'stat='],
                text=True, stderr=subprocess.DEVNULL).strip()
        except (OSError, subprocess.CalledProcessError):
            state = ''
        if not state or state.startswith('Z'):
            return {'status': 'stopped', 'run_id': run.name}
        time.sleep(0.1)
    return {'status': 'stopping', 'run_id': run.name, 'pid': pid}


def _run_splash(args, parser):
    import fcntl
    try:
        from splash_speed_metrics import SplashCollector
        from splash_resources import sample_resources, hardware_snapshot, MactopFeed
    except ModuleNotFoundError:
        from scripts.benchmark.splash_speed_metrics import SplashCollector
        from scripts.benchmark.splash_resources import sample_resources, hardware_snapshot, MactopFeed
    run = args.run_root / args.run_id
    if args.stop:
        print(json.dumps(_stop_splash_observer(run), ensure_ascii=False))
        return
    if args.output is None:
        parser.error('--output is required when collecting')
    if run.exists() and any(run.iterdir()) and not args.resume:
        parser.error('run directory already exists; use --resume with its original run-id')
    run.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (run / 'observer.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error('this run already has an active observer')
        stop = threading.Event()
        previous = {}
        for sig in (signal.SIGINT, signal.SIGTERM):
            previous[sig] = signal.signal(sig, lambda *_: stop.set())
        owner = {'runtime': 'splash', 'run_id': args.run_id, 'pid': os.getpid(),
                 'process_started_at': _observer_stamp(os.getpid()), 'status': 'running'}
        _observer_json(run / 'observer.json', owner)
        collector = None
        feed = None
        terminal = 'failed'
        try:
            if args.mactop_bin:
                feed = MactopFeed(args.mactop_bin, interval=min(args.interval, 2)).start()
            def resources(pid, status):
                return sample_resources(pid, status, mactop_sample=feed.latest() if feed else None)
            collector = SplashCollector(args.splash_state_dir, run, args.output,
                resource_sampler=resources, hardware_snapshot=hardware_snapshot(),
                runtime_version=args.splash_version)
            while not stop.is_set():
                _, metadata = collector.collect_once()
                print(json.dumps(metadata, ensure_ascii=False), flush=True)
                if not args.watch:
                    terminal = 'complete'
                    break
                stop.wait(args.interval)
            if stop.is_set():
                terminal = 'stopped'
        finally:
            try:
                if collector is not None:
                    final = collector.finalize(status=terminal)
                    print(json.dumps(final, ensure_ascii=False), flush=True)
            finally:
                try:
                    if feed is not None:
                        feed.stop()
                finally:
                    owner.update(status=terminal, ended_at=datetime.now().astimezone().isoformat())
                    _observer_json(run / 'observer.json', owner)
                    for sig, handler in previous.items():
                        signal.signal(sig, handler)
                    fcntl.flock(lock, fcntl.LOCK_UN)



def main():
    parser = argparse.ArgumentParser()
    release = ROOT / 'VERSION'
    parser.add_argument('--version', action='version', version=release.read_text().strip() if release.exists() else 'unknown')
    parser.add_argument('--runtime', choices=['mlx', 'splash'], default='mlx')
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--watch', action='store_true')
    parser.add_argument('--interval', type=float)
    parser.add_argument('--run-root', type=Path, default=ROOT / 'runs')
    parser.add_argument('--splash-state-dir', type=Path, default=Path(os.environ.get('XDG_STATE_HOME', Path.home() / '.local/state')) / 'crouter/splash')
    parser.add_argument('--splash-version')
    parser.add_argument('--mactop-bin', type=Path, help='opt-in owned read-only mactop power/temperature feed (Splash only)')
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--stop', action='store_true')
    args = parser.parse_args()
    if Path(args.run_id).name != args.run_id or args.run_id in {'.', '..'}:
        parser.error('run-id must be a directory name')
    if args.runtime == 'splash':
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}', args.run_id):
            parser.error('Splash run-id must use letters, numbers, dots, underscores or hyphens')
        args.interval = 2 if args.interval is None else args.interval
        if not 0.5 <= args.interval <= 3600:
            parser.error('Splash interval must be between 0.5 and 3600 seconds')
        _run_splash(args, parser)
        return
    if args.stop or args.resume or args.mactop_bin or args.run_root != ROOT / 'runs':
        parser.error('--stop, --resume and --run-root apply only to Splash')
    if args.output is None:
        parser.error('--output is required')
    args.interval = 60 if args.interval is None else args.interval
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
