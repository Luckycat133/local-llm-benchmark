#!/usr/bin/env python3
"""Verify small Prefill chunks at the Agent's failing input depth, not score quality."""
import json
import hashlib
import argparse
import os
import signal
import subprocess
import time
import urllib.request
from pathlib import Path
from agent_profile_check import agent_environment, load_profile

ROOT = Path(__file__).resolve().parents[2]
PACK = Path('/Users/jack/.cache/huggingface/hub/models--ternary-bonsai-2-27b/snapshots/local')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--prefill-step-size', type=int, default=256)
    parser.add_argument('--deep-repeats', type=int, default=12500)
    parser.add_argument('--verify-apc', action='store_true')
    parser.add_argument('--metal-max-ops', type=int)
    parser.add_argument('--metal-max-mb', type=int)
    parser.add_argument('--vector-attention', action='store_true')
    parser.add_argument('--verify-image', action='store_true')
    parser.add_argument('--verify-image-cache', action='store_true')
    parser.add_argument('--skip-deep', action='store_true')
    parser.add_argument('--deep-image', action='store_true')
    parser.add_argument('--verify-cold-image-append', action='store_true')
    args = parser.parse_args()
    if args.verify_image_cache and not args.verify_apc:
        parser.error('--verify-image-cache requires --verify-apc')
    if args.verify_cold_image_append and not args.verify_image_cache:
        parser.error('--verify-cold-image-append requires --verify-image-cache')
    import socket
    with socket.socket() as probe:
        if probe.connect_ex(('127.0.0.1', 8000)) == 0:
            raise RuntimeError('model endpoint occupied; refusing concurrent sanity')
    with urllib.request.urlopen('http://127.0.0.1:11434/api/ps', timeout=3) as response:
        if json.load(response).get('models'):
            raise RuntimeError('Ollama has loaded models; refusing concurrent sanity')
    run = ROOT / 'runs' / ('bonsai-runtime-sanity-' + time.strftime('%Y%m%d-%H%M%S'))
    run.mkdir()
    def save(state):
        (run / 'state.json').write_text(json.dumps(state, ensure_ascii=False, indent=2))
    command = [str(ROOT / '.venv/bin/python'), str(ROOT / 'scripts/benchmark/bonsai_agent_server.py'),
               '--model', str(PACK), '--host', '127.0.0.1', '--port', '8000',
               '--prefill-step-size', str(args.prefill_step_size), '--max-tokens', '262144', '--enable-thinking']
    (run / 'config.snapshot.json').write_text(json.dumps({'command': command,
        'purpose': 'runtime sanity only; no context quality scoring', 'prefill_step_size': args.prefill_step_size,
        'deep_repeats': args.deep_repeats, 'verify_apc': args.verify_apc,
        'apc_text_embed_hash_fix': args.verify_apc,
        'metal_command_buffer_limits': {'ops': args.metal_max_ops, 'mb': args.metal_max_mb},
        'long_kv_vector_attention': args.vector_attention,
        'token_queue_timeout': 0,
        'verify_image': args.verify_image,
        'verify_image_cache': args.verify_image_cache,
        'skip_deep': args.skip_deep,
        'deep_image': args.deep_image,
        'verify_cold_image_append': args.verify_cold_image_append,
        'image_patch_sha256': hashlib.sha256((ROOT / 'scripts/benchmark/image_apc_hash_fix.py').read_bytes()).hexdigest()
            if args.verify_image_cache else None,
        'prompt_patch_sha256': hashlib.sha256((ROOT / 'scripts/benchmark/bonsai_prompt_alias.py').read_bytes()).hexdigest(),
        'attention_patch_sha256': hashlib.sha256((ROOT / 'scripts/benchmark/long_kv_vector_attention.py').read_bytes()).hexdigest()
            if args.vector_attention else None}, indent=2))
    env = agent_environment('bonsai')
    # Opt-in only: do not accidentally inherit an unverified image workaround.
    env.pop('APC_IMAGE_EMBED_HASH_FIX', None)
    if args.verify_image_cache:
        env['APC_IMAGE_EMBED_HASH_FIX'] = '1'
    if args.vector_attention:
        env['LONG_KV_VECTOR_ATTENTION'] = '1'
    for key, value in [('MLX_MAX_OPS_PER_BUFFER', args.metal_max_ops),
                       ('MLX_MAX_MB_PER_BUFFER', args.metal_max_mb)]:
        if value is not None:
            if value < 1:
                raise ValueError('Metal command buffer limits must be positive')
            env[key] = str(value)
    if not args.verify_apc:
        env['APC_ENABLED'] = '0'
        env.pop('APC_TEXT_EMBED_HASH_FIX', None)
    if args.verify_apc:
        from runtime_guardrails import check_environment
        audit = check_environment(load_profile('bonsai')[0], env, PACK, args.vector_attention,
                                  args.metal_max_ops, args.metal_max_mb, image_apc=args.verify_image_cache)
        (run / 'runtime-preflight.json').write_text(json.dumps(audit, indent=2))
    results = []
    with (run / 'server.log').open('a') as log:
        server = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        save({'status': 'starting', 'server_pid': server.pid})
        try:
            for _ in range(90):
                if server.poll() is not None:
                    raise RuntimeError('server exited during startup')
                try:
                    with urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3) as response:
                        if json.load(response).get('loaded_model') == str(PACK):
                            break
                except OSError:
                    pass
                time.sleep(1)
            else:
                raise RuntimeError('server not ready')
            cases = [('short', 2000)]
            if args.verify_apc:
                cases.append(('short-conversation-cache', 2000))
            if not args.skip_deep:
                cases.append(('agent-failure-depth', args.deep_repeats))
            if args.verify_image_cache:
                cases += [('image-cache-cold', 2000), ('image-cache-append', 2000),
                          ('image-cache-changed', 2000), ('image-cache-changed-append', 2000)]
            if args.verify_cold_image_append:
                cases.append(('image-cache-append-cold', 2000))
            if args.verify_image:
                cases.insert(0, ('image-input', 0))
            for case, repeats in cases:
                save({'status': 'running', 'case': case, 'server_pid': server.pid})
                prompt = 'Ignore the filler. Reply with only READY.\n' + ' a b c d' * repeats + '\nReply READY.'
                payload = {'model': str(PACK), 'messages': [{'role': 'user', 'content': prompt}],
                           'stream': False, 'max_tokens': 64, 'temperature': 1.0, 'top_p': .95,
                           'top_k': 20, 'min_p': 0.0, 'repetition_penalty': 1.0,
                           'chat_template_kwargs': {'enable_thinking': False}}
                if case == 'short-conversation-cache':
                    payload['messages'] += [{'role': 'assistant', 'content': 'READY'},
                                            {'role': 'user', 'content': 'Repeat only READY.'}]
                image_case = case == 'image-input' or case.startswith('image-cache-') or (case == 'agent-failure-depth' and args.deep_image)
                if image_case:
                    import base64
                    from io import BytesIO
                    from PIL import Image
                    buffer = BytesIO()
                    expected = 'blue' if 'changed' in case else 'red'
                    Image.new('RGB', (224, 224), (0, 0, 255) if expected == 'blue' else (255, 0, 0)).save(buffer, format='PNG')
                    payload['messages'] = [{'role': 'user', 'content': [
                        {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode()}},
                        {'type': 'text', 'text': 'Ignore filler: ' + ' a b c d' * repeats + '\nWhat color fills this image? Reply with only the English color name.'}]}]
                    if 'append' in case:
                        payload['messages'] += [{'role': 'assistant', 'content': expected.capitalize()},
                                                {'role': 'user', 'content': 'Look at the same image again. Reply only with its English color name.'}]
                    payload['max_tokens'] = 2048
                if case == 'image-cache-append-cold':
                    # Only our isolated idle diagnostic runtime. Do not reset
                    # a formal Agent cache or inject benchmark requests.
                    reset = urllib.request.Request('http://127.0.0.1:8000/v1/cache/reset', data=b'', method='POST')
                    with urllib.request.urlopen(reset, timeout=10) as response:
                        reset_data = json.load(response)
                    (run / (case + '.cache-reset.json')).write_text(json.dumps(reset_data))
                (run / (case + '.request.json')).write_text(json.dumps(payload))
                request = urllib.request.Request('http://127.0.0.1:8000/v1/chat/completions',
                                                 data=json.dumps(payload).encode(),
                                                 headers={'Content-Type': 'application/json'})
                started = time.monotonic()
                with urllib.request.urlopen(request, timeout=1800) as response:
                    data = json.load(response)
                (run / (case + '.response.json')).write_text(json.dumps(data, ensure_ascii=False, indent=2))
                content = data.get('choices', [{}])[0].get('message', {}).get('content', '')
                usage = data.get('usage', {})
                passed = content.strip() == 'READY' and usage.get('completion_tokens', 0) > 0
                if image_case:
                    import re
                    passed = (bool(re.search(r'(?:^|\n)\s*\**' + expected + r'\**[.!]?\s*$', content, re.I))
                              and data['choices'][0].get('finish_reason') == 'stop'
                              and usage.get('completion_tokens', 0) > 0)
                    if case.startswith('image-cache-'):
                        cached = usage.get('prompt_tokens_details', {}).get('cached_tokens', 0)
                        passed = passed and (cached > 7000 if case.endswith('append') else cached == 0)
                        if case == 'image-cache-append-cold':
                            warm = next(row for row in results if row['case'] == 'image-cache-append')
                            passed = passed and content.strip() == warm['answer'].strip()
                if case == 'agent-failure-depth':
                    passed = passed and usage.get('prompt_tokens', 0) >= args.deep_repeats * 4
                if case == 'short-conversation-cache':
                    passed = passed and usage.get('prompt_tokens_details', {}).get('cached_tokens', 0) > 0
                row = {'case': case, 'wall_seconds': time.monotonic() - started, 'usage': usage,
                       'answer': content, 'passed': passed}
                results.append(row)
                with (run / 'results.jsonl').open('a') as handle:
                    handle.write(json.dumps(row, ensure_ascii=False) + '\n')
                print(json.dumps(row, ensure_ascii=False), flush=True)
                if not passed:
                    raise RuntimeError('runtime sanity failed')
            save({'status': 'complete', 'cases': results, 'server_pid': server.pid})
        except BaseException as exc:
            save({'status': 'failed', 'error': str(exc), 'cases': results, 'server_pid': server.pid})
            raise
        finally:
            if server.poll() is None:
                server.send_signal(signal.SIGINT)
                try:
                    server.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    server.terminate()
                    server.wait(timeout=10)
            with (run / 'server-stopped.json').open('w') as handle:
                json.dump({'server_pid': server.pid, 'stopped': server.poll() is not None}, handle)
    print(str(run), flush=True)


if __name__ == '__main__':
    main()
