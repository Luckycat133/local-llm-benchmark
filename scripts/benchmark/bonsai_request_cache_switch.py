#!/usr/bin/env python3
"""Enable APC between API turns, preserving the active Claude Agent session."""
import json
import argparse
import os
import signal
import subprocess
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / 'runs/bonsai-agent-web-prefill256-20261001'
CLIENT = 52224
OLD_SERVER = 52134
QUEUE = 52116
STATE_NAME = 'request-cache-switch.json'
HASH_FIX = False


def live(pid):
    result = subprocess.run(['ps', '-p', str(pid), '-o', 'stat='], capture_output=True, text=True)
    return bool(result.stdout.strip()) and not result.stdout.strip().startswith('Z')


def save(data):
    data['updated_at'] = datetime.now().astimezone().isoformat()
    temp = RUN / (STATE_NAME + '.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    temp.replace(RUN / STATE_NAME)


def get(path):
    with urllib.request.urlopen('http://127.0.0.1:8000' + path, timeout=3) as response:
        return json.load(response)


def main():
    global OLD_SERVER, STATE_NAME, HASH_FIX, RUN, CLIENT, QUEUE
    parser = argparse.ArgumentParser()
    parser.add_argument('--old-server', type=int, default=OLD_SERVER)
    parser.add_argument('--text-hash-fix', action='store_true')
    parser.add_argument('--run-id', default=RUN.name)
    parser.add_argument('--client', type=int, default=CLIENT)
    parser.add_argument('--queue', type=int, default=QUEUE)
    parser.add_argument('--prefill-step-size', type=int)
    parser.add_argument('--state-name')
    args = parser.parse_args()
    OLD_SERVER = args.old_server
    if Path(args.run_id).name != args.run_id:
        parser.error('run-id must be one directory name')
    RUN = ROOT / 'runs' / args.run_id
    CLIENT, QUEUE = args.client, args.queue
    HASH_FIX = args.text_hash_fix
    if HASH_FIX:
        STATE_NAME = 'request-cache-hash-fix.json'
    if args.state_name:
        if Path(args.state_name).name != args.state_name:
            parser.error('state-name must be one filename')
        STATE_NAME = args.state_name
    from collect_agent_speed import parse_log, collect
    command = subprocess.check_output(['ps', '-p', str(CLIENT), '-o', 'command='], text=True)
    if 'a168381a-dab4-4048-9bcc-6d9312536dc8' not in command:
        raise RuntimeError('Claude session identity differs; refuse to signal')
    client_held = False
    new_server = None
    data = {'status': 'waiting_for_current_request', 'client_pid': CLIENT,
            'old_server_pid': OLD_SERVER, 'queue_pid': QUEUE,
            'scope': 'same Agent session; request boundary; no task restart'}
    try:
        # Stop only the client from issuing its next request. Existing model
        # generation, proxy stream buffering, and resource samplers continue.
        os.kill(CLIENT, signal.SIGSTOP)
        client_held = True
        save(data)
        while True:
            with (RUN / 'server.log').open() as handle:
                log_lines = handle.readlines()
            rows, _ = parse_log(log_lines)
            # The pre-change 128 process logged without timestamps; preserve
            # its raw evidence and use explicit serial endpoint terminals for
            # boundary control only, never fabricate speed timestamps.
            endpoints = [line for line in log_lines if any(mark in line for mark in
                         ('Request started:', 'Request completed:', 'Request failed:'))]
            if endpoints and 'Request started:' not in endpoints[-1]:
                terminal = 'terminal_failure' if 'Request failed:' in endpoints[-1] else 'terminal_success'
                data['last_uncached_request'] = rows[-1]['request_sequence'] if rows else None
                break
            if rows and rows[-1]['status'] in {'terminal_success', 'terminal_failure'}:
                data['last_uncached_request'] = rows[-1]['request_sequence']
                terminal = rows[-1]['status']
                break
            if not live(OLD_SERVER):
                raise RuntimeError('old server disappeared before request terminal')
            time.sleep(2)
        data['boundary_request_terminal'] = terminal
        if terminal != 'terminal_success' and args.prefill_step_size is None:
            raise RuntimeError('current request failed; do not relabel it as cache transition')
        # Allow terminal SSE to reach the still-running proxy before server shutdown.
        time.sleep(1)
        os.kill(OLD_SERVER, signal.SIGINT)
        for _ in range(45):
            if not live(OLD_SERVER):
                break
            time.sleep(1)
        else:
            raise RuntimeError('old service not stopped; cannot start a second model')
        config = json.loads((RUN / 'config.snapshot.json').read_text())
        command = list(config['server_command'])
        if args.prefill_step_size:
            command[command.index('--prefill-step-size') + 1] = str(args.prefill_step_size)
            data['effective_prefill_step_size'] = args.prefill_step_size
            data['reason'] = 'user requested reverting 128 to previous 256; retry errors without declaring model inability'
        env = os.environ.copy()
        env.pop('MLX_VLM_THINKING_BUDGET', None)
        env.update(APC_ENABLED='1', APC_EXACT_CACHE_ENTRIES='2', APC_TRACE='1')
        if HASH_FIX:
            env['APC_TEXT_EMBED_HASH_FIX'] = '1'
            data['text_embedding_hash_fix'] = True
        data.update(status='reloading_service_at_request_boundary', apc_enabled_from=datetime.now().astimezone().isoformat(),
                    server_command=command, apc_settings={'APC_ENABLED': '1',
                    'APC_EXACT_CACHE_ENTRIES': '2', 'APC_TRACE': '1'})
        save(data)
        with (RUN / 'server.log').open('a') as log:
            new_server = subprocess.Popen(command, cwd=ROOT, env=env,
                                          stdout=log, stderr=subprocess.STDOUT)
        data['new_server_pid'] = new_server.pid
        save(data)
        for _ in range(90):
            if new_server.poll() is not None:
                raise RuntimeError('APC service failed during startup')
            try:
                health = get('/health')
                if health.get('apc_enabled'):
                    data.update(status='enabled_for_next_agent_request', health=health)
                    save(data)
                    break
            except OSError:
                pass
            time.sleep(1)
        else:
            raise RuntimeError('APC startup health not verified')
        # No synthetic model request inserted: the next request is the same
        # Agent's next turn. Fresh process cannot recover previously computed KV.
        os.kill(CLIENT, signal.SIGCONT)
        client_held = False
        os.kill(QUEUE, signal.SIGCONT)
        data['agent_resumed_at'] = datetime.now().astimezone().isoformat()
        save(data)
        while live(QUEUE):
            try:
                data['cache_stats'] = get('/v1/cache/stats')
                save(data)
            except Exception as exc:
                data['last_observation_error'] = str(exc)
                save(data)
            if new_server.poll() is not None:
                raise RuntimeError('APC service exited while Agent queue still active')
            time.sleep(30)
        data['status'] = 'queue_ended'
        save(data)
        collect(RUN, ROOT / 'artifacts/Qwen3.8量化对比/数据与复现/数据')
    except BaseException as exc:
        data.update(status='needs_attention', error=str(exc))
        save(data)
        raise
    finally:
        if client_held and live(CLIENT):
            os.kill(CLIENT, signal.SIGCONT)
        if live(QUEUE):
            os.kill(QUEUE, signal.SIGCONT)
        if new_server and new_server.poll() is None and not live(QUEUE):
            new_server.send_signal(signal.SIGINT)
            new_server.wait(timeout=30)


if __name__ == '__main__':
    main()
