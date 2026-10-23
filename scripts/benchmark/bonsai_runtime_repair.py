#!/usr/bin/env python3
"""Verify a diagnosed runtime change, then continue the saved Agent checkpoint.

Never overwrite old runs or retry a persistently failing configuration forever.
The thread heartbeat reads this control file and reports/diagnoses escalations.
"""
import argparse
import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PYTHON = str(ROOT / '.venv/bin/python')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-run', required=True)
    parser.add_argument('--vector-attention', action='store_true')
    parser.add_argument('--control-name')
    parser.add_argument('--verify-image', action='store_true')
    parser.add_argument('--continue-agent', action='store_true', help='explicitly resume formal work after all runtime gates pass')
    parser.add_argument('--agent-checkpoint')
    args = parser.parse_args()
    if Path(args.source_run).name != args.source_run:
        parser.error('source-run must be a directory name')
    source = ROOT / 'runs' / args.source_run
    state = json.loads((source / 'state.json').read_text())
    task = state['current_task']
    checkpoint = next((entry for entry in reversed(state['completed']) if entry['task'] == task and entry.get('run_paths')), None)
    agent_run = args.agent_checkpoint or (Path(checkpoint['run_paths'][-1]).name if checkpoint else None)
    if not agent_run or Path(agent_run).name != agent_run:
        parser.error('source has no completed checkpoint; supply exact --agent-checkpoint from the preserved archive')
    if not args.vector_attention:
        parser.error('known long-KV repair requires --vector-attention; do not repeat the failed caps-only configuration')
    control_name = args.control_name or ('runtime-repair-vector.json' if args.vector_attention else 'runtime-repair.json')
    if Path(control_name).name != control_name or not control_name.startswith('runtime-repair') or not control_name.endswith('.json'):
        parser.error('control-name must be a runtime-repair*.json filename')
    control = source / control_name
    if control.exists():
        raise RuntimeError('repair control already exists; preserve it and inspect its state')
    progress = {'status': 'diagnostic_starting', 'source_run': args.source_run,
                'source_agent_run': agent_run, 'task': task, 'prefill_step_size': 256,
                'metal_max_ops': 1, 'metal_max_mb': 1, 'events': [],
                'long_kv_vector_attention': args.vector_attention,
                'diagnosis': 'Separate command buffers before considering a single long SDPA kernel failure',
                'automatic_continuation_requires': 'explicit --continue-agent, 86K image terminal, real image APC hit, changed image invalidation, matching patches, server stopped'}

    def save(status, **values):
        progress.update(status=status, updated_at=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), **values)
        progress['events'].append({'time': progress['updated_at'], 'status': status})
        temp = control.with_suffix('.json.tmp')
        temp.write_text(json.dumps(progress, ensure_ascii=False, indent=2))
        temp.replace(control)
        print(json.dumps({'status': status, **values}, ensure_ascii=False), flush=True)

    def launch(command, logfile):
        with logfile.open('a') as log:
            child = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        return child

    def notify(message):
        # Local notification is supplementary; the heartbeat reports in the chat.
        subprocess.run(['osascript', '-e', 'on run argv\n display notification (item 1 of argv) with title "本地模型测试"\nend run', message],
                       capture_output=True, timeout=10)

    try:
        sanity_command = [PYTHON, str(ROOT / 'scripts/benchmark/bonsai_runtime_sanity.py'),
                        '--prefill-step-size', '256', '--verify-apc', '--deep-repeats', '21500',
                        '--verify-image-cache', '--verify-cold-image-append', '--deep-image',
                        '--metal-max-ops', '1', '--metal-max-mb', '1']
        suffix = '-' + control.stem.removeprefix('runtime-repair-') if control.stem != 'runtime-repair' else ''
        if args.vector_attention:
            sanity_command += ['--vector-attention']
        if args.verify_image:
            sanity_command += ['--verify-image']
        sanity_log = source / ('runtime-repair-sanity' + suffix + '.log')
        child = launch(sanity_command, sanity_log)
        save('diagnostic_running', diagnostic_pid=child.pid)
        code = child.wait()
        # Find only the diagnostic launched by this process, using logged final
        # path when successful; a failure cannot accidentally use an older pass.
        lines = sanity_log.read_text().splitlines()
        run_line = next((line for line in reversed(lines) if line.startswith(str(ROOT / 'runs/bonsai-runtime-sanity-'))), None)
        if code or not run_line:
            save('needs_diagnosis', diagnostic_exit_code=code,
                 next_action='Inspect diagnostic Metal failure; do not blindly repeat 256 or advance another task')
            notify('Metal修复验证失败，已留痕，等待自动检查继续诊断。')
            return
        diagnostic = Path(run_line)
        final = json.loads((diagnostic / 'state.json').read_text())
        stopped = json.loads((diagnostic / 'server-stopped.json').read_text())
        if final.get('status') != 'complete' or not stopped.get('stopped'):
            raise RuntimeError('diagnostic did not reach verified terminal state and cleanup')
        from runtime_guardrails import validate_image_runtime_gate
        from bonsai_frontend_queue import PACK
        gate = validate_image_runtime_gate(diagnostic, PACK, ROOT / 'scripts/benchmark')
        save('diagnostic_passed', diagnostic_run=diagnostic.name)
        if not args.continue_agent:
            save('repair_verified_formal_paused', image_runtime_gate=gate)
            return
        run_id = 'bonsai-agent-web-metal-submit-' + time.strftime('%Y%m%d-%H%M%S')
        from bonsai_frontend_queue import TASKS
        command = [PYTHON, str(ROOT / 'scripts/benchmark/bonsai_frontend_queue.py'),
                   '--run-id', run_id, '--recover-agent-run', agent_run, '--recover-task', task,
                   '--source-run', args.source_run, '--metal-max-ops', '1', '--metal-max-mb', '1',
                   '--image-apc', '--runtime-validation-run', diagnostic.name]
        if args.vector_attention:
            command += ['--vector-attention']
        index = TASKS.index(task)
        if index:
            command += ['--start-after', TASKS[index - 1]]
        child = launch(command, source / 'runtime-repair-queue.log')
        save('agent_continuing', current_run=run_id, queue_pid=child.pid)
        child.wait()
        queue_state = json.loads((ROOT / 'runs' / run_id / 'state.json').read_text())
        save('queue_terminal', final_queue_state=queue_state)
        if queue_state.get('status') == 'needs_attention':
            notify('Agent续跑发生故障，已保存断点和证据，自动检查将继续处理。')
    except Exception as exc:
        save('needs_diagnosis', error=f'{type(exc).__name__}: {exc}')
        notify('测试恢复监督器出现故障，已保存诊断状态。')
        raise


if __name__ == '__main__':
    main()
