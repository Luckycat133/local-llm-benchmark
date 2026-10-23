#!/usr/bin/env python3
"""Short controlled diagnostics, never merged into fixed-speed scores."""
import argparse
import datetime as dt
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
CASES = [
    ('count', 'Output the integers from 1 through 10, separated by commas. Output only that list.', ','.join(map(str, range(1, 11)))),
    ('format', 'Output exactly these three lines, with no other text:\nROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN', 'ROW 001 | RETAIN\nROW 002 | RETAIN\nROW 003 | RETAIN'),
    ('arithmetic', 'What is 17 * 23 + 9? Output only the integer answer.', '400'),
]


def answer(text):
    body = text.split('</think>')[-1]
    return re.sub(r'<\|[^>]+\|>', '', body).strip()


def score(case, text, expected):
    body = answer(text)
    if case == 'count':
        body = re.sub(r'\s+', '', body)
    return {'answer': body, 'expected': expected, 'pass': body == expected,
            'thinking_closed': '</think>' in text}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--model', choices=['q2', 'bonsai', 'q8'])
    parser.add_argument('--q2-no-thinking-only', action='store_true',
                        help='Follow-up only after separately preserved thinking diagnostic')
    args = parser.parse_args()
    def interrupted(signum, frame):
        raise KeyboardInterrupt(f'received signal {signum}')
    signal.signal(signal.SIGTERM, interrupted)
    run = ROOT / 'runs' / args.run_id
    run.mkdir(exist_ok=False)
    (run / 'raw').mkdir()

    def save(name, value):
        target = run / name
        temporary = target.with_suffix(target.suffix + '.tmp')
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2))
        temporary.replace(target)

    state = {'status': 'started', 'pid': os.getpid(), 'completed': [],
             'scope': 'short diagnostics only; not formal benchmark'}
    save('state.json', state)
    if args.model is None:
        # Separate processes release each model before loading the next.
        try:
            for model in ['q2', 'bonsai', 'q8']:
                child_id = args.run_id + '-' + model
                state.update(status='running', current_model=model, current_run=child_id)
                save('state.json', state)
                with (run / (model + '.log')).open('x') as log:
                    command = [sys.executable, __file__, '--run-id', child_id, '--model', model]
                    if args.q2_no_thinking_only:
                        command.append('--q2-no-thinking-only')
                    child = subprocess.Popen(command,
                                             stdout=log, stderr=subprocess.STDOUT)
                    state['child_pid'] = child.pid
                    save('state.json', state)
                    code = child.wait()
                child_state = json.loads((ROOT / 'runs' / child_id / 'state.json').read_text())
                state['completed'].append({'model': model, 'run': child_id, 'state': child_state, 'exit_code': code})
                if code != 0 or not child_state.get('worker_finished'):
                    raise RuntimeError(f'{model} runtime failure; stop subsequent models')
            state.update(status='complete', current_model=None, child_pid=None)
        except BaseException as exc:
            state.update(status='needs_diagnosis', error=repr(exc))
            raise
        finally:
            state['worker_finished'] = True
            save('state.json', state)
        return

    if not 9 <= dt.datetime.now(ZoneInfo('Asia/Shanghai')).hour < 20:
        raise RuntimeError('Outside conservative diagnostic admission window')
    processes = subprocess.check_output(['ps', '-axo', 'pid,command'], text=True)
    for line in processes.splitlines():
        if any(marker in line for marker in ('bonsai_speed.py', 'q4_optiq_speed.py',
                'bonsai_agent_server.py', 'q4_optiq_server.py', 'mlx_vlm.server',
                'llama-server', 'ollama runner')):
            raise RuntimeError('Another benchmark/model process is active: ' + line.strip())
    try:
        with urllib.request.urlopen('http://127.0.0.1:11434/api/ps', timeout=3) as response:
            if json.load(response).get('models'):
                raise RuntimeError('Ollama has a loaded model')
    except urllib.error.URLError as exc:
        state['ollama_preflight'] = repr(exc)
        save('state.json', state)
    profiles = json.loads((ROOT / 'configs/agent_model_profiles.json').read_text())
    profile = profiles['models'][args.model]
    pack = Path(profile['model_path'])
    q2_modes = [False] if args.q2_no_thinking_only else [True, False]
    config = {'model': profile, 'cases': CASES, 'thinking_modes': q2_modes if args.model == 'q2' else [True],
              'sampler': profiles['common']['sampler'], 'seed': 380027, 'prefill_step_size': 256,
              'thinking_budget': None, 'mtp': False, 'kv_quantization': None,
              'output_policy': 'native context minus actual prompt; no wall timeout',
              'cache': 'fresh per request', 'runtime': 'MLX-VLM; custom Hadamard loader for Bonsai',
              'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    save('config.snapshot.json', config)
    os.environ['MLX_MAX_OPS_PER_BUFFER'] = '1'
    os.environ['MLX_MAX_MB_PER_BUFFER'] = '1'
    os.environ['MLX_VLM_TOKEN_QUEUE_TIMEOUT'] = '0'
    os.environ.pop('THINKING_BUDGET', None)
    if args.model == 'bonsai':
        sys.path.insert(0, str(pack / 'runtime'))
    from bonsai_prompt_alias import install
    install()
    import mlx.core as mx
    from mlx_vlm.generate import stream_generate
    from mlx_four_point_eval import ResourceSampler
    from bonsai_speed import digest
    if args.model == 'bonsai':
        from vision_artifact import load_vl_model as load
    else:
        from mlx_vlm import load
    resource = None
    try:
        state['status'] = 'loading'
        save('state.json', state)
        model, processor = load(pack)[:2]
        tokenizer = processor.tokenizer
        metadata = {name: hashlib.sha256((pack / name).read_bytes()).hexdigest()
                    for name in ['config.json', 'tokenizer_config.json', 'chat_template.jinja', 'generation_config.json']
                    if (pack / name).exists()}
        save('environment.json', {'versions': {p: importlib.metadata.version(p) for p in ['mlx', 'mlx-vlm', 'mlx-lm', 'transformers']},
                                  'weight_sha256': {p.name: digest(p) for p in sorted(pack.glob('model*.safetensors'))},
                                  'metadata_sha256': metadata,
                                  'quantized_module_count': sum(hasattr(m, 'bits') for _, m in model.named_modules()),
                                  'model_class': type(model).__module__ + '.' + type(model).__name__,
                                  'effective_chat_template': tokenizer.chat_template,
                                  'eos_token_id': tokenizer.eos_token_id})
        for thinking in config['thinking_modes']:
            for case, question, expected in CASES:
                case_id = f'{case}-thinking{int(thinking)}'
                state.update(status='running', current_case=case_id)
                save('state.json', state)
                prompt = tokenizer.apply_chat_template([{'role': 'user', 'content': question}], tokenize=False,
                    add_generation_prompt=True, enable_thinking=thinking, reasoning_effort='xhigh')
                (run / 'raw' / f'{case_id}.prompt.txt').write_text(prompt)
                mx.random.seed(380027)
                mx.clear_cache()
                resource = ResourceSampler(run / 'raw' / f'{case_id}.resources.jsonl', os.getpid(),
                                           interval=5, grace=90, abort=lambda: None)
                resource.start()
                start = time.monotonic()
                text = ''
                final = None
                with (run / 'raw' / f'{case_id}.tokens.jsonl').open('x') as tokens:
                    for result in stream_generate(model, processor, prompt,
                        max_tokens=262144-len(tokenizer.encode(prompt)), temperature=1.0, top_p=.95,
                        top_k=20, min_p=0.0, repetition_penalty=1.0, prefill_step_size=256):
                        text += result.text
                        final = result
                        tokens.write(json.dumps({'token': result.token, 'text': result.text,
                            'generation_tokens': result.generation_tokens, 'finish_reason': result.finish_reason,
                            'elapsed_seconds': time.monotonic()-start})+'\n')
                        tokens.flush()
                        if resource.safety_event.is_set():
                            raise RuntimeError(resource.reason)
                (run / 'raw' / f'{case_id}.response.txt').write_text(text)
                row = {'case': case_id, 'model': args.model, 'thinking': thinking,
                       'actual_prompt_tokens': final.prompt_tokens, 'actual_output_tokens': final.generation_tokens,
                       'finish_reason': final.finish_reason, 'wall_seconds': time.monotonic()-start,
                       'score': score(case, text, expected), 'resources': resource.stop()}
                resource = None
                with (run / 'results.jsonl').open('a') as handle:
                    handle.write(json.dumps(row, ensure_ascii=False)+'\n')
                state['completed'].append(case_id)
                save('state.json', state)
                print(case_id, row['actual_output_tokens'], row['finish_reason'], row['score'], flush=True)
                if final.finish_reason != 'stop':
                    raise RuntimeError('Non-natural terminal; stop diagnostic')
        state.update(status='complete', current_case=None)
    except BaseException as exc:
        state.update(status='diagnostic_interrupted' if isinstance(exc, KeyboardInterrupt) else 'needs_diagnosis', error=repr(exc))
        raise
    finally:
        if resource:
            resource.stop()
        state['worker_finished'] = True
        save('state.json', state)


if __name__ == '__main__':
    main()
