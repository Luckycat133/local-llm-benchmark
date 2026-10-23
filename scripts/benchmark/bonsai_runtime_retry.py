#!/usr/bin/env python3
"""Finite continuation retries after runtime failure, never reset model code."""
import json
import socket
import subprocess
import time
from pathlib import Path
from bonsai_frontend_queue import TASKS

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = 'bonsai-agent-web-recovery-20261001'
CONTROL = ROOT / 'runs' / ORIGINAL


def live(pid):
    result = subprocess.run(['ps', '-p', str(pid), '-o', 'stat='], capture_output=True, text=True)
    return bool(result.stdout.strip()) and not result.stdout.strip().startswith('Z')


def main():
    run_id, pid = ORIGINAL, 84560
    progress = {'status': 'watching', 'source_run': ORIGINAL, 'max_additional_continuations': 2,
                'attempts': [], 'current_run': run_id, 'queue_pid': pid}
    def save():
        progress['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        temp = CONTROL / 'runtime-retries.json.tmp'
        temp.write_text(json.dumps(progress, ensure_ascii=False, indent=2))
        temp.replace(CONTROL / 'runtime-retries.json')
    save()
    for attempt in range(1, 3):
        while live(pid):
            time.sleep(10)
        state = json.loads((ROOT / 'runs' / run_id / 'state.json').read_text())
        if state.get('error') != 'runtime request failure; harness success is not runtime success':
            progress.update(status='no_runtime_retry_required', final_queue_status=state['status'])
            save()
            return
        task = state['current_task']
        entries = [entry for entry in state['completed'] if entry['task'] == task]
        if not entries or not entries[-1]['run_paths']:
            progress.update(status='needs_attention', reason='No saved Agent checkpoint to continue')
            save()
            return
        source = Path(entries[-1]['run_paths'][-1]).name
        # Queue/handover service owner cleans up asynchronously. Do not kill an
        # unrelated service or load another model while the endpoint remains.
        for _ in range(90):
            with socket.socket() as probe:
                busy = probe.connect_ex(('127.0.0.1', 8000)) == 0
            if not busy:
                break
            time.sleep(1)
        else:
            progress.update(status='needs_attention', reason='Previous service endpoint still occupied')
            save()
            return
        next_id = f'{ORIGINAL}-runtime-retry{attempt}'
        command = [str(ROOT / '.venv/bin/python'), str(ROOT / 'scripts/benchmark/bonsai_frontend_queue.py'),
                   '--run-id', next_id, '--recover-agent-run', source, '--recover-task', task, '--source-run', run_id]
        index = TASKS.index(task)
        if index:
            command += ['--start-after', TASKS[index - 1]]
        with (CONTROL / 'runtime-retries.log').open('a') as log:
            child = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        progress['attempts'].append({'attempt': attempt, 'run_id': next_id, 'task': task, 'source_agent_run': source})
        run_id, pid = next_id, child.pid
        progress.update(current_run=run_id, queue_pid=pid, status='watching_retry')
        save()
    while live(pid):
        time.sleep(10)
    progress.update(status='retry_limit_reached_or_finished', final_queue_state=json.loads(
        (ROOT / 'runs' / run_id / 'state.json').read_text()))
    save()


if __name__ == '__main__':
    main()
