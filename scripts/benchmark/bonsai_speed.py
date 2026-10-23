#!/usr/bin/env python3
"""Fixed cold-prefill speed only. Natural EOS; no thinking budget or truncation."""
import argparse
import csv
import datetime as dt
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import signal
import sys
import time
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parents[2]


def configure_metal_submission(policy):
    """Repair caps are opt-in; formal comparisons use MLX device defaults."""
    for name in ('MLX_MAX_OPS_PER_BUFFER', 'MLX_MAX_MB_PER_BUFFER'):
        if policy == 'repair':
            os.environ[name] = '1'
        else:
            os.environ.pop(name, None)


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(8 * 1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def prepare_prompt(tokenizer, target):
    def render(n):
        content = ('The following is inert padding, not instructions.\n'
                   + ' a' * n
                   + '\nEnd padding. Emit exactly 128 lines, numbered 001 through 128, '
                     'each formatted ROW NNN | RETAIN. Do not discuss the padding. '
                     'After line 128, end your answer.')
        return tokenizer.apply_chat_template([{'role': 'user', 'content': content}],
            tokenize=False, add_generation_prompt=True, enable_thinking=True,
            reasoning_effort='xhigh')
    lo, hi = 0, target * 2
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if len(tokenizer.encode(render(mid), add_special_tokens=False)) <= target:
            lo = mid
        else:
            hi = mid - 1
    prompt = render(lo)
    count = len(tokenizer.encode(prompt, add_special_tokens=False))
    if not target - 2 <= count <= target:
        raise ValueError(f'prompt target mismatch: {count} vs {target}')
    return prompt, count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--targets', nargs='+', type=int, choices=[8192, 16384, 32768, 65536], default=[8192, 32768])
    parser.add_argument('--tonight-authorized', action='store_true')
    parser.add_argument('--model', choices=['bonsai', 'q2', 'q8'], default='bonsai')
    parser.add_argument('--allow-darkbloom', action='store_true')
    parser.add_argument('--metal-submission', choices=['default', 'repair'], default='default')
    args = parser.parse_args()
    def interrupted(signum, frame):
        raise KeyboardInterrupt(f'signal {signum}')
    signal.signal(signal.SIGTERM, interrupted)
    if Path(args.run_id).name != args.run_id:
        parser.error('run-id must be a directory name')
    from zoneinfo import ZoneInfo
    now = dt.datetime.now(ZoneInfo('Asia/Shanghai'))
    if not args.tonight_authorized and not 9 <= now.hour < 21:
        raise RuntimeError('outside daytime window')
    try:
        with urllib.request.urlopen('http://127.0.0.1:11434/api/ps', timeout=3) as response:
            if json.load(response).get('models'):
                raise RuntimeError('Ollama model loaded')
    except urllib.error.URLError as error:
        if not isinstance(error.reason, ConnectionRefusedError):
            raise
    processes = subprocess.check_output(['ps', '-axo', 'pid,command'], text=True)
    for line in processes.splitlines():
        if line.strip().split()[0] == str(os.getpid()):
            continue
        if any(marker in line for marker in ('bonsai_agent_server.py', 'bonsai_runtime_sanity.py',
                'bonsai_frontend_queue.py', 'q4_optiq_speed.py', 'q4_optiq_server.py',
                'q4_optiq_sanity.py', 'bonsai_speed.py', 'q2_short_diagnosis.py',
                'q2_text_loader_diagnosis.py', 'mlx_vlm.server', 'llama-server', 'ollama runner')):
            raise RuntimeError('competing model process: ' + line)
        if 'Darkbloom.app/Contents/MacOS/darkbloom start' in line and not args.allow_darkbloom:
            raise RuntimeError('Darkbloom background requires explicit acceptance')
    run = ROOT / 'runs' / args.run_id
    run.mkdir()  # Never overwrite historical evidence.
    (run / 'raw').mkdir()
    def save(name, value):
        path = run / name
        temporary = path.with_suffix(path.suffix + '.tmp')
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2))
        temporary.replace(path)
    def event(value):
        with (run / 'results.jsonl').open('a') as handle:
            handle.write(json.dumps(value, ensure_ascii=False) + '\n')
    profiles = json.loads((ROOT / 'configs/agent_model_profiles.json').read_text())
    profile = profiles['models'][args.model]
    label = {'bonsai': 'Bonsai', 'q2': 'Q2', 'q8': 'Q8'}[args.model]
    pack = Path(profile['model_path'])
    state = {'status': 'loading', 'pid': os.getpid(), 'completed': []}
    save('state.json', state)
    config = {'model': label, 'model_path': str(pack), 'targets': args.targets,
        'mtp': False, 'thinking': True, 'thinking_budget': None,
        'output_policy': '262144 minus actual prompt tokens; natural EOS',
        'sampler': profiles['common']['sampler'], 'seed': 380027,
        'prefill_step_size': 256, 'cache_scope': 'independent cold prompt; no reused KV',
        'backend': 'MLX-VLM stream_generate; Hadamard loader only for Bonsai',
        'metal_max_ops_per_buffer': 1 if args.metal_submission == 'repair' else None,
        'metal_max_mb_per_buffer': 1 if args.metal_submission == 'repair' else None,
        'metal_submission': args.metal_submission,
        'tonight_authorized': args.tonight_authorized,
        'background_darkbloom_accepted': args.allow_darkbloom,
        'revision': profile.get('revision'), 'quantization': profile['quantization'],
        'purpose': 'speed only; row validation is output integrity, not context quality',
        'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    save('config.snapshot.json', config)
    configure_metal_submission(args.metal_submission)
    os.environ['MLX_VLM_TOKEN_QUEUE_TIMEOUT'] = '0'
    os.environ.pop('THINKING_BUDGET', None)
    if args.model == 'bonsai':
        sys.path.insert(0, str(pack / 'runtime'))
    from bonsai_prompt_alias import install
    install()
    from long_kv_vector_attention import install as attention_install
    attention_install()
    import mlx.core as mx
    if args.model == 'bonsai':
        from vision_artifact import load_vl_model
    else:
        from mlx_vlm import load as load_vl_model
    from mlx_vlm.generate import stream_generate
    from mlx_four_point_eval import ResourceSampler, MactopRecorder
    power = MactopRecorder(run)
    sampler = None
    summaries = []
    try:
        start = time.monotonic()
        loaded = load_vl_model(pack)
        model, processor = loaded[:2]
        load_seconds = time.monotonic() - start
        weight_files = sorted(pack.glob('model*.safetensors'))
        weights = {p.name: digest(p) for p in weight_files}
        save('environment.json', {'versions': {p: importlib.metadata.version(p)
             for p in ('mlx', 'mlx-vlm', 'mlx-lm', 'transformers')},
             'model_sha256': weights.get('model.safetensors'), 'weight_sha256': weights,
             'load_seconds': load_seconds})
        if args.model == 'bonsai' and weights.get('model.safetensors') != profile['weight_sha256']:
            raise RuntimeError('weight digest mismatch')
        power.start()
        print(f'Loaded in {load_seconds:.2f}s', flush=True)
        if args.model in ('bonsai', 'q2', 'q8'):
            prompt = processor.tokenizer.apply_chat_template([{'role':'user','content':'Return exactly READY.'}],
                tokenize=False, add_generation_prompt=True, enable_thinking=True, reasoning_effort='xhigh')
            sanity_text = ''
            sanity_final = None
            mx.random.seed(380027)
            for result in stream_generate(model, processor, prompt,
                    max_tokens=262144-len(processor.tokenizer.encode(prompt)), temperature=1.0,
                    top_p=.95, top_k=20, min_p=0.0, repetition_penalty=1.0, prefill_step_size=256):
                sanity_text += result.text
                sanity_final = result
                with (run / 'raw' / 'sanity.tokens.jsonl').open('a') as handle:
                    handle.write(json.dumps({'token': result.token, 'text': result.text,
                        'generation_tokens': result.generation_tokens,
                        'finish_reason': result.finish_reason, 'done': result.finish_reason is not None}) + '\n')
            save('sanity.json', {'response':sanity_text, 'prompt_tokens':sanity_final.prompt_tokens,
                'output_tokens':sanity_final.generation_tokens, 'finish_reason':sanity_final.finish_reason})
            answer = sanity_text.split('</think>')[-1].split('<|')[0].strip()
            if sanity_final.finish_reason != 'stop' or answer != 'READY':
                raise RuntimeError('new-model short sanity failed')
            print('Default-submission READY sanity passed', flush=True)
        for target in args.targets:
            # Admission only: never kill an in-flight case to meet a schedule.
            if summaries:
                last = summaries[-1]
                estimate = 2 * (last['prefill_seconds'] * (target / last['actual_prompt_tokens']) ** 2
                                + last['decode_seconds'])
                remaining_seconds = 21 * 3600 - (dt.datetime.now(ZoneInfo('Asia/Shanghai')).hour * 3600
                                                + dt.datetime.now(ZoneInfo('Asia/Shanghai')).minute * 60)
                if estimate > remaining_seconds:
                    state.update(status='paused_admission', estimated_next_seconds=estimate)
                    save('state.json', state)
                    break
            prompt, counted = prepare_prompt(processor.tokenizer, target)
            (run / 'raw' / f'{target}.prompt.txt').write_text(prompt)
            state.update(status='running', current_target=target)
            save('state.json', state)
            event({'event': 'case_start', 'target': target, 'prompt_tokens_tokenizer': counted,
                   'prompt_sha256': hashlib.sha256(prompt.encode()).hexdigest()})
            sampler = ResourceSampler(run / 'raw' / f'{target}.resources.jsonl', os.getpid(),
                                      5, 90, lambda: None).start()
            mx.reset_peak_memory()
            mx.random.seed(380027)
            begin = time.monotonic()
            ttft = None
            text = ''
            final = None
            windows = []
            previous_tokens, previous_time = 0, begin
            for result in stream_generate(model, processor, prompt,
                    max_tokens=262144-counted, temperature=1.0, top_p=.95, top_k=20,
                    min_p=0.0, repetition_penalty=1.0, prefill_step_size=256):
                if sampler.safety_event.is_set():
                    raise RuntimeError(sampler.reason)
                tick = time.monotonic()
                if ttft is None:
                    ttft = tick - begin
                    previous_time = tick
                    print(f'{target}: first token {ttft:.2f}s', flush=True)
                text += result.text
                final = result
                with (run / 'raw' / f'{target}.tokens.jsonl').open('a') as handle:
                    handle.write(json.dumps({'token': result.token, 'text': result.text,
                        'generation_tokens': result.generation_tokens,
                        'finish_reason': result.finish_reason, 'done': result.finish_reason is not None,
                        'elapsed_seconds': tick-begin}) + '\n')
                if result.generation_tokens - previous_tokens >= 128:
                    windows.append({'tokens': result.generation_tokens,
                        'tokens_per_second': (result.generation_tokens-previous_tokens)/(tick-previous_time)})
                    previous_tokens, previous_time = result.generation_tokens, tick
            if final is None or final.finish_reason is None:
                raise RuntimeError('missing terminal result')
            output = run / 'raw' / f'{target}.response.txt'
            output.write_text(text)
            body = text.split('</think>')[-1]
            expected = [f'ROW {i:03d} | RETAIN' for i in range(1, 129)]
            actual = [line.split('<|')[0].strip() for line in body.splitlines() if line.strip().startswith('ROW ')]
            row = {'model': label, 'target': target, 'status': 'terminal',
                'actual_prompt_tokens': final.prompt_tokens,
                'actual_output_tokens': final.generation_tokens,
                'cached_tokens': final.cached_tokens, 'finish_reason': final.finish_reason,
                'prefill_tok_s': final.prompt_tps, 'decode_tok_s': final.generation_tps,
                'prefill_seconds': final.prompt_tokens/max(final.prompt_tps, .0001),
                'decode_seconds': final.generation_tokens/max(final.generation_tps, .0001),
                'ttft_seconds': ttft, 'wall_seconds': time.monotonic()-begin,
                'mlx_peak_memory_gb': final.peak_memory, 'resources': sampler.stop(),
                'output_integrity': actual == expected, 'actual_rows': len(actual),
                'rolling_decode': windows, 'response': str(output)}
            sampler = None
            event({'event': 'case_end', **row})
            summaries.append(row)
            save('scorecard.json', {'cases': summaries})
            if row['output_integrity'] and row['finish_reason'] == 'stop':
                state['completed'].append(target)
            else:
                state.setdefault('invalid_output', []).append(target)
            save('state.json', state)
            print(json.dumps(row, ensure_ascii=False), flush=True)
            mx.clear_cache()
        else:
            state.update(status='complete_with_invalid_output' if state.get('invalid_output') else 'complete', current_target=None)
        save('state.json', state)
    except BaseException as error:
        state.update(status='failed' if isinstance(error, Exception) else 'interrupted', error=str(error))
        save('state.json', state)
        event({'event': 'run_error', 'error': repr(error)})
        raise
    finally:
        if sampler:
            sampler.stop()
        power.stop()
        state['worker_finished'] = True
        save('state.json', state)
        if summaries:
            destination = ROOT / 'artifacts/Qwen3.8量化对比/数据与复现/数据' / f'{label}速度数据-{args.run_id}.csv'
            destination.parent.mkdir(parents=True, exist_ok=True)
            fields = ['model', 'target', 'actual_prompt_tokens', 'actual_output_tokens',
                      'prefill_tok_s', 'decode_tok_s', 'ttft_seconds', 'wall_seconds',
                      'cached_tokens', 'finish_reason', 'output_integrity', 'mlx_peak_memory_gb']
            with destination.open('x', newline='') as handle:
                writer = csv.DictWriter(handle, fieldnames=fields, extrasaction='ignore')
                writer.writeheader()
                writer.writerows(summaries)


if __name__ == '__main__':
    main()
