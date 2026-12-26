#!/usr/bin/env python3
"""Serial speed-only remainder queue. No Agent, no timer truncating requests."""
import datetime as dt
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from benchmark_io import append_multimodal_event, atomic_write_json  # noqa: E402
from mlx_profile_runner import ROOT, stop_process_group  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id')
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--models', nargs='+', choices=['bonsai', 'q2', 'q4', 'q8', 'inkling'], default=['bonsai', 'q4', 'q8', 'inkling'])
    parser.add_argument('--config', default='throughput_8k',
                        choices=['qualitative', 'throughput_1k', 'throughput_2k', 'throughput_8k', 'throughput_16k', 'throughput_32k', 'throughput_100k'])
    parser.add_argument('--quick', action='store_true', default=True, help='Use stratified quick subset (default: true)')
    parser.add_argument('--full', dest='quick', action='store_false', help='Run full prepared split instead of --quick')
    parser.add_argument('--num-samples', type=int, default=None)
    parser.add_argument('--render-after', action='store_true', help='Audit and refresh static charts after each child')
    parser.add_argument('--after-queue', help='Wait for this exact queue to finish; no second model job')
    parser.add_argument('--plan', action='store_true', help='Print offline execution plan without creating files or calling servers')
    args = parser.parse_args(argv)
    stamp = dt.datetime.now(ZoneInfo('Asia/Shanghai')).strftime('%Y%m%d-%H%M%S')
    if args.run_id:
        if Path(args.run_id).name != args.run_id:
            parser.error('invalid run id')
        stamp = args.run_id.removeprefix('quantization-speed-queue-')
    shared = ['--config', args.config]
    if args.quick:
        shared.append('--quick')
    if args.num_samples is not None:
        shared.extend(['--num-samples', str(args.num_samples)])
    cases = [
        ('bonsai', ROOT / '.venv/bin/python', 'bonsai_speed.py', ['--backend', 'llama-server', '--model', 'Ternary-Bonsai-2.5-27B-PQ2_0-mtp', *shared]),
        ('q2', ROOT / '.venv/bin/python', 'bonsai_speed.py', ['--backend', 'llama-server', '--model', 'Ternary-Bonsai-2-27B-PQ2_0', *shared]),
        ('q4', ROOT / '.venv/bin/python', 'q4_optiq_speed.py', ['--backend', 'ollama', '--model', 'qwen3.8-abliterated:27b-dflash', *shared]),
        ('q8', ROOT / '.venv/bin/python', 'q4_optiq_speed.py', ['--backend', 'ollama', '--model', 'qwen3.8:27b-q8', *shared]),
        ('inkling', ROOT / '.venv/bin/python', 'q4_optiq_speed.py', ['--backend', 'ollama', '--model', 'inkling-2-mini:latest', *shared]),
    ]
    if args.plan:
        planned = [
            {
                'model': name,
                'run_id': f'{name}-speed-{stamp}',
                'command': [str(python), str(ROOT / 'scripts/benchmark' / script), '--run-id', f'{name}-speed-{stamp}', *options],
            }
            for name, python, script, options in cases
            if name in args.models
        ]
        print(json.dumps({'mode': 'offline_plan', 'config': args.config, 'quick': args.quick, 'cases': planned, 'network_requests': 0}, ensure_ascii=False, indent=2))
        return 0
    root = ROOT / 'runs' / ('quantization-speed-queue-' + stamp)
    if args.resume:
        if not args.run_id:
            parser.error('--resume requires original --run-id')
        state = json.loads((root/'state.json').read_text())
        old_pid = state['pid']
        try:
            os.kill(old_pid, 0)
        except ProcessLookupError:
            pass
        except PermissionError as exc:
            raise RuntimeError('queue holder still alive; refuse duplicate') from exc
        else:
            raise RuntimeError('queue holder still alive; refuse duplicate')
        if state['status'] != 'paused_schedule':
            raise RuntimeError('only schedule pause can resume automatically; failures need diagnosis')
        state.update(status='running', pid=os.getpid())
    else:
        root.mkdir(exist_ok=False)
        state = {'status':'running', 'pid':os.getpid(), 'completed':[], 'failures':[],
                 'models': args.models,
                 'config': args.config, 'quick': args.quick, 'num_samples': args.num_samples,
                 'after_queue': args.after_queue,
                 'render_after': args.render_after,
                 'scope':'remaining SPEED-Bench serial queue; one active model job at a time'}
    def save():
        atomic_write_json(root / 'state.json', state)
    save()
    print(str(root),flush=True)
    dependency = state.get('after_queue')
    if dependency:
        if Path(dependency).name != dependency:
            raise RuntimeError('invalid dependency run id')
        while True:
            prior = json.loads((ROOT/'runs'/dependency/'state.json').read_text())
            processes = subprocess.check_output(['ps','-axo','pid,args'],text=True)
            alive = any(line.split()[0] == str(prior['pid']) and 'quantization_speed_queue.py' in line
                        for line in processes.splitlines() if line.strip())
            if not alive:
                if prior['status'] not in ('complete','finished_with_failures'):
                    state.update(status='needs_diagnosis',error='dependency exited without acceptable terminal')
                    save()
                    return
                break
            state.update(status='waiting_dependency')
            save()
            time.sleep(15)
        state.update(status='running',dependency_completed=True)
        save()
    for name, python, script, options in cases:
        if name not in state.get('models', args.models):
            continue
        finished_names = {x['model'] for x in state['completed']+state['failures']}
        if name in finished_names:
            continue
        now = dt.datetime.now(ZoneInfo('Asia/Shanghai'))
        if not 9 <= now.hour < 20:
            state.update(status='paused_schedule',next_model=name)
            save()
            return
        run_id = f'{name}-speed-{stamp}'
        cmd = [str(python),str(ROOT/'scripts/benchmark'/script),'--run-id',run_id,*options]
        state.update(current_model=name,current_run=run_id)
        save()
        print('START '+run_id,flush=True)
        with (root/(name+'.log')).open('x') as log:
            child = subprocess.Popen(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
            state['child_pid'] = child.pid
            save()
            try:
                code = child.wait()  # No wall-clock timeout.
            except BaseException:
                stop_process_group(child)
                state.update(status='interrupted', child_pid=None)
                save()
                raise
        target = ROOT/'runs'/run_id/'state.json'
        result = json.loads(target.read_text()) if target.exists() else {'status':'no_state'}
        entry = {'model':name,'run':run_id,'exit_code':code,'state':result}
        append_multimodal_event(root/'results.jsonl', entry)
        state['completed' if code == 0 and result['status'] == 'complete' else 'failures'].append(entry)
        state.update(child_pid=None)
        save()
        print('END '+json.dumps(entry,ensure_ascii=False),flush=True)
        if state.get('render_after'):
            with (root/'chart-update.log').open('a') as chart_log:
                rendered = subprocess.run([str(ROOT/'.venv/bin/python'),
                    str(ROOT/'scripts/report/quantization_comparison_charts.py')],
                    cwd=ROOT, stdout=chart_log, stderr=subprocess.STDOUT)
            if rendered.returncode:
                state.update(status='needs_diagnosis', error='independent chart validation failed')
                save()
                return
        quality_only = (result.get('status') == 'complete_with_invalid_output' or
                        'terminal/output integrity failed' in result.get('error', ''))
        if code != 0 and not quality_only:
            state.update(status='needs_diagnosis', error='runtime child failure; do not advance another model')
            save()
            return
        # Completed failed-output attempts are preserved; other independent
        # models still get their approved speed points. No blind same-run retry.
    state.update(status='finished_with_failures' if state['failures'] else 'complete',current_model=None)
    save()


if __name__ == '__main__':
    main()
