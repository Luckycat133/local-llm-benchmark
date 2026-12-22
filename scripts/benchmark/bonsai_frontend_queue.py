#!/usr/bin/env python3
"""Own one Bonsai service and the fixed eight-task frontend Agent queue."""
import argparse
import hashlib
import json
import signal
import subprocess
import sys
import threading
import platform
from importlib.metadata import version
import time
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
try:
    from agent_profile_check import load_profile, agent_environment, PROFILES
    from benchmark_io import atomic_write_json
except ModuleNotFoundError:  # Module import by tests, rather than script execution.
    from scripts.benchmark.agent_profile_check import load_profile, agent_environment, PROFILES
    from scripts.benchmark.benchmark_io import atomic_write_json

ROOT = Path(__file__).resolve().parents[2]
CONTROL = ROOT / 'runs/bonsai-agent-web-20261001'
PACK = Path.home() / '.cache/huggingface/hub/models--ternary-bonsai-2-27b/snapshots/local'
TASKS = ['01-threejs-ocean', '02-product-landing', '03-energy-dashboard',
         '04-one-take-worlds', '05-mechanical-life-museum', '06-digital-life-lab',
         '07-droplet-city', '08-dreaming-planet']
COMPACT_PLAN = ROOT / 'configs/quantization_comparison_compact.json'


def compact_scope():
    plan = json.loads(COMPACT_PLAN.read_text())
    tasks = plan['agent']['tasks']
    if not tasks or len(tasks) != len(set(tasks)) or any(task not in TASKS for task in tasks):
        raise ValueError('invalid compact Agent task selection')
    return tasks, ROOT / plan['artifact_directory']


def admitted(now, durations):
    remaining = 21 * 3600 - (now.hour * 3600 + now.minute * 60 + now.second)
    estimate = max(5400, max(durations, default=0) * 2 + 600)
    return now.hour >= 9 and remaining >= estimate, estimate


def save(state):
    state['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    temp = CONTROL / 'state.json.tmp'
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2))
    temp.replace(CONTROL / 'state.json')


def get(path):
    with urllib.request.urlopen('http://127.0.0.1:8000' + path, timeout=3) as r:
        return json.load(r)


def main():
    global CONTROL
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', default=CONTROL.name)
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--prefill-step-size', type=int, default=load_profile('bonsai')[0]['prefill_step_size'])
    parser.add_argument('--enable-apc', action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument('--start-after', choices=TASKS)
    parser.add_argument('--source-run')
    parser.add_argument('--recover-agent-run')
    parser.add_argument('--recover-task', choices=TASKS, default=TASKS[0])
    parser.add_argument('--metal-max-ops', type=int)
    parser.add_argument('--metal-max-mb', type=int)
    parser.add_argument('--vector-attention', action='store_true')
    parser.add_argument('--image-apc', action='store_true')
    parser.add_argument('--runtime-validation-run')
    parser.add_argument('--runtime-integrity-run')
    parser.add_argument('--tasks', nargs='+', choices=TASKS)
    args = parser.parse_args()
    if args.start_after is not None and args.start_after not in TASKS:
        parser.error('invalid --start-after task')
    if any(value is not None and value < 1 for value in (args.metal_max_ops, args.metal_max_mb)):
        parser.error('Metal command buffer limits must be positive')
    common, profile = load_profile('bonsai')
    default_tasks, artifact_destination = compact_scope()
    selected_tasks = args.tasks or default_tasks
    if len(selected_tasks) != len(set(selected_tasks)):
        parser.error('duplicate Agent task selection')
    if args.recover_agent_run and args.recover_task not in selected_tasks:
        parser.error('recovery checkpoint is outside selected compact tasks; old evidence is preserved')
    if not args.image_apc:
        parser.error('formal queue requires verified image APC; changed runtime needs a new validated run')
    if args.image_apc:
        if not args.runtime_validation_run:
            parser.error('--image-apc requires --runtime-validation-run')
        if any(Path(value).name != value for value in (args.runtime_validation_run, args.runtime_integrity_run) if value):
            parser.error('runtime-validation-run must be a run directory name')
        from runtime_guardrails import validate_image_runtime_gate
        image_gate = validate_image_runtime_gate(ROOT / 'runs' / args.runtime_validation_run, PACK,
                                                 ROOT / 'scripts/benchmark',
                                                 integrity_run=ROOT / 'runs' / args.runtime_integrity_run if args.runtime_integrity_run else None)
        if image_gate['runtime_settings'] != {'prefill_step_size': args.prefill_step_size,
                'long_kv_vector_attention': args.vector_attention,
                'metal_command_buffer_limits': {'ops': args.metal_max_ops, 'mb': args.metal_max_mb}}:
            parser.error('runtime settings differ from the validated image stage')
    if not args.enable_apc:
        parser.error('formal Agent queue requires prefix cache; disabling it is not permitted')
    if args.prefill_step_size != common['prefill_step_size']:
        parser.error('prefill differs from the prepared profile; prepare a separate diagnostic run instead')
    if str(PACK) != profile['model_path']:
        raise RuntimeError('prepared profile and queue model identity differ')
    import socket
    with socket.socket() as probe:
        if probe.connect_ex(('127.0.0.1', 8000)) == 0:
            raise RuntimeError('model endpoint already owned; refusing a second model task')
    with urllib.request.urlopen('http://127.0.0.1:11434/api/ps', timeout=3) as response:
        if json.load(response).get('models'):
            raise RuntimeError('Ollama has loaded models; refusing concurrent large-model work')
    if not args.run_id or Path(args.run_id).name != args.run_id or args.run_id in {'.', '..'}:
        parser.error('run-id must be a single directory name')
    CONTROL = ROOT / 'runs' / args.run_id
    if CONTROL.exists() and not args.resume:
        raise RuntimeError('fresh queue id required; existing evidence preserved')
    if args.resume and not CONTROL.exists():
        raise RuntimeError('cannot resume a missing run')
    CONTROL.mkdir(exist_ok=args.resume)
    server_cmd = [str(ROOT / '.venv/bin/python'), str(ROOT / 'scripts/benchmark/bonsai_agent_server.py'), '--model', str(PACK),
                  '--host', '127.0.0.1', '--port', '8000', '--prefill-step-size', str(args.prefill_step_size),
                  '--max-tokens', '262144', '--enable-thinking']
    config = {'tasks': selected_tasks, 'provider': 'bonsai', 'model': 'ternary-bonsai-2-27b',
              'display_model': 'Bonsai', 'comparison_group': 'quantization_compact',
              'artifact_destination': str(artifact_destination.relative_to(ROOT)),
              'matrix_source': str(COMPACT_PLAN.relative_to(ROOT)),
              'matrix_sha256': hashlib.sha256(COMPACT_PLAN.read_bytes()).hexdigest(),
              'server_command': server_cmd, 'effort': 'max', 'thinking_budget_per_turn': None,
              'sampling': {'temperature': 1.0, 'top_p': 0.95, 'top_k': 20, 'min_p': 0.0,
                           'repetition_penalty': 1.0, 'presence_penalty': 0.0,
                           'frequency_penalty': 0.0},
              'model_reasoning_effort': 'xhigh',
              'server_default_max_output_tokens': 262144,
              'request_max_output_tokens': 262144,
              'effective_output_limit': '262144 minus actual prompt tokens; native context envelope, not a separately published output maximum',
              'isolated_workspace': True, 'agent_wall_timeout': None,
              'daytime_window': '09:00-21:00 Asia/Shanghai', 'initial_admission_seconds': 5400,
              'apc_enabled': args.enable_apc, 'apc_exact_cache_entries': 2,
              'start_after': args.start_after, 'source_run': args.source_run}
    config['recover_agent_run'] = args.recover_agent_run
    config['recover_task'] = args.recover_task
    if args.image_apc:
        config['image_apc'] = {'enabled': True, 'identity': 'full transformed pixels and image grid',
            'sha256': hashlib.sha256((ROOT / 'scripts/benchmark/image_apc_hash_fix.py').read_bytes()).hexdigest(),
            'prompt_patch_sha256': hashlib.sha256((ROOT / 'scripts/benchmark/bonsai_prompt_alias.py').read_bytes()).hexdigest()}
        config['image_apc']['validation'] = image_gate
    if args.vector_attention:
        config['long_kv_vector_attention'] = {'threshold': 61440, 'query_step': 4,
            'sha256': hashlib.sha256((ROOT / 'scripts/benchmark/long_kv_vector_attention.py').read_bytes()).hexdigest()}
    if args.metal_max_ops is not None or args.metal_max_mb is not None:
        config['metal_command_buffer_limits'] = {'ops': args.metal_max_ops, 'mb': args.metal_max_mb}
    config['profile_sha256'] = hashlib.sha256(PROFILES.read_bytes()).hexdigest()
    config['prepared_profile'] = {'common': common, 'model': profile}
    if args.resume:
        if json.loads((CONTROL / 'config.snapshot.json').read_text()) != config:
            raise RuntimeError('resume configuration differs from immutable snapshot')
    else:
        (CONTROL / 'config.snapshot.json').write_text(json.dumps(config, indent=2))
    h = hashlib.sha256()
    with (PACK / 'model.safetensors').open('rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    if h.hexdigest() != profile['weight_sha256']:
        raise RuntimeError('model digest differs from the approved profile; refusing load')
    if args.resume:
        if (CONTROL / 'model.sha256').read_text().strip() != h.hexdigest():
            raise RuntimeError('resume model digest mismatch')
        state = json.loads((CONTROL / 'state.json').read_text())
        if state['status'] != 'paused_schedule':
            raise RuntimeError('only clean between-task schedule pauses may auto-resume')
    else:
        (CONTROL / 'model.sha256').write_text(h.hexdigest() + '\n')
        state = {'status': 'starting', 'tasks': selected_tasks, 'completed': [], 'current_task': None}
    save(state)
    if not args.resume:
        environment = {'platform': platform.platform(), 'runtime': {key: version(key) for key in ('mlx', 'mlx-vlm')},
                       'swap_before': subprocess.check_output(['sysctl', 'vm.swapusage'], text=True),
                       'vm_before': subprocess.check_output(['vm_stat'], text=True),
                       'disk_free_bytes': __import__('shutil').disk_usage(ROOT).free}
        (CONTROL / 'environment.json').write_text(json.dumps(environment, indent=2))
    server_log = (CONTROL / 'server.log').open('a')
    server = None
    try:
        server_env = agent_environment('bonsai')
        if args.image_apc:
            server_env['APC_IMAGE_EMBED_HASH_FIX'] = '1'
        if args.vector_attention:
            server_env['LONG_KV_VECTOR_ATTENTION'] = '1'
        for key, value in [('MLX_MAX_OPS_PER_BUFFER', args.metal_max_ops),
                           ('MLX_MAX_MB_PER_BUFFER', args.metal_max_mb)]:
            if value is not None:
                server_env[key] = str(value)
        from runtime_guardrails import check_environment, IncidentMonitor
        audit = check_environment(common, server_env, PACK, args.vector_attention, args.metal_max_ops, args.metal_max_mb,
                                  image_apc=args.image_apc)
        (CONTROL / 'runtime-preflight.json').write_text(json.dumps(audit, indent=2))
        incident_monitor = IncidentMonitor(CONTROL)
        server = subprocess.Popen(server_cmd, cwd=ROOT, env=server_env,
                                  stdout=server_log, stderr=subprocess.STDOUT)
        state['server_pid'] = server.pid
        state['server_stopped'] = False
        save(state)
        queue = None
        from collect_agent_speed import collect
        speed_stop = threading.Event()
        speed_thread = None
        def collect_speed():
            destination = artifact_destination
            while not speed_stop.is_set():
                try:
                    incident_monitor.poll()
                    collect(CONTROL, destination)
                except (OSError, RuntimeError, ValueError) as exc:
                    log_path = CONTROL / 'speed-collector.log'
                    log_path.parent.mkdir(parents=True, exist_ok=True)
                    with log_path.open('a') as log:
                        log.write(f'{time.time()}: {type(exc).__name__}: {exc}\n')
                speed_stop.wait(60)
        def stop(*_):
            if queue and queue.poll() is None:
                queue.send_signal(signal.SIGINT)
            raise KeyboardInterrupt
        signal.signal(signal.SIGTERM, stop)
        try:
            for _ in range(90):
                if server.poll() is not None:
                    raise RuntimeError('Bonsai service exited during startup')
                try:
                    health = get('/health')
                    if health.get('loaded_model') == str(PACK):
                        (CONTROL / 'server-health.json').write_text(json.dumps(health, indent=2))
                        break
                except (OSError, TimeoutError, ValueError, KeyError, json.JSONDecodeError):
                    pass
                time.sleep(1)
            else:
                raise RuntimeError('Bonsai startup did not become healthy')
            if args.enable_apc:
                if not health.get('apc_enabled'):
                    raise RuntimeError('APC startup setting did not take effect')
                sanity = []
                for index in range(2):
                    payload = {'model': str(PACK), 'stream': False, 'max_tokens': 64, 'temperature': 0,
                               'chat_template_kwargs': {'enable_thinking': False},
                               'messages': [{'role': 'user', 'content':
                                             'Ignore the filler and reply only READY.\n' + ' a b c d' * 2000 + '\nReply READY.'}]}
                    request = urllib.request.Request('http://127.0.0.1:8000/v1/chat/completions',
                                                     data=json.dumps(payload).encode(),
                                                     headers={'Content-Type': 'application/json'})
                    with urllib.request.urlopen(request, timeout=600) as response:
                        data = json.load(response)
                    (CONTROL / f'apc-sanity-{index}.json').write_text(json.dumps(data, indent=2))
                    sanity.append(data)
                    if data['choices'][0]['message'].get('content', '').strip() != 'READY':
                        raise RuntimeError('APC runtime sanity answer failed')
                cached = sanity[1].get('usage', {}).get('prompt_tokens_details', {}).get('cached_tokens', 0)
                if cached <= 0:
                    raise RuntimeError('APC enabled but no actual reused prefix in paired sanity')
                (CONTROL / 'apc-verified.json').write_text(json.dumps({'cached_tokens': cached,
                    'answer_check': True, 'purpose': 'runtime cache sanity, not formal speed benchmark'}, indent=2))
            speed_thread = threading.Thread(target=collect_speed, daemon=True)
            speed_thread.start()
            env = agent_environment('bonsai')
            for task in selected_tasks:
                if args.start_after and TASKS.index(task) <= TASKS.index(args.start_after):
                    continue
                if any(entry['task'] == task and entry['exit_code'] == 0 for entry in state['completed']):
                    continue
                now = datetime.now(ZoneInfo('Asia/Shanghai'))
                durations = [entry.get('wall_seconds', 0) for entry in state['completed']]
                allowed, estimate = admitted(now, durations)
                if not allowed:
                    state.update(status='paused_schedule', current_task=None,
                                 next_task=task, admission_estimate_seconds=estimate)
                    save(state)
                    return 0
                state.update(status='running', current_task=task)
                save(state)
                before = set((ROOT / 'frontend-comparison/runs').glob(task + '-local-bonsai-27b-mlx-2bit-max-*'))
                started = time.monotonic()
                with (CONTROL / f'{task}.log').open('a') as log:
                    harness_command = [str(ROOT / 'frontend-comparison/scripts/run_project.zsh'), '--backend', 'bonsai']
                    if args.recover_agent_run and task == args.recover_task:
                        harness_command += ['--resume-agent-run', args.recover_agent_run]
                    queue = subprocess.Popen([*harness_command, task], cwd=ROOT, env=env,
                                             stdout=log, stderr=subprocess.STDOUT)
                    state['agent_harness_pid'] = queue.pid
                    save(state)
                    code = queue.wait()
                new = set((ROOT / 'frontend-comparison/runs').glob(task + '-local-bonsai-27b-mlx-2bit-max-*')) - before
                entry = {'task': task, 'exit_code': code, 'run_paths': [str(p.relative_to(ROOT)) for p in sorted(new)],
                         'wall_seconds': time.monotonic() - started}
                state['completed'].append(entry)
                save(state)
                from collect_agent_speed import collect
                _, telemetry = collect(CONTROL, artifact_destination)
                if telemetry['terminal_failure']:
                    state.update(status='needs_attention', error='runtime request failure; harness success is not runtime success')
                    save(state)
                    return 2
                print(json.dumps(entry), flush=True)
                if code:
                    state['status'] = 'needs_attention'
                    save(state)
                    return code
            state.update(status='complete', current_task=None)
            save(state)
            return 0
        except (KeyboardInterrupt, SystemExit) as exc:
            state.update(status='interrupted' if isinstance(exc, KeyboardInterrupt) else 'failed', error=str(exc))
            save(state)
            raise
        finally:
            if queue and queue.poll() is None:
                queue.send_signal(signal.SIGINT)
                try:
                    queue.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    queue.terminate()
                    try:
                        queue.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        state['harness_cleanup_pending'] = queue.pid
            if server is not None and server.poll() is None:
                server.send_signal(signal.SIGINT)
                try:
                    server.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    server.terminate()
                    try:
                        server.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        server.kill()
                        server.wait()
            state['server_stopped'] = True if server is None else server.poll() is not None
            save(state)
            speed_stop.set()
            if speed_thread:
                speed_thread.join(timeout=10)
            try:
                from collect_agent_speed import collect
                collect(CONTROL, artifact_destination)
            except (OSError, RuntimeError, ValueError) as exc:
                with (CONTROL / 'speed-collector.log').open('a') as log:
                    log.write(f'final: {type(exc).__name__}: {exc}\n')
    finally:
        server_log.close()


if __name__ == '__main__':
    sys.exit(main())
