#!/usr/bin/env python3
"""Two non-web Agent tasks with external fixed tests; preparation defaults to dry-run."""
import argparse
from contextlib import contextmanager
from datetime import datetime
import difflib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from zoneinfo import ZoneInfo

import quantization_agent_queue as common
from agent_tasks import add_large_reference_tree, extract_transcript_metrics

ROOT = common.ROOT
FIXTURES = ROOT / 'fixtures/agent_tasks'
TASKS = ('cross_file_flow', 'large_repo_change')
VERSION = 'engineering-agent-v1'


def manifest(path):
    return {str(p.relative_to(path)): common.sha(p) for p in sorted(path.rglob('*'))
            if p.is_file() and '__pycache__' not in p.parts}


def prepare(directory, task):
    source = FIXTURES / task
    workspace = directory / 'workspace'
    external = directory / 'fixed-scorer'
    shutil.copytree(source, workspace, ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(source / 'tests', external / 'tests', ignore=shutil.ignore_patterns('__pycache__'))
    if task == 'large_repo_change':
        add_large_reference_tree(workspace)
    record = {'task': task, 'fixture_sha256': manifest(source),
              'baseline_files': manifest(workspace), 'fixed_tests': manifest(external / 'tests')}
    common.write(directory / 'fixture.snapshot.json', record)
    return record


def fixed_score(directory):
    """Do not execute the Agent's tests; reject modifications to either test copy."""
    snapshot = json.loads((directory / 'fixture.snapshot.json').read_text())
    external = directory / 'fixed-scorer/tests'
    workspace = directory / 'workspace'
    fixed_unchanged = manifest(external) == snapshot['fixed_tests']
    workspace_tests_unchanged = manifest(workspace / 'tests') == snapshot['fixed_tests']
    if not fixed_unchanged or not workspace_tests_unchanged:
        return {'solved': False, 'status': 'tests_modified', 'fixed_tests_unchanged': fixed_unchanged,
                'workspace_tests_unchanged': workspace_tests_unchanged, 'test_returncode': None}
    # -I removes inherited Python paths and imports unittest before app code.
    script = 'import sys,unittest;sys.path.insert(0,sys.argv[1]);s=unittest.defaultTestLoader.discover(sys.argv[2]);r=unittest.TextTestRunner(verbosity=2).run(s);sys.exit(0 if r.wasSuccessful() else 1)'
    started = time.monotonic()
    result = subprocess.run([sys.executable, '-I', '-c', script, str(workspace), str(external)],
        cwd=directory / 'fixed-scorer', text=True, capture_output=True, timeout=300)
    (directory / 'fixed-tests.stdout.log').write_text(result.stdout)
    (directory / 'fixed-tests.stderr.log').write_text(result.stderr)
    unchanged_after = manifest(external) == snapshot['fixed_tests']
    return {'solved': result.returncode == 0 and unchanged_after, 'status': 'independently_scored',
            'fixed_tests_unchanged': unchanged_after, 'workspace_tests_unchanged': True,
            'test_returncode': result.returncode, 'test_wall_seconds': time.monotonic() - started,
            'test_command': [sys.executable, '-I', 'unittest discover from fixed-scorer/tests']}


def code_snapshot(workspace):
    return {str(p.relative_to(workspace)): p.read_text(errors='replace')
            for p in sorted(workspace.rglob('*')) if p.is_file()
            and not any(part in ('__pycache__', 'reference', '.git') for part in p.parts)}


def task_run(directory, model, task, env, requests):
    prepare(directory, task)
    workspace = directory / 'workspace'
    before = code_snapshot(workspace)
    previous = set(requests.iterdir())
    alias = 'qwen3.8-27b'
    command = [sys.executable, str(common.TOOLS / 'run_agent_stream.py'), '--stream',
        str(directory / 'claude.stream.jsonl'), '--renderer',
        str(common.FRONTEND / '01-threejs-ocean/tools/render_claude_stream.py'), '--',
        'crouter', 'ollama', alias, '--safe-mode', '--effort', 'max',
        '--tools', 'Bash,Edit,Write,Read,Glob,Grep', '--allowedTools', 'Bash,Edit,Write,Read,Glob,Grep',
        '--permission-mode', 'acceptEdits', '--session-id', str(uuid.uuid4()),
        '--output-format', 'stream-json', '--include-partial-messages', '--verbose',
        '-p', (workspace / 'TASK.md').read_text()]
    common.write(directory / 'command.json', {'command': command, 'model_profile': model,
        'upstream_model': env['MLX_UPSTREAM_MODEL'], 'reasoning_budget': None, 'timeout': None})
    started = time.monotonic()
    with (directory / 'agent.log').open('x') as log:
        worker = subprocess.Popen(command, cwd=workspace, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            code = worker.wait()
        except BaseException:
            common.stop(worker); raise
    transcript = (directory / 'claude.stream.jsonl').read_text()
    rows = [json.loads(line) for line in transcript.splitlines()]
    terminal = [r for r in rows if r.get('type') == 'result']
    usage = terminal[-1].get('usage', {}) if terminal else {}
    metrics = extract_transcript_metrics(transcript)
    initialized = any(r.get('type') == 'system' and r.get('subtype') == 'init' and r.get('model') == alias for r in rows)
    after = code_snapshot(workspace)
    diff = ''.join(''.join(difflib.unified_diff(before.get(name, '').splitlines(True), after.get(name, '').splitlines(True),
        fromfile='before/' + name, tofile='after/' + name)) for name in sorted(set(before) | set(after)))
    (directory / 'changes.diff').write_text(diff)
    changed = [name for name in sorted(set(before) | set(after)) if before.get(name) != after.get(name)]
    audit = common.audit_requests(requests)
    relevant = [r for r in audit if Path(r['request']) not in previous]
    common.write(directory / 'actual-request-audit.json', {'passed': bool(relevant), 'requests': relevant})
    process_valid = bool(code == 0 and initialized and terminal and not terminal[-1].get('is_error')
        and metrics['tool_calls'] > 0 and changed and relevant
        and usage.get('output_tokens', 0) > 0
        and usage.get('input_tokens', 0) + usage.get('cache_read_input_tokens', 0) > 0)
    score = fixed_score(directory)
    result = {'model': model, 'task': task, 'agent_exit': code, 'terminal': terminal[-1] if terminal else None,
        'actual_usage': usage, 'tools': metrics, 'changed_files': changed,
        'wall_seconds': time.monotonic() - started, 'process_valid': process_valid,
        'independent_score': score, 'solved': process_valid and score['solved']}
    result['status'] = 'solved' if result['solved'] else ('invalid_agent_run' if not process_valid else 'quality_failed')
    common.write(directory / 'result.json', result)
    return result


@contextmanager
def runtime(directory, model, plan, env):
    """Reuse exactly the compact queue's current-model sanity and isolation."""
    directory.mkdir()
    _, profile = common.load_profile(model)
    weights = {p.name: common.sha(p) for p in sorted(Path(profile['model_path']).glob('model*.safetensors'))}
    if not weights or (model == 'bonsai' and weights.get('model.safetensors') != profile['weight_sha256']):
        raise RuntimeError('Missing weights or Bonsai digest mismatch')
    common.write(directory / 'weights.json', weights)
    server = adapter = relay = resources = power = None
    with (directory / 'server.log').open('x') as log, (directory / 'adapter.log').open('x') as proxylog:
        try:
            server = subprocess.Popen(plan['command'], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
            from mlx_four_point_eval import ResourceSampler, MactopRecorder
            resources = ResourceSampler(directory / 'resources.jsonl', server.pid, 5, 90,
                lambda: os.kill(os.getpid(), signal.SIGTERM)).start()
            power = MactopRecorder(directory); power.start()
            start = time.monotonic()
            while True:
                if server.poll() is not None:
                    raise RuntimeError('Server exited before ready')
                try:
                    with urllib.request.urlopen('http://127.0.0.1:8000/v1/models', timeout=3) as response:
                        metadata = json.load(response)
                    if profile['model_path'] not in json.dumps(metadata):
                        raise RuntimeError('Actually loaded model differs')
                    common.write(directory / 'model.json', metadata); break
                except urllib.error.URLError:
                    if time.monotonic() - start > 300:
                        raise RuntimeError('Startup deadline exceeded before request') from None
                    time.sleep(1)
            common.sanity(directory, model, profile['model_path'])
            requests = directory / 'actual-requests'
            relay = common.recording_relay(requests, profile['model_path'])
            command = ['node', str(common.ADAPTER), '--port', '11436', '--upstream-host', '127.0.0.1',
                '--upstream-port', '8001', '--model', 'qwen3.8-27b', '--upstream-model', profile['model_path']]
            common.write(directory / 'adapter-command.json', {'command': command})
            adapter = subprocess.Popen(command, env=env, stdout=proxylog, stderr=subprocess.STDOUT)
            for _ in range(50):
                if adapter.poll() is not None:
                    raise RuntimeError('Adapter exited')
                try:
                    with urllib.request.urlopen('http://127.0.0.1:11436/health', timeout=1) as response:
                        health = json.load(response)
                    if health.get('upstream') != '127.0.0.1:8001':
                        raise RuntimeError('Adapter routing mismatch')
                    common.write(directory / 'adapter-health.json', health); break
                except urllib.error.URLError:
                    time.sleep(.2)
            else:
                raise RuntimeError('Adapter not ready')
            yield requests
        finally:
            common.stop(adapter)
            if relay:
                relay.shutdown(); relay.server_close()
            common.stop(server)
            if resources:
                common.write(directory / 'resources-summary.json', resources.stop())
            if power:
                power.stop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--models', nargs='+', choices=['bonsai', 'q2', 'q4', 'q8'], default=['bonsai'])
    parser.add_argument('--tasks', nargs='+', choices=TASKS, default=list(TASKS))
    parser.add_argument('--execute', action='store_true', help='Explicitly submit engineering Agent requests')
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--mtp-policy', choices=['verified-on', 'off'], default='verified-on')
    parser.add_argument('--mtp-gate', type=Path)
    args = parser.parse_args()
    if Path(args.run_id).name != args.run_id or args.run_id in ('.', '..'):
        parser.error('run-id must be one directory name')
    if len(set(args.tasks)) != len(args.tasks) or len(set(args.models)) != len(args.models):
        parser.error('duplicate model/task')
    plans = {name: common.server_plan(name, mtp=name in ('q4', 'q8') and args.mtp_policy == 'verified-on',
        reference_dir=ROOT / 'runs' / args.run_id / 'q8-model-reference' if name == 'q8' else None) for name in args.models}
    config = {'version': VERSION, 'models': args.models, 'tasks': args.tasks, 'plans': plans,
        'mtp_policy': args.mtp_policy, 'fixture_hashes': {task: manifest(FIXTURES / task) for task in args.tasks},
        'script_sha256': common.sha(__file__), 'shared_queue_sha256': common.sha(common.__file__),
        'profile_sha256': common.sha(common.PROFILES), 'adapter_sha256': common.sha(common.ADAPTER),
        'thinking_budget': None, 'agent_timeout': None, 'metal': 'defaults',
        'mtp_gate_sha256': common.sha(args.mtp_gate) if args.mtp_gate else None}
    if not args.execute:
        print(json.dumps(config, ensure_ascii=False, indent=2)); return
    for name, plan in plans.items():
        if not plan['command']:
            parser.error('No verified server entry for ' + name)
        if name in ('q4', 'q8') and args.mtp_policy == 'verified-on':
            gate = json.loads(args.mtp_gate.read_text()) if args.mtp_gate else {}
            if not gate.get('passed') or gate.get('model') != name or not gate.get('actual_drafts_accepted', 0):
                parser.error('Current-model accepted MTP draft gate required; no silent OFF')
    common.preflight()
    run = ROOT / 'runs' / args.run_id
    if args.resume:
        if json.loads((run / 'config.snapshot.json').read_text()) != config:
            raise RuntimeError('Resume configuration differs')
        state = json.loads((run / 'state.json').read_text())
        if state['status'] != 'paused_schedule':
            raise RuntimeError('Only clean schedule pauses may resume')
    else:
        run.mkdir(); common.write(run / 'config.snapshot.json', config)
        state = {'status': 'starting', 'completed': []}
    def update(**values):
        state.update(values, pid=os.getpid(), updated_at=datetime.now(ZoneInfo('Asia/Shanghai')).isoformat())
        temp = run / 'state.tmp'; temp.write_text(json.dumps(state, ensure_ascii=False, indent=2)); temp.replace(run / 'state.json')
    def event(value):
        with (run / 'results.jsonl').open('a') as out:
            out.write(json.dumps(value, ensure_ascii=False) + '\n')
        print(json.dumps(value, ensure_ascii=False), flush=True)
    sys.path.insert(0, str(common.TOOLS))
    from frontend_lock import acquire
    lock = common.FRONTEND / 'runs/_queue/frontend-agent-exclusive'
    acquire(lock)
    (lock / 'owner.txt').write_text(f'pid={os.getpid()} task=engineering-agent started={time.time()}')
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        update()
        for model in args.models:
            todo = [task for task in args.tasks if not any(r['model'] == model and r['task'] == task for r in state['completed'])]
            if not todo:
                continue
            allowed, estimate = common.admitted(datetime.now(ZoneInfo('Asia/Shanghai')), [r['wall_seconds'] for r in state['completed']])
            if not allowed:
                update(status='paused_schedule', next_model=model, admission_seconds=estimate); return
            directory = run / (model + '-' + uuid.uuid4().hex[:8])
            update(status='runtime_starting', model=model)
            with runtime(directory, model, plans[model], common.environment(model)) as requests:
                for task in todo:
                    allowed, estimate = common.admitted(datetime.now(ZoneInfo('Asia/Shanghai')), [r['wall_seconds'] for r in state['completed']])
                    if not allowed:
                        update(status='paused_schedule', next_model=model, next_task=task, admission_seconds=estimate); return
                    taskdir = directory / task; taskdir.mkdir()
                    update(status='agent_running', model=model, task=task)
                    result = task_run(taskdir, model, task, common.environment(model), requests)
                    state['completed'].append(result); update(status='between_tasks'); event({'event': 'case_end', **result})
                    if not result['process_valid']:
                        raise RuntimeError('Agent process evidence failed; do not submit another task')
        update(status='independently_scored', solved=sum(r['solved'] for r in state['completed']))
    except BaseException as exc:
        update(status='interrupted' if isinstance(exc, KeyboardInterrupt) else 'failed', error=str(exc)); raise
    finally:
        update(worker_finished=True)
        owner = lock / 'owner.txt'
        if owner.exists() and owner.read_text().startswith(f'pid={os.getpid()} '):
            owner.unlink(); lock.rmdir()


if __name__ == '__main__':
    main()
