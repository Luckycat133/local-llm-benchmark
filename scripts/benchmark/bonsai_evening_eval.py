#!/usr/bin/env python3
"""Serial, evidence-preserving Bonsai evaluation with admission before nightly cutoff."""
import datetime as dt
import argparse
import gc
import hashlib
import importlib.metadata
import json
import os
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import mlx.core as mx
from mlx_vlm.generate import stream_generate
import yarn_context_eval as quality
from mlx_four_point_eval import ResourceSampler, MactopRecorder, system_sample

ROOT = Path(__file__).resolve().parents[2]
PACK = Path('/Users/jack/.cache/huggingface/hub/models--ternary-bonsai-2-27b/snapshots/local')
RUN = ROOT / 'runs/bonsai-2-27b-evening-20260930'
TZ = ZoneInfo('Asia/Shanghai')
CUTOFF = dt.datetime(2026, 9, 30, 21, 0, tzinfo=TZ)
sys.path.insert(0, str(PACK / 'runtime'))
from vision_artifact import load_vl_model


def event(kind, **fields):
    quality.append_jsonl(RUN / 'results.jsonl', {'event': kind, 'timestamp': quality.utc_now(), **fields})


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    global RUN
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', default=RUN.name)
    parser.add_argument('--no-thinking', action='store_true')
    parser.add_argument('--quality-only', action='store_true')
    args = parser.parse_args()
    if Path(args.run_id).name != args.run_id:
        raise ValueError('run id must be a directory name')
    RUN = ROOT / 'runs' / args.run_id
    cases = [('sanity', 0, 128), ('quality-8k', 8192, 8192),
             ('output-8k', 8192, 8192), ('quality-32k', 32768, 8192),
             ('quality-128k', 131072, 8192), ('quality-256k', 253952, 8192)]
    if args.quality_only:
        cases = [case for case in cases if case[0] in ('sanity', 'quality-8k', 'quality-32k')]
    if RUN.exists():
        raise RuntimeError('run exists; refusing to overwrite')
    RUN.mkdir()
    (RUN / 'raw').mkdir()
    config = {'model_path': str(PACK), 'backend': 'MLX-VLM with bundled Hadamard runtime',
              'cutoff': CUTOFF.isoformat(), 'seed': 380027, 'temperature': 0,
              'candidates': [case[0] for case in cases], 'enable_thinking': not args.no_thinking,
              'admission': '2x conservative prediction + 5 minute reserve; no scheduled mid-case stop'}
    quality.atomic_json(RUN / 'config.snapshot.json', config)
    state = {'status': 'running', 'completed_case_ids': [], 'skipped_case_ids': []}
    quality.atomic_json(RUN / 'state.json', state)
    environment = {'versions': {p: importlib.metadata.version(p) for p in ('mlx', 'mlx-vlm', 'mlx-lm', 'transformers')},
                   'model_sha256': digest(PACK / 'model.safetensors'),
                   'runtime_sha256': {p.name: digest(p) for p in (PACK / 'runtime').glob('*.py')},
                   'model_config': quality.read_json(PACK / 'config.json'),
                   'resources_before': system_sample(os.getpid())}
    started = time.monotonic()
    model, processor, _ = load_vl_model(PACK)
    environment['load_seconds'] = time.monotonic() - started
    quality.atomic_json(RUN / 'environment.json', environment)
    print(f"loaded in {environment['load_seconds']:.1f}s", flush=True)
    power = MactopRecorder(RUN)
    power.start()
    summaries = []
    class PromptClient:
        def apply_template(self, text):
            return processor.tokenizer.apply_chat_template([{'role': 'user', 'content': text}],
                   tokenize=False, add_generation_prompt=True, enable_thinking=not args.no_thinking)
        def token_count(self, text):
            return len(processor.tokenizer.encode(text, add_special_tokens=False))
    client = PromptClient()
    for case, target, cap in cases:
        remaining = (CUTOFF - dt.datetime.now(TZ)).total_seconds()
        measured = [r for r in summaries if r['case_id'].startswith('quality')]
        if measured:
            last = measured[-1]
            prefill_seconds = last['actual_prompt_tokens'] / max(last['prefill_tok_s'], 0.001)
            estimate = 2 * (prefill_seconds * max(1, target / last['actual_prompt_tokens']) ** 2
                            + cap / max(last['decode_tok_s'], 0.001)) + 300
        else:
            estimate = 1800 if target else 300
        if remaining < estimate:
            event('case_skipped', case_id=case, status='skipped', reason='insufficient evening time',
                  estimated_seconds=estimate, remaining_seconds=remaining)
            state['skipped_case_ids'].append(case)
            print(f'{case}: skip; estimate {estimate/60:.1f} min, remaining {remaining/60:.1f} min', flush=True)
            continue
        expected = None
        if target:
            prompt, expected, meta = quality.prepare_prompt(client, RUN, target, 380027)
            if case.startswith('output'):
                prompt = prompt.replace('exactly 128 strings', 'exactly 1024 strings').replace('ROW 128 | RETAIN', 'ROW 1024 | RETAIN')
        else:
            prompt = processor.tokenizer.apply_chat_template([{'role': 'user', 'content': '计算17乘以23，仅返回JSON：{"answer":整数}。'}],
                     tokenize=False, add_generation_prompt=True, enable_thinking=False)
        quality.write_gzip(RUN / 'raw' / f'{case}.prompt.txt.gz', prompt)
        state['current_case'] = case
        quality.atomic_json(RUN / 'state.json', state)
        event('case_start', case_id=case, target_prompt_tokens=target, output_cap=cap,
              prompt_sha256=quality.sha256_text(prompt), estimated_seconds=estimate)
        safety = []
        sampler = ResourceSampler(RUN / 'raw' / f'{case}.resources.jsonl', os.getpid(), 5, 90,
                                  lambda: safety.append(True)).start()
        mx.reset_peak_memory()
        mx.random.seed(380027)
        begin = time.monotonic()
        ttft = None
        text = ''
        windows = []
        last_count, last_time = 0, None
        final = None
        print(f'{case}: generating', flush=True)
        try:
            for result in stream_generate(model, processor, prompt, max_tokens=cap, temperature=0,
                                          prefill_step_size=2048):
                now = time.monotonic()
                if safety:
                    raise RuntimeError('resource safety stop')
                if ttft is None:
                    ttft = now - begin
                    last_time = now
                    print(f'{case}: first token {ttft:.2f}s', flush=True)
                text += result.text
                final = result
                if result.generation_tokens - last_count >= 256:
                    windows.append({'output_tokens': result.generation_tokens,
                                    'decode_tok_s': (result.generation_tokens - last_count) / (now - last_time)})
                    last_count, last_time = result.generation_tokens, now
            if final is None or final.finish_reason is None:
                raise RuntimeError('missing terminal generation result')
            if case == 'sanity':
                parsed = quality.parse_json_object(text)
                score = {'passed': bool(parsed) and parsed.get('answer') == 391}
            else:
                score = quality.score_composite(text, expected)
                if case.startswith('output'):
                    parsed = quality.parse_json_object(text) or {}
                    ledger = parsed.get('ledger', [])
                    score = {'parsed_json': bool(parsed), 'expected_rows': 1024,
                             'actual_rows': len(ledger),
                             'full_pass': ledger == [f'ROW {i:03d} | RETAIN' for i in range(1, 1025)]}
            row = {'case_id': case, 'status': 'success', 'actual_prompt_tokens': final.prompt_tokens,
                   'actual_output_tokens': final.generation_tokens, 'prefill_tok_s': final.prompt_tps,
                   'decode_tok_s': final.generation_tps, 'ttft_seconds': ttft,
                   'wall_seconds': time.monotonic() - begin, 'finish_reason': final.finish_reason,
                   'cached_tokens': final.cached_tokens, 'mlx_peak_memory_gb': final.peak_memory,
                   'resources': sampler.stop(), 'rolling_decode': windows, 'score': score,
                   'response': quality.write_gzip(RUN / 'raw' / f'{case}.response.txt.gz', text)}
            event('case_end', **row)
            summaries.append(row)
            state['completed_case_ids'].append(case)
            quality.atomic_json(RUN / 'scorecard.json', {'cases': summaries})
            print(f'{case}: {json.dumps({k:row[k] for k in ("actual_prompt_tokens","actual_output_tokens","prefill_tok_s","decode_tok_s","score")})}', flush=True)
            if case == 'sanity' and not score['passed']:
                raise RuntimeError('sanity failed; formal cases withheld')
        except Exception as exc:
            sampler.stop()
            event('case_end', case_id=case, status='failure', error=str(exc))
            state['status'] = 'failed'
            quality.atomic_json(RUN / 'state.json', state)
            power.stop()
            raise
        gc.collect()
        mx.clear_cache()
    power.stop()
    state.update(status='complete', current_case=None, completed_at=quality.utc_now())
    quality.atomic_json(RUN / 'state.json', state)
    print('evening suite complete', flush=True)


if __name__ == '__main__':
    main()
