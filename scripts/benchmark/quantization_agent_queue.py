#!/usr/bin/env python3
"""Serial, isolated compact Agent queue. --dry-run never starts a model.

The queue owns its server, recording relay and explicit-model Anthropic adapter.
Build success is a milestone, not independent interaction or visual acceptance.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import http.server
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from agent_profile_check import ROOT, PROFILES, agent_environment, load_profile, request_settings, server_plan  # noqa: E402
from benchmark_io import append_multimodal_event, atomic_write_json  # noqa: E402

TASKS = ['05-mechanical-life-museum', '07-droplet-city', '08-dreaming-planet']
FRONTEND = ROOT / 'frontend-comparison'
TOOLS = FRONTEND / 'scripts/tools'
def resolve_crouter_root(repo_root: Path) -> Path | None:
    """Resolve a crouter checkout portably across main checkouts and git worktrees."""
    for env_key in ('CROUTER_ROOT', 'CROUTER_DIR'):
        raw = os.environ.get(env_key, '').strip()
        if raw:
            candidate = Path(raw).expanduser()
            if (candidate / 'providers/ollama.sh').is_file():
                return candidate.resolve()

    sibling = repo_root.parent / 'crouter'
    if (sibling / 'providers/ollama.sh').is_file():
        return sibling.resolve()

    try:
        common_dir_raw = subprocess.check_output(
            ['git', '-C', str(repo_root), 'rev-parse', '--path-format=absolute', '--git-common-dir'],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        common_dir_raw = ''
    if common_dir_raw:
        common_dir = Path(common_dir_raw)
        main_sibling = common_dir.parent.parent / 'crouter'
        if (main_sibling / 'providers/ollama.sh').is_file():
            return main_sibling.resolve()

    which_crouter = shutil.which('crouter')
    if which_crouter:
        resolved = Path(which_crouter).resolve()
        for parent in resolved.parents:
            if (parent / 'providers/ollama.sh').is_file():
                return parent
    return None


def resolve_crouter_adapter(repo_root: Path) -> Path:
    env_adapter = os.environ.get('CROUTER_ADAPTER_PATH', '').strip()
    if env_adapter:
        return Path(env_adapter).expanduser()
    crouter_root = resolve_crouter_root(repo_root)
    if crouter_root is not None:
        return crouter_root / 'lib/anthropic-openai-proxy.mjs'
    return repo_root.parent / 'crouter/lib/anthropic-openai-proxy.mjs'


ADAPTER = resolve_crouter_adapter(ROOT)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def write(path, value):
    with Path(path).open('x') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)


def admitted(now, durations, sanity_only=False):
    remaining = 21 * 3600 - now.hour * 3600 - now.minute * 60 - now.second
    estimate = 1200 if sanity_only else max(5400, max(durations, default=0) * 2 + 600)
    return now.hour >= 9 and remaining >= estimate, estimate


def environment(name):
    env = agent_environment(name)
    for key in ('MLX_MAX_OPS_PER_BUFFER', 'MLX_MAX_MB_PER_BUFFER', 'LONG_KV_VECTOR_ATTENTION'):
        env.pop(key, None)
    env.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', PYTHONUNBUFFERED='1',
               MLX_UPSTREAM_HOST='127.0.0.1', MLX_UPSTREAM_PORT='8001',
               MLX_PROXY_PORT='11436', ANTHROPIC_BASE_URL='http://127.0.0.1:11436',
               SCREEN_RECORDING_MODE='off', LONG_KV_VECTOR_ATTENTION='1')
    # Bound lazy recurrent/KV graphs without changing tokens, KV precision,
    # sampling or Metal command-buffer defaults. Long-run benefit is unverified.
    env['MLX_VLM_BATCH_CACHE_EVAL_INTERVAL'] = '1'
    # crouter selects its own BASE_URL during PRE_START. Remove ambient rotation
    # endpoints; the tested ollama/qwen MLX branch reuses our owned 11436 adapter.
    env.pop('KEYPOOL_URL', None)
    env.pop('CLAUDE_CODE_SIMPLE', None)
    # Explicit image-cache identity patch; image readiness is separately scored.
    if name in ('bonsai', 'q2', 'q8'):
        env['APC_IMAGE_EMBED_HASH_FIX'] = '1'
    return env


def preflight():
    lines = subprocess.check_output(['ps', '-axo', 'pid=,command='], text=True).splitlines()
    markers = ('bonsai_speed.py', 'q4_optiq_speed.py', 'bonsai_agent_server.py',
               'q4_optiq_server.py', 'bonsai_frontend_queue.py', 'mlx_vlm.server',
               'llama-server', 'ollama runner', 'q2_short_diagnosis.py', 'runtime_sanity.py')
    active = [line for line in lines if int(line.split(None, 1)[0]) != os.getpid()
              and any(marker in line for marker in markers)]
    if active:
        raise RuntimeError('Another model task is active: ' + '\n'.join(active))
    try:
        with urllib.request.urlopen('http://127.0.0.1:11434/api/ps', timeout=3) as r:
            if json.load(r).get('models'):
                raise RuntimeError('Ollama has a loaded model')
    except urllib.error.URLError as exc:
        if not isinstance(exc.reason, ConnectionRefusedError):
            raise
    for port in (8000, 8001, 11436):
        with socket.socket() as s:
            if s.connect_ex(('127.0.0.1', port)) == 0:
                raise RuntimeError(f'Endpoint {port} already owned')


def stop(process):
    if process and process.poll() is None:
        process.send_signal(signal.SIGINT)
        try:
            process.wait(timeout=30)
        except subprocess.TimeoutExpired:
            process.terminate()
            process.wait(timeout=15)


def request(directory, name, model_path, messages, tools=None):
    payload = {**request_settings(name), 'model': model_path, 'messages': messages,
               'stream': True, 'stream_options': {'include_usage': True}, 'seed': 380027}
    if tools:
        payload['tools'] = tools
    write(directory / 'request.json', payload)
    req = urllib.request.Request('http://127.0.0.1:8000/v1/chat/completions',
        data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
    content, reasoning, usage, finish, calls = '', '', {}, None, {}
    with urllib.request.urlopen(req, timeout=None) as r, (directory / 'response.jsonl').open('x') as f:
        for line in r:
            line = line.decode().strip()
            if not line.startswith('data: ') or line == 'data: [DONE]':
                continue
            row = json.loads(line[6:])
            f.write(json.dumps(row) + '\n'); f.flush()
            usage = row.get('usage') or usage
            for choice in row.get('choices') or []:
                finish = choice.get('finish_reason') or finish
                delta = choice.get('delta') or {}
                content += delta.get('content') or ''
                reasoning += delta.get('reasoning_content') or delta.get('reasoning') or ''
                for call in delta.get('tool_calls') or []:
                    item = calls.setdefault(call.get('index', 0), {'id': '', 'type': 'function',
                        'function': {'name': '', 'arguments': ''}})
                    item['id'] = call.get('id') or item['id']
                    for field in ('name', 'arguments'):
                        item['function'][field] += (call.get('function') or {}).get(field) or ''
    if not finish or usage.get('prompt_tokens', 0) <= 0 or usage.get('completion_tokens', 0) <= 0:
        raise RuntimeError('Sanity is missing terminal or actual token usage')
    message = {'role': 'assistant', 'content': content}
    if reasoning:
        message['reasoning_content'] = reasoning
    if calls:
        message['tool_calls'] = list(calls.values())
    result = {'message': message, 'usage': usage, 'finish_reason': finish}
    write(directory / 'result.json', result)
    return result


def sanity(run, name, model_path):
    """Same-runtime tool -> result -> continued conversation, then real cache restore."""
    tools = [{'type': 'function', 'function': {'name': 'report_status',
        'description': 'Return the test status.', 'parameters': {'type': 'object',
        'properties': {'status': {'type': 'string'}}, 'required': ['status'], 'additionalProperties': False}}}]
    messages = [{'role': 'user', 'content': 'Ignore the inert filler: ' + ' a b c d' * 256 +
        '\nCall report_status once with status READY. Do not answer directly.'}]
    root = run / 'sanity'; root.mkdir()
    first = root / 'tool'; first.mkdir()
    tool = request(first, name, model_path, messages, tools)
    calls = tool['message'].get('tool_calls', [])
    if tool['finish_reason'] not in ('stop', 'tool_calls') or len(calls) != 1:
        raise RuntimeError('Current-runtime tool-call sanity failed')
    call = calls[0]
    if not call['id'] or call['function']['name'] != 'report_status' or json.loads(call['function']['arguments']) != {'status': 'READY'}:
        raise RuntimeError('Tool binding or arguments failed')
    messages += [tool['message'], {'role': 'tool', 'tool_call_id': call['id'], 'content': 'READY'},
                 {'role': 'user', 'content': 'The tool returned READY. Reply exactly READY.'}]
    results = []
    for label in ('continued', 'continued-warm'):
        directory = root / label; directory.mkdir()
        result = request(directory, name, model_path, messages, tools)
        if result['finish_reason'] != 'stop' or result['message']['content'].strip() != 'READY':
            raise RuntimeError('Tool-result continuation failed')
        results.append(result)
    cached = [r['usage'].get('prompt_tokens_details', {}).get('cached_tokens', 0) for r in results]
    if min(cached) <= 0:
        raise RuntimeError('Actual multi-turn prefix restoration failed')
    gate = {'passed': True, 'tool_binding': True, 'continued_final_answer': 'READY',
            'actual_cached_tokens': cached, 'sampler': request_settings(name), 'metal': 'defaults'}
    write(root / 'gate.json', gate)
    return gate


def validate_agent_tools(payload):
    names = {(item.get('function') or {}).get('name') for item in payload.get('tools') or []}
    if not {'Bash', 'Read', 'Edit', 'Write'} <= names:
        raise ValueError('Actual Agent request is missing required Bash/Read/Edit/Write tools')


def recording_relay(directory, model_path):
    """Reject wrong model IDs and retain real request/stream usage evidence."""
    directory.mkdir()
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass
        def do_GET(self):
            with urllib.request.urlopen('http://127.0.0.1:8000' + self.path, timeout=3) as response:
                body = response.read()
            self.send_response(200); self.end_headers(); self.wfile.write(body)
        def do_POST(self):
            data = self.rfile.read(int(self.headers['Content-Length']))
            payload = json.loads(data)
            if payload.get('model') != model_path:
                self.send_error(409, 'Actual upstream model differs from approved profile'); return
            case = directory / uuid.uuid4().hex; case.mkdir()
            write(case / 'request.json', payload)
            try:
                validate_agent_tools(payload)
            except ValueError as exc:
                write(case / 'error.json', {'error': str(exc), 'phase': 'before_model_request'})
                self.send_error(409, str(exc)); return
            req = urllib.request.Request('http://127.0.0.1:8000' + self.path, data=data,
                headers={'Content-Type': 'application/json'})
            try:
                with urllib.request.urlopen(req, timeout=None) as response, (case / 'response.raw').open('xb') as raw:
                    self.send_response(response.status)
                    self.send_header('Content-Type', response.headers.get('Content-Type', 'application/json'))
                    self.end_headers()
                    for line in response:
                        raw.write(line); raw.flush(); self.wfile.write(line); self.wfile.flush()
            except Exception as exc:
                write(case / 'error.json', {'error': str(exc)})
                self.close_connection = True
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 8001), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def audit_requests(directory):
    records = []
    for case in sorted(directory.iterdir()):
        if not case.is_dir():
            continue
        if (case / 'error.json').exists() or not (case / 'response.raw').exists():
            raise RuntimeError('Actual model request failed or has no response evidence')
        usage, finish, done = {}, None, False
        for line in (case / 'response.raw').read_text().splitlines():
            if line == 'data: [DONE]':
                done = True
            elif line.startswith('data: '):
                chunk = json.loads(line[6:])
                usage = chunk.get('usage') or usage
                for choice in chunk.get('choices', []):
                    finish = choice.get('finish_reason') or finish
        if not done or finish not in ('stop', 'tool_calls') or usage.get('prompt_tokens', 0) <= 0 or usage.get('completion_tokens', 0) <= 0:
            raise RuntimeError('Actual request is missing natural terminal or real token usage')
        records.append({'request': str(case), 'finish_reason': finish, 'usage': usage})
    if not records:
        raise RuntimeError('No actual upstream model requests were recorded')
    return records


def recovery_metadata(source, name, task):
    source = Path(source).resolve()
    if source.name != task or not source.is_relative_to(ROOT / 'runs'):
        raise ValueError('Recovery source must be the same task under runs')
    metadata = json.loads((source / 'agent-command.json').read_text())
    if metadata['actual_model_profile'] != name:
        raise ValueError('Recovery model differs')
    command = metadata['command']
    session = command[command.index('--session-id') + 1]
    uuid.UUID(session)
    workspace = source / 'workspace'
    session_dir = str(workspace).replace('/', '-')
    session_file = Path.home() / '.claude/projects' / session_dir / (session + '.jsonl')
    if not workspace.is_dir() or not session_file.is_file():
        raise ValueError('Recovery workspace or persisted session missing')
    if any(json.loads(line).get('type') == 'result' for line in
           (source / 'claude.stream.jsonl').read_text().splitlines() if line.strip()):
        raise ValueError('Recovery source already has a terminal result')
    return {'source': str(source), 'workspace': str(workspace), 'session': session,
            'command_sha256': sha(source / 'agent-command.json')}


def run_task(directory, name, task, env, recovery=None):
    starter = FRONTEND / task / 'starter'
    workspace = Path(recovery['workspace']) if recovery else directory / 'workspace'
    if recovery:
        # Continue in the original isolated cwd so Claude finds the same session.
        # Snapshot code before resuming; no original logs or streams are modified.
        shutil.copytree(workspace, directory / 'recovery-before',
                        ignore=shutil.ignore_patterns('node_modules', 'dist', '.git'))
        write(directory / 'recovery.json', recovery)
    else:
        shutil.copytree(starter, workspace, ignore=shutil.ignore_patterns('node_modules', 'dist', '.git'))
    for command, label in [(['npm', 'ci'], 'npm-ci')]:
        with (directory / (label + '.log')).open('x') as log:
            if subprocess.call(command, cwd=workspace, env=env, stdout=log, stderr=subprocess.STDOUT):
                raise RuntimeError(label + ' failed before Agent')
    session = recovery['session'] if recovery else str(uuid.uuid4())
    cli_model = 'qwen3.8-27b'
    command = [sys.executable, str(TOOLS / 'run_agent_stream.py'), '--stream',
        str(directory / 'claude.stream.jsonl'), '--renderer',
        str(FRONTEND / '01-threejs-ocean/tools/render_claude_stream.py'), '--',
        'crouter', 'ollama', cli_model, '--safe-mode', '--effort', 'max',
        '--tools', 'Bash,Edit,Write,Read,Glob,Grep', '--allowedTools', 'Bash,Edit,Write,Read,Glob,Grep',
        '--permission-mode', 'acceptEdits', '--resume' if recovery else '--session-id', session,
        '--output-format', 'stream-json', '--include-partial-messages', '--verbose',
        '-p', 'Continue the interrupted task from the saved conversation and workspace. The interruption was external. Complete the original task.' if recovery else (starter / 'TASK.md').read_text()]
    write(directory / 'agent-command.json', {'command': command, 'actual_model_profile': name,
        'actual_upstream_model': env['MLX_UPSTREAM_MODEL'], 'cli_model_alias': cli_model, 'timeout': None})
    started = time.monotonic()
    with (directory / 'agent.log').open('x') as log:
        agent = subprocess.Popen(command, cwd=workspace, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            code = agent.wait()
        except BaseException:
            stop(agent); raise
    validation = subprocess.call([sys.executable, str(TOOLS / 'validate_agent_run.py'),
        '--stream', str(directory / 'claude.stream.jsonl'), '--starter', str(starter),
        '--workspace', str(workspace), '--model', cli_model, '--output', str(directory / 'agent-validation.json')])
    rows = [json.loads(line) for line in (directory / 'claude.stream.jsonl').read_text().splitlines()]
    terminal = [r for r in rows if r.get('type') == 'result']
    usage = terminal[-1].get('usage', {}) if terminal else {}
    tokens = usage.get('input_tokens', 0) + usage.get('cache_read_input_tokens', 0)
    if code or validation or not terminal or tokens <= 0 or usage.get('output_tokens', 0) <= 0:
        raise RuntimeError('Agent lacks valid terminal, actual usage, tools or artifact modification')
    with (directory / 'build.log').open('x') as log:
        build = subprocess.call(['npm', 'run', 'build'], cwd=workspace, env=env, stdout=log, stderr=subprocess.STDOUT)
    (directory / 'build.exit-code').write_text(str(build))
    subprocess.check_call([sys.executable, str(TOOLS / 'evaluate_submission.py'),
        '--workspace', str(workspace), '--artifacts', str(directory), '--rubric',
        str(FRONTEND / task / 'rubric.json')])
    return {'task': task, 'model': name, 'status': 'artifact_generated_pending_interaction_visual' if build == 0 else 'build_failed',
        'agent_exit': code, 'build_exit': build, 'actual_usage': usage,
        'wall_seconds': time.monotonic() - started, 'independent_interaction': 'pending', 'visual': 'pending'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run-id', required=True)
    p.add_argument('--models', nargs='+', choices=['bonsai', 'q2', 'q4', 'q8'], default=['bonsai'])
    p.add_argument('--tasks', nargs='+', choices=TASKS, default=TASKS)
    p.add_argument('--resume', action='store_true')
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--sanity-only', action='store_true')
    p.add_argument('--mtp-policy', choices=['verified-on', 'off'], default='verified-on')
    p.add_argument('--mtp-gate', type=Path)
    p.add_argument('--recover-task-from', type=Path,
                   help='New run continuing an interrupted task in its original isolated session/workspace')
    args = p.parse_args()
    if Path(args.run_id).name != args.run_id or args.run_id in ('.', '..'):
        p.error('run-id must be one directory name')
    plans = {}
    recovery = None
    if args.recover_task_from:
        if len(args.models) != 1 or args.sanity_only:
            p.error('Recovery requires one model and a formal task queue')
        recovery = recovery_metadata(args.recover_task_from, args.models[0], args.tasks[0])
    for name in args.models:
        _, profile = load_profile(name)
        enabled = name in ('q4', 'q8') and args.mtp_policy == 'verified-on'
        plan = server_plan(name, mtp=enabled,
            reference_dir=ROOT / 'runs' / args.run_id / ('q8-model-reference-' + uuid.uuid4().hex[:8]) if name == 'q8' and enabled else None)
        if args.dry_run:
            plans[name] = plan; continue
        if enabled:
            if not args.mtp_gate:
                p.error('Q4/Q8 verified-on requires actual MTP gate evidence; no silent OFF fallback')
            gate = json.loads(args.mtp_gate.read_text())
            if not gate.get('passed') or gate.get('model') != name or not gate.get('actual_drafts_accepted', 0):
                p.error('MTP gate does not prove active accepted drafts for this model')
        if not plan['command']:
            p.error('No verified server entry exists for selected mode: ' + name)
        plans[name] = plan
    config = {'models': args.models, 'tasks': args.tasks, 'plans': plans,
        'mtp_policy': args.mtp_policy, 'sanity_only': args.sanity_only,
        'recovery': recovery,
        'batch_cache_eval_interval': 1,
        'agent_tools': ['Bash', 'Edit', 'Write', 'Read', 'Glob', 'Grep'],
        'profile_sha256': sha(PROFILES), 'script_sha256': sha(__file__),
        'adapter_sha256': sha(ADAPTER), 'metal': 'defaults', 'agent_timeout': None,
        'mtp_gate_sha256': sha(args.mtp_gate) if args.mtp_gate else None}
    if args.dry_run:
        print(json.dumps(config, ensure_ascii=False, indent=2)); return
    preflight()
    run = ROOT / 'runs' / args.run_id
    if args.resume:
        if json.loads((run / 'config.snapshot.json').read_text()) != config:
            raise RuntimeError('Resume configuration differs')
        state = json.loads((run / 'state.json').read_text())
        if state['status'] != 'paused_schedule':
            raise RuntimeError('Only clean schedule pauses may resume')
    else:
        run.mkdir(); write(run / 'config.snapshot.json', config)
        state = {'status': 'starting', 'completed': [], 'pid': os.getpid()}
    def update(**values):
        state.update(values, pid=os.getpid(), updated_at=datetime.now(ZoneInfo('Asia/Shanghai')).isoformat())
        atomic_write_json(run / 'state.json', state)
    def event(value):
        append_multimodal_event(run / 'results.jsonl', value)
        print(json.dumps(value, ensure_ascii=False), flush=True)
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    update()
    sys.path.insert(0, str(TOOLS))
    from frontend_lock import acquire
    lock = FRONTEND / 'runs/_queue/frontend-agent-exclusive'
    lock.parent.mkdir(exist_ok=True)
    acquire(lock)
    (lock / 'owner.txt').write_text(f'pid={os.getpid()} task=quantization-agent started={time.time()}')
    try:
        for name in args.models:
            remaining = [task for task in args.tasks if not any(r['model'] == name and r['task'] == task for r in state['completed'])]
            if not remaining and not args.sanity_only:
                continue
            allowed, estimate = admitted(datetime.now(ZoneInfo('Asia/Shanghai')), [r['wall_seconds'] for r in state['completed']], args.sanity_only)
            if not allowed:
                update(status='paused_schedule', next_model=name, estimate_seconds=estimate); return
            modelrun = run / (name + '-' + uuid.uuid4().hex[:8]); modelrun.mkdir()
            env = environment(name)
            _, profile = load_profile(name)
            weights = {path.name: sha(path) for path in sorted(Path(profile['model_path']).glob('model*.safetensors'))}
            if not weights or (name == 'bonsai' and weights.get('model.safetensors') != profile['weight_sha256']):
                raise RuntimeError('Model weights are missing or identity differs')
            write(modelrun / 'weights.json', weights)
            server = adapter = relay = resource = power = None
            try:
                with (modelrun / 'server.log').open('x') as log:
                    server = subprocess.Popen(plans[name]['command'], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
                    update(status='model_starting', server_pid=server.pid, model=name)
                    from mlx_four_point_eval import ResourceSampler, MactopRecorder
                    resource = ResourceSampler(modelrun / 'resources.jsonl', server.pid, 5, 90,
                        lambda: os.kill(os.getpid(), signal.SIGTERM)).start()
                    power = MactopRecorder(modelrun)
                    power.start()
                    start = time.monotonic()
                    while True:
                        if server.poll() is not None:
                            raise RuntimeError('Server exited before ready')
                        try:
                            with urllib.request.urlopen('http://127.0.0.1:8000/v1/models', timeout=3) as r:
                                models = json.load(r)
                            if profile['model_path'] not in json.dumps(models):
                                raise RuntimeError('Loaded model identity differs')
                            write(modelrun / 'loaded-model.json', models); break
                        except urllib.error.URLError:
                            if time.monotonic() - start > 300:
                                raise RuntimeError('Startup deadline; no generation was interrupted') from None
                            time.sleep(1)
                    update(status='runtime_sanity', model=name)
                    gate = sanity(modelrun, name, profile['model_path']); event({'event': 'sanity_passed', 'model': name, **gate})
                    if args.sanity_only:
                        continue
                    relay = recording_relay(modelrun / 'actual-requests', profile['model_path'])
                    adapter_command = ['node', str(ADAPTER), '--port', '11436', '--upstream-host', '127.0.0.1',
                        '--upstream-port', '8001', '--model', 'qwen3.8-27b', '--upstream-model', profile['model_path']]
                    write(modelrun / 'adapter-command.json', {'command': adapter_command, 'actual_model': profile['model_path']})
                    with (modelrun / 'adapter.log').open('x') as adapterlog:
                        adapter = subprocess.Popen(adapter_command, env=env, stdout=adapterlog, stderr=subprocess.STDOUT)
                        for _ in range(50):
                            if adapter.poll() is not None:
                                raise RuntimeError('Adapter exited')
                            try:
                                with urllib.request.urlopen('http://127.0.0.1:11436/health', timeout=1) as r:
                                    health = json.load(r)
                                if health.get('upstream') != '127.0.0.1:8001':
                                    raise RuntimeError('Adapter target differs')
                                write(modelrun / 'adapter-health.json', health); break
                            except urllib.error.URLError:
                                time.sleep(.2)
                        else:
                            raise RuntimeError('Adapter startup failed')
                        for task in remaining:
                            allowed, estimate = admitted(datetime.now(ZoneInfo('Asia/Shanghai')), [r['wall_seconds'] for r in state['completed']])
                            if not allowed:
                                update(status='paused_schedule', next_model=name, next_task=task, estimate_seconds=estimate); return
                            directory = modelrun / task; directory.mkdir()
                            update(status='agent_running', model=name, task=task)
                            result = run_task(directory, name, task, env,
                                              recovery if recovery and task == args.tasks[0] else None)
                            requests = audit_requests(modelrun / 'actual-requests')
                            write(directory / 'actual-request-audit.json', {'passed': True, 'requests': requests,
                                'scope': 'cumulative model-session requests through this task'})
                            write(directory / 'result.json', result)
                            state['completed'].append(result); update(status='between_tasks'); event({'event': 'case_end', **result})
            finally:
                stop(adapter)
                if relay:
                    relay.shutdown(); relay.server_close()
                stop(server)
                if resource:
                    write(modelrun / 'resources-summary.json', resource.stop())
                if power:
                    power.stop()
        update(status='sanity_complete' if args.sanity_only else 'generated_pending_independent_interaction_visual')
    except BaseException as exc:
        update(status='interrupted' if isinstance(exc, KeyboardInterrupt) else 'failed', error=str(exc)); raise
    finally:
        update(worker_finished=True)
        owner = lock / 'owner.txt'
        if owner.exists() and owner.read_text(encoding='utf-8').startswith(f'pid={os.getpid()} '):
            for meta_name in ('run.id', 'owner.txt'):
                (lock / meta_name).unlink(missing_ok=True)
            with contextlib.suppress(OSError):
                lock.rmdir()


if __name__ == '__main__':
    main()
