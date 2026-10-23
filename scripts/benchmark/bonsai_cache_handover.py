#!/usr/bin/env python3
"""Hold scheduling only; let the current harness finish before a cache-on phase."""
import json
import os
import signal
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'runs/bonsai-agent-web-prefill256-20261001'
TARGET = 'bonsai-agent-web-cache-20261001'
QUEUE_PID = 52116
HARNESS_PID = 52135
SERVER_PID = 52134


def status(pid):
    result = subprocess.run(['ps', '-p', str(pid), '-o', 'stat='], capture_output=True, text=True)
    return result.stdout.strip()


def record(**fields):
    fields['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    temporary = SOURCE / 'cache-handover.json.tmp'
    temporary.write_text(json.dumps(fields, ensure_ascii=False, indent=2))
    temporary.replace(SOURCE / 'cache-handover.json')


def main():
    state = json.loads((SOURCE / 'state.json').read_text())
    if state.get('server_pid') != SERVER_PID or state.get('agent_harness_pid') != HARNESS_PID:
        raise RuntimeError('live task changed; refuse to signal a different job')
    command = subprocess.check_output(['ps', '-p', str(QUEUE_PID), '-o', 'command='], text=True)
    if SOURCE.name not in command or 'bonsai_frontend_queue.py' not in command:
        raise RuntimeError('queue identity mismatch')
    task = state['current_task']
    record(status='waiting_for_current_task', task=task, queue_pid=QUEUE_PID,
           harness_pid=HARNESS_PID, target_run=TARGET,
           note='Only scheduler held. Agent, model and resource collectors keep running.')
    # The old process cannot hot-reload a between-task control. Hold just its
    # scheduler, not the Agent/model process group; prevents a next-task race.
    os.kill(QUEUE_PID, signal.SIGSTOP)
    held = True
    try:
        while status(HARNESS_PID) and not status(HARNESS_PID).startswith('Z'):
            time.sleep(5)
        # Current harness has exited naturally. Deliver graceful shutdown
        # before continuing the old scheduler so it cannot start another task.
        os.kill(QUEUE_PID, signal.SIGTERM)
        os.kill(QUEUE_PID, signal.SIGCONT)
        held = False
        for _ in range(60):
            if not status(SERVER_PID) and (not status(QUEUE_PID) or status(QUEUE_PID).startswith('Z')):
                break
            time.sleep(1)
        else:
            raise RuntimeError('owned server did not stop; do not start another model')
        folders = sorted((ROOT / 'frontend-comparison/runs').glob(task + '-local-bonsai-27b-mlx-2bit-max-*'))
        if not folders or not (folders[-1] / 'run.completed-at').exists():
            raise RuntimeError('current task has no terminal harness artifact')
        from collect_agent_speed import parse_log
        with (SOURCE / 'server.log').open() as handle:
            rows, _ = parse_log(handle)
        if any(row['status'] != 'terminal_success' for row in rows):
            raise RuntimeError('old task has incomplete/failed runtime requests; retain and diagnose')
        from collect_agent_speed import collect
        collect(SOURCE, ROOT / 'artifacts/Qwen3.8量化对比/数据与复现/数据')
        record(status='starting_cache_phase', task=task, preserved_agent_run=str(folders[-1].relative_to(ROOT)),
               target_run=TARGET)
        command = [str(ROOT / '.venv/bin/python'), str(ROOT / 'scripts/benchmark/bonsai_frontend_queue.py'),
                   '--run-id', TARGET, '--enable-apc', '--start-after', task, '--source-run', SOURCE.name]
        with (ROOT / 'runs' / (TARGET + '.launch.log')).open('a') as log:
            child = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                                     stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        record(status='cache_phase_launched_not_yet_verified', task=task, target_run=TARGET,
               next_queue_pid=child.pid, preserved_agent_run=str(folders[-1].relative_to(ROOT)))
    except BaseException as exc:
        record(status='needs_attention', error=str(exc), target_run=TARGET)
        raise
    finally:
        if held:
            os.kill(QUEUE_PID, signal.SIGCONT)


if __name__ == '__main__':
    main()
