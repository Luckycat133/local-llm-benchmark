#!/usr/bin/env python3
"""Small real HTTP integration gates; never launches the formal benchmark queue."""
import argparse
import base64
import hashlib
import io
import json
import os
import signal
import socket
import subprocess
import time
import urllib.request

from PIL import Image
from agent_profile_check import ROOT, server_plan, agent_environment

DEFAULT_STREAM_TIMEOUT = 600.0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--allow-darkbloom', action='store_true')
    parser.add_argument('--mtp-only', action='store_true', help='New repair run, do not rerun passed OFF gates')
    parser.add_argument('--off-only', action='store_true')
    args = parser.parse_args()
    if args.mtp_only and args.off_only:
        parser.error('choose only one phase')
    if not args.allow_darkbloom:
        raise RuntimeError('This diagnostic requires the explicit accepted background-serving condition')
    if not 9 <= time.localtime().tm_hour < 21:
        raise RuntimeError('Outside authorized daytime window')
    with socket.socket() as sock:
        if sock.connect_ex(('127.0.0.1', 8000)) == 0:
            raise RuntimeError('Port 8000 already occupied')
    run = ROOT / 'runs' / args.run_id
    run.mkdir(exist_ok=False)
    state = {'status': 'started', 'pid': os.getpid(), 'completed': [],
             'formal_tests': 'paused', 'accepted_background': 'Darkbloom', 'runtime_ready': False}
    def save(name, data):
        with (run / name).open('x') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    def update(**values):
        state.update(values)
        temporary = run / 'state.tmp'
        temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2))
        temporary.replace(run / 'state.json')
    def event(**data):
        data['time'] = time.strftime('%Y-%m-%dT%H:%M:%S%z')
        with (run / 'results.jsonl').open('a') as f:
            f.write(json.dumps(data, ensure_ascii=False) + '\n')
        print(json.dumps(data, ensure_ascii=False), flush=True)
    env = agent_environment('q4')
    env.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', PYTHONUNBUFFERED='1')
    plans = {label: server_plan('q4', mtp=enabled) for label, enabled in [('off', False), ('on', True)]}
    save('config.snapshot.json', {'purpose': 'integration sanity, not speed/quality matrix',
         'plans': plans, 'thinking_budget': None, 'seed': 380027,
         'wrapper_sha256': hashlib.sha256((ROOT / 'scripts/benchmark/q4_optiq_server.py').read_bytes()).hexdigest(),
         'background_serving_accepted': True, 'mtp_only': args.mtp_only, 'off_only': args.off_only,
         'image_cache': 'unsupported', 'video': 'NOT_RUN'})
    save('environment.json', {'swap': subprocess.check_output(['sysctl', 'vm.swapusage'], text=True),
         'pressure': subprocess.check_output(['sysctl', 'kern.memorystatus_vm_pressure_level'], text=True)})
    update()
    def request(case, messages, tools=None, expected='READY'):
        body = {'model': 'q4', 'messages': messages, **plans['off']['request_settings'],
                'stream': True, 'stream_options': {'include_usage': True}, 'seed': 380027}
        if tools:
            body['tools'] = tools
        save(case + '.request.json', body)
        update(status='prompt_started', active_case=case)
        event(event='prompt_started', case=case)
        req = urllib.request.Request('http://127.0.0.1:8000/v1/chat/completions',
              data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
        chunks, first, text, reasoning, usage, finish, tool_calls = [], None, '', '', {}, None, {}
        started = time.monotonic()
        response = None
        raw = None
        try:
            response = urllib.request.urlopen(req, timeout=DEFAULT_STREAM_TIMEOUT)
            raw = (run / (case + '.sse.jsonl')).open('x')
            for line in response:
                line = line.decode().strip()
                if not line.startswith('data: '):
                    continue
                content = line[6:]
                if content == '[DONE]':
                    break
                chunk = json.loads(content)
                raw.write(json.dumps(chunk) + '\n')
                raw.flush()
                chunks.append(chunk)
                if chunk.get('usage'):
                    usage = chunk['usage']
                for choice in chunk.get('choices', []):
                    delta = choice.get('delta', {})
                    if first is None and any(delta.get(k) for k in ('content', 'reasoning_content', 'tool_calls')):
                        first = time.monotonic() - started
                        event(event='first_token', case=case, ttft_s=first)
                    text += delta.get('content') or ''
                    reasoning += delta.get('reasoning_content') or ''
                    for call in delta.get('tool_calls', []):
                        dest = tool_calls.setdefault(call.get('index', 0), {'name': '', 'arguments': ''})
                        fn = call.get('function', {})
                        dest['name'] += fn.get('name') or ''
                        dest['arguments'] += fn.get('arguments') or ''
                    if choice.get('finish_reason'):
                        finish = choice['finish_reason']
        finally:
            if raw is not None:
                raw.close()
            if response is not None:
                response.close()
        record = {'case': case, 'finish_reason': finish, 'usage': usage, 'ttft_s': first,
                  'wall_s': time.monotonic() - started, 'content': text, 'reasoning': reasoning,
                  'tool_calls': list(tool_calls.values())}
        final = text.split('</think>')[-1].strip().upper()
        if case.endswith('tool'):
            passed = finish == 'tool_calls' and any(c['name'] == 'report_status' and
                json.loads(c['arguments']).get('status') == 'READY' for c in tool_calls.values())
        else:
            passed = finish == 'stop' and final == expected
        record['independent_answer_pass'] = passed
        save(case + '.response.json', record)
        event(event='terminal', **record)
        if not passed or not usage.get('prompt_tokens') or not usage.get('completion_tokens'):
            raise RuntimeError(f'{case}: terminal/usage/answer gate failed')
        if case.endswith('warm') and usage.get('prompt_tokens_details', {}).get('cached_tokens', 0) <= 0:
            raise RuntimeError(f'{case}: no actual cached token evidence')
        state['completed'].append(case)
        update(status='case_complete')
    prefix = [{'role': 'system', 'content': 'Reference padding, ignore: ' + 'alpha ' * 512},
              {'role': 'user', 'content': 'Return exactly READY, with no other final answer text.'}]
    tool = [{'type': 'function', 'function': {'name': 'report_status', 'description': 'Report readiness',
             'parameters': {'type': 'object', 'properties': {'status': {'type': 'string'}}, 'required': ['status']}}}]
    buf = io.BytesIO()
    Image.new('RGB', (448, 448), 'red').save(buf, format='PNG')
    image = 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()
    save('fixture.json', {'image': 'synthetic solid red 448x448',
                        'sha256': hashlib.sha256(buf.getvalue()).hexdigest(), 'expected': 'RED'})
    process = None
    try:
        for label in (('on',) if args.mtp_only else (('off',) if args.off_only else ('off', 'on'))):
            command = plans[label]['command']
            log = (run / f'server-{label}.log').open('x')
            process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                       start_new_session=True)
            update(status='model_starting', server_pid=process.pid, mtp=label)
            event(event='server_started', mtp=label, pid=process.pid, command=command)
            deadline = time.monotonic() + 300
            while True:
                if process.poll() is not None:
                    raise RuntimeError(f'server {label} exited {process.returncode} before ready')
                try:
                    with urllib.request.urlopen('http://127.0.0.1:8000/v1/models', timeout=2) as response:
                        metadata = json.load(response)
                    save(f'models-{label}.json', metadata)
                    break
                except (OSError, ValueError):
                    if time.monotonic() > deadline:
                        raise RuntimeError('server readiness deadline exceeded, not a model generation timeout') from None
                    time.sleep(1)
            request(label + '-text', prefix)
            request(label + '-warm', prefix)
            if label == 'off':
                request(label + '-tool', [{'role': 'user', 'content': 'Call report_status with status READY.'}], tool)
                request(label + '-image-red', [{'role': 'user', 'content': [
                    {'type': 'text', 'text': 'What single color fills the image? Return exactly RED, BLUE, or GREEN.'},
                    {'type': 'image_url', 'image_url': {'url': image}}]}], expected='RED')
                blue = io.BytesIO()
                Image.new('RGB', (448, 448), 'blue').save(blue, format='PNG')
                blue_url = 'data:image/png;base64,' + base64.b64encode(blue.getvalue()).decode()
                request(label + '-image-blue', [{'role': 'user', 'content': [
                    {'type': 'text', 'text': 'What single color fills the image? Return exactly RED, BLUE, or GREEN.'},
                    {'type': 'image_url', 'image_url': {'url': blue_url}}]}], expected='BLUE')
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=20)
            event(event='server_stopped', mtp=label, exit_code=process.returncode)
            process = None
            log.close()
            if label == 'on':
                evidence = (run / 'server-on.log').read_text()
                telemetry = [json.loads(line.split('mtp_actual=', 1)[1])
                    for line in evidence.splitlines() if '[benchmark] mtp_actual=' in line]
                save('mtp.scorecard.json', {'head_loaded': 'MTP engine ready' in evidence,
                                           'requests': telemetry})
                if 'MTP engine ready' not in evidence or not any(
                        row['drafts_attempted'] > 0 and row['accepted_emitted'] > 0 for row in telemetry):
                    raise RuntimeError('missing actual MTP load/draft telemetry')
        update(status='complete', active_case=None, server_pid=None,
               image_cache='unsupported', video='NOT_RUN', runtime_ready=False)
        event(event='integration_complete', formal_tests='paused', remaining=['image cache', 'native video'])
    except BaseException as error:
        update(status='needs_diagnosis', error=f'{type(error).__name__}: {error}')
        event(event='failure', error=state['error'])
        raise
    finally:
        if process is not None and process.poll() is None:
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=20)
            event(event='server_stopped_after_failure', exit_code=process.returncode)
        update(server_pid=None, worker_finished=True)


if __name__ == '__main__':
    main()
