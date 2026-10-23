#!/usr/bin/env python3
"""Short fixed-input speed points, cold KV, natural EOS, real engine counters."""
import argparse
import csv
import datetime as dt
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import signal
import subprocess
import time
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

from agent_profile_check import ROOT, load_profile
from bonsai_speed import prepare_prompt
from mlx_four_point_eval import ResourceSampler, MactopRecorder
from q4_optiq_server import install_engine_prefill, install_engine_sampling, install_engine_decode_state, install_engine_mtp_commit


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--allow-darkbloom', action='store_true')
    parser.add_argument('--include-32k', action='store_true')
    parser.add_argument('--include-mtp-pair', action='store_true')
    parser.add_argument('--sanity-only', action='store_true', help='Only the real READY gate; no fixed speed points')
    parser.add_argument('--sanity-mtp', action='store_true', help='Verify actual drafting/acceptance in the READY gate')
    parser.add_argument('--targets', nargs='+', type=int, choices=[8192, 16384, 32768, 65536], default=[8192])
    parser.add_argument('--model', choices=['q4', 'q8'], default='q4')
    args = parser.parse_args()
    if Path(args.run_id).name != args.run_id:
        parser.error('run-id must be a directory name')
    if not 9 <= dt.datetime.now(ZoneInfo('Asia/Shanghai')).hour < 21:
        raise RuntimeError('outside daytime window')
    processes = subprocess.check_output(['ps', '-axo', 'pid,comm,args'], text=True)
    markers = ('bonsai_agent_server.py', 'bonsai_runtime_sanity.py', 'bonsai_speed.py',
               'bonsai_frontend_queue.py', 'q4_optiq_server.py', 'q4_optiq_sanity.py',
               'q4_optiq_speed.py',
               'mlx_vlm.server', 'llama-server', 'ollama runner')
    for line in processes.splitlines():
        if line.split()[0] == str(os.getpid()):
            continue
        if any(marker in line for marker in markers):
            raise RuntimeError('another model/verification process is active')
        if 'Darkbloom.app/Contents/MacOS/darkbloom start' in line and not args.allow_darkbloom:
            raise RuntimeError('Darkbloom background requires explicit acceptance')
    try:
        with urllib.request.urlopen('http://127.0.0.1:11434/api/ps', timeout=3) as response:
            if json.load(response).get('models'):
                raise RuntimeError('Ollama model loaded')
    except urllib.error.URLError as error:
        if not isinstance(error.reason, ConnectionRefusedError):
            raise
    common, profile = load_profile(args.model)
    manifest = []
    if args.model == 'q4':
        acquisition = ROOT / profile['acquisition_run']
        record = json.loads((acquisition / 'state.json').read_text())
        if record['status'] != 'artifacts_verified' or record['revision'] != profile['revision']:
            raise RuntimeError('model acquisition identity mismatch')
        manifest = [json.loads(line) for line in (acquisition / 'results.jsonl').read_text().splitlines()
                    if json.loads(line).get('event') == 'artifact_verified']
    pack = Path(profile['model_path'])
    if any((pack / item['file']).stat().st_size != item['bytes'] for item in manifest):
        raise RuntimeError('verified artifact size changed')
    versions = {name: importlib.metadata.version(name) for name in ('mlx-optiq', 'mlx', 'mlx-lm', 'transformers')}
    if versions['mlx-optiq'] != '0.5.19':
        raise RuntimeError('unreviewed OptiQ version')
    run = ROOT / 'runs' / args.run_id
    run.mkdir(exist_ok=False)
    (run / 'raw').mkdir()
    def save(name, value):
        path = run / name
        temp = path.with_suffix(path.suffix + '.tmp')
        temp.write_text(json.dumps(value, ensure_ascii=False, indent=2))
        temp.replace(path)
    def event(**value):
        value['time'] = dt.datetime.now(dt.timezone.utc).isoformat()
        with (run / 'results.jsonl').open('a') as handle:
            handle.write(json.dumps(value, ensure_ascii=False) + '\n')
        print(json.dumps(value, ensure_ascii=False), flush=True)
    state = {'status': 'loading', 'pid': os.getpid(), 'completed': [], 'agent_queue': 'paused'}
    save('state.json', state)
    for key in ('MLX_MAX_OPS_PER_BUFFER', 'MLX_MAX_MB_PER_BUFFER', 'MLX_VLM_THINKING_BUDGET',
                'MLX_THINKING_BUDGET', 'THINKING_BUDGET'):
        os.environ.pop(key, None)
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
    points = [] if args.sanity_only else [(target, 0) for target in args.targets]
    if not args.sanity_only and args.include_32k and (32768, 0) not in points:
        points.append((32768, 0))
    if not args.sanity_only and args.include_mtp_pair:
        points.append((8192, 1))
    save('config.snapshot.json', {'model': profile['repo'], 'revision': profile['revision'],
        'quantization': profile['quantization'], 'points': points, 'seed': 380027,
        'sampler': common['sampler'], 'thinking': True, 'thinking_budget': None,
        'prefill_step_size': 256, 'kv_quantization': None, 'cache': 'independent cold KV every case',
        'output_policy': '262144 minus actual prompt tokens; natural EOS',
        'prompt_generator': 'same prepare_prompt as Bonsai fixed ROW128 speed baseline',
        'backend': 'OptiQ OptiqEngine.generate_stream, identical engine for AR and MTP',
        'decode_definition': 'actual emitted token count / elapsed from evaluated prefill end to terminal',
        'sanity_only': args.sanity_only, 'sanity_mtp': args.sanity_mtp,
        'ttft_definition': 'first yielded token wall time; engine buffers one token ahead',
        'metal_submission': 'MLX defaults; no Bonsai repair caps', 'darkbloom_accepted': args.allow_darkbloom,
        'prefill_materialization': 'each 256 chunk evaluates hidden/logits and all KV/GDN states; clears temporary allocator cache',
        'decode_materialization': 'each emitted AR/MTP event materializes committed cache state and clears temporary allocator cache',
        'mtp_commit': 'OptiQ0.5.19 prefix commit owns KV trim; duplicate engine trim removed',
        'long_kv_attention': 'Qwen text SDPA vector workaround threshold61440 query_step<=4; full context and original precision' if max(args.targets) >= 65536 else 'not installed',
        'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'sampling_wrapper_sha256': hashlib.sha256((ROOT / 'scripts/benchmark/q4_optiq_server.py').read_bytes()).hexdigest(),
        'artifact_manifest': manifest, 'versions': versions})
    try:
        import mlx.core as mx
        if max(args.targets) >= 65536:
            from long_kv_vector_attention import install_text
            install_text()
        from optiq.runtime import engine as engine_module
        install_engine_prefill(engine_module.OptiqEngine, evaluate=mx.eval, clear_cache=mx.clear_cache)
        install_engine_mtp_commit(engine_module.OptiqEngine)
        install_engine_decode_state(engine_module.OptiqEngine, mx.eval, mx.clear_cache)
        install_engine_sampling(engine_module)
    except BaseException as error:
        state.update(status='needs_diagnosis', worker_finished=True, error=repr(error))
        save('state.json', state)
        event(event='runtime_adapter_error', error=repr(error))
        raise
    engine = None
    summaries = []
    sampler = None
    power = MactopRecorder(run)
    def interrupted(signum, frame):
        raise KeyboardInterrupt(f'signal {signum}')
    signal.signal(signal.SIGTERM, interrupted)
    try:
        begin_load = time.monotonic()
        load_path = pack
        if args.model == 'q8':
            # Read-only weight/config links plus the already approved donor head.
            # Never copy the donor quantization config or mutate the Q8 source.
            donor = profile['mtp_donor_candidate']
            sidecar = Path(donor['local_path'])
            base_config = json.loads((pack/'config.json').read_text())
            donor_config = json.loads((sidecar.parent.parent/'config.json').read_text())
            base_text = base_config.get('text_config',base_config)
            donor_text = donor_config.get('text_config',donor_config)
            for key in ('hidden_size','intermediate_size','num_hidden_layers','num_attention_heads',
                        'num_key_value_heads','head_dim','linear_key_head_dim','linear_value_head_dim',
                        'linear_num_key_heads','linear_num_value_heads','full_attention_interval',
                        'mtp_num_hidden_layers','vocab_size'):
                if base_text.get(key) != donor_text.get(key):
                    raise RuntimeError('Q8/donor architecture mismatch: '+key)
            base_weights = {}
            for source in sorted(pack.glob('model*.safetensors')):
                hashed = hashlib.sha256()
                with source.open('rb') as f:
                    for block in iter(lambda:f.read(8*1024*1024),b''):
                        hashed.update(block)
                base_weights[source.name] = {'bytes':source.stat().st_size,'sha256':hashed.hexdigest()}
            save('base-weight-identity.json',base_weights)
            hasher = hashlib.sha256()
            with sidecar.open('rb') as f:
                for block in iter(lambda: f.read(8*1024*1024), b''):
                    hasher.update(block)
            if hasher.hexdigest() != donor['sha256']:
                raise RuntimeError('Q8 MTP donor digest changed')
            load_path = run / 'model-reference'
            load_path.mkdir()
            for source in pack.iterdir():
                if source.name != 'optiq':
                    (load_path / source.name).symlink_to(source)
            (load_path / 'optiq').mkdir()
            (load_path / 'optiq/mtp.safetensors').symlink_to(sidecar)
            save('model-reference.json', {'base_source': str(pack), 'base_config_sha256': hashlib.sha256((pack/'config.json').read_bytes()).hexdigest(),
                 'donor': donor, 'policy': 'base weights/config are read-only links, donor sidecar only'})
        begin_load = time.monotonic()
        if args.model == 'q8':
            from optiq.runtime.mtp.runtime import load as load_runtime
            from optiq.runtime.mtp.mtp_patch import MTPContract
            # The donor head is 4-bit even though the main Q8 trunk is 8-bit.
            # Keep its approved policy explicit rather than inferring 8-bit
            # from the unchanged base config (which would mismatch shapes).
            contract = MTPContract(mtp_prequantized=True, mtp_quant_bits=4,
                mtp_quant_group_size=64, mtp_quant_mode='affine', mtp_quant_policy='cyankiwi')
            rt = load_runtime(load_path, contract=contract)
            engine = engine_module.OptiqEngine.__new__(engine_module.OptiqEngine)
            engine._init_from_runtime(rt, str(load_path))
            save('mtp-loader-contract.json', {'bits':4,'group_size':64,'mode':'affine',
                 'policy':'cyankiwi','prequantized':True,'base_quantization_unchanged':True})
        else:
            engine = engine_module.OptiqEngine(str(load_path), stream_experts='off')
        load_seconds = time.monotonic() - begin_load
        save('environment.json', {'versions': versions, 'load_seconds': load_seconds,
             'head_loaded': engine.has_mtp, 'swap': subprocess.check_output(['sysctl', 'vm.swapusage'], text=True),
             'memory_pressure': subprocess.check_output(['sysctl', 'kern.memorystatus_vm_pressure_level'], text=True)})
        if (args.include_mtp_pair or args.sanity_mtp) and not engine.has_mtp:
            raise RuntimeError('MTP requested, head not actually loaded')
        event(event='model_loaded', load_seconds=load_seconds, head_loaded=engine.has_mtp)
        # Tiny sanity before spending time on fixed points; no output budget.
        sanity_prompt = engine._tokenizer.apply_chat_template(
            [{'role': 'user', 'content': 'Return exactly READY.'}], tokenize=False,
            add_generation_prompt=True, enable_thinking=True, reasoning_effort='xhigh')
        sanity_ids = engine._tokenizer.encode(sanity_prompt, add_special_tokens=False)
        mx.random.seed(380027)
        sanity_events = list(engine.generate_stream('', prompt_ids=sanity_ids,
            max_tokens=262144-len(sanity_ids), depth=1 if args.sanity_mtp else 0,
            temperature=1.0, top_p=.95, top_k=20, min_p=0.0))
        sanity_tokens = [ev['token'] for ev in sanity_events]
        sanity_text = engine._tokenizer.decode(sanity_tokens, skip_special_tokens=False)
        sanity_stats = getattr(engine, '_last_stats', None) if args.sanity_mtp else None
        sanity_drafts = getattr(sanity_stats, 'drafts_attempted', 0)
        sanity_accepted = sum(bool(ev['from_draft']) for ev in sanity_events)
        with (run/'raw/sanity.tokens.jsonl').open('x') as handle:
            for ev in sanity_events:
                handle.write(json.dumps(ev)+'\n')
        save('sanity.json', {'prompt_tokens': len(sanity_ids), 'output_tokens': len(sanity_tokens),
            'response': sanity_text, 'mtp': args.sanity_mtp, 'head_loaded': engine.has_mtp,
            'drafts_attempted': sanity_drafts, 'accepted_emitted': sanity_accepted,
            'terminal_event': bool(sanity_events and sanity_events[-1]['done'])})
        sanity_answer = sanity_text.split('</think>')[-1].split('<|')[0].strip()
        if sanity_answer != 'READY' or not sanity_tokens or sanity_tokens[-1] not in engine._eos_ids():
            raise RuntimeError('short sanity terminal failed')
        if args.sanity_mtp and (not sanity_drafts or not sanity_accepted):
            raise RuntimeError('short sanity missing actual MTP drafting/acceptance')
        power.start()
        for target, depth in points:
            name = f'{target}-mtp{depth}'
            if summaries:
                base = summaries[0]
                estimate = 2 * (base['prefill_seconds'] * (target / 8192) ** 2 + base['decode_seconds'])
                seconds_left = 21 * 3600 - (dt.datetime.now(ZoneInfo('Asia/Shanghai')).hour * 3600
                                            + dt.datetime.now(ZoneInfo('Asia/Shanghai')).minute * 60)
                if estimate > seconds_left:
                    event(event='case_deferred_admission', case=name, estimate_seconds=estimate)
                    state.setdefault('deferred', []).append(name)
                    continue
            prompt, counted = prepare_prompt(engine._tokenizer, target)
            ids = engine._tokenizer.encode(prompt, add_special_tokens=False)
            (run / 'raw' / f'{name}.prompt.txt').write_text(prompt)
            state.update(status='running', current_case=name)
            save('state.json', state)
            event(event='case_start', case=name, prompt_tokens=counted,
                  prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest())
            sampler = ResourceSampler(run / 'raw' / f'{name}.resources.jsonl', os.getpid(), 5, 90, lambda: None).start()
            mx.clear_cache()
            mx.reset_peak_memory()
            mx.random.seed(380027)
            start = time.monotonic()
            tokens, accepted, ttft, prefill_seconds, terminal = [], 0, None, None, False
            windows = []
            previous_count, previous_time = 0, None
            with (run / 'raw' / f'{name}.tokens.jsonl').open('x') as raw:
                for ev in engine.generate_stream('', prompt_ids=ids, chat_template=False,
                    max_tokens=262144-counted, depth=depth, temperature=1.0, top_p=.95, top_k=20, min_p=0.0):
                    if sampler.safety_event.is_set():
                        raise RuntimeError('safety_stop: ' + sampler.reason)
                    now = time.monotonic()
                    tokens.append(ev['token'])
                    accepted += bool(ev['from_draft'])
                    terminal = ev['done']
                    raw.write(json.dumps({'elapsed_s': now-start, **ev}) + '\n')
                    if ttft is None:
                        ttft = now-start
                        prefill_seconds = ev['prefill_time_s']
                        previous_count, previous_time = 1, now
                        event(event='first_token', case=name, ttft_seconds=ttft,
                              prefill_seconds=prefill_seconds, actual_prompt_tokens=ev['prompt_tokens'])
                    if len(tokens)-previous_count >= 128:
                        windows.append({'tokens': len(tokens), 'tokens_per_second': (len(tokens)-previous_count)/(now-previous_time)})
                        previous_count, previous_time = len(tokens), now
            elapsed = time.monotonic()-start
            text = engine._tokenizer.decode(tokens, skip_special_tokens=False)
            (run / 'raw' / f'{name}.response.txt').write_text(text)
            body = text.split('</think>')[-1]
            actual = [line.strip() for line in body.splitlines() if line.strip().startswith('ROW ')]
            expected = [f'ROW {i:03d} | RETAIN' for i in range(1, 129)]
            # Ending control tokens may share a line with the final ROW.
            actual = [line.split('<|')[0].strip() for line in actual]
            stats = getattr(engine, '_last_stats', None) if depth else None
            row = {'model': 'Q4 OptiQ' if args.model == 'q4' else 'Q8 MLX / OptiQ engine', 'target': target, 'mtp_depth': depth,
                   'actual_prompt_tokens': counted, 'actual_output_tokens': len(tokens), 'cached_tokens': 0,
                   'prefill_seconds': prefill_seconds, 'prefill_tok_s': counted/prefill_seconds,
                   'decode_seconds': elapsed-prefill_seconds, 'decode_tok_s': len(tokens)/(elapsed-prefill_seconds),
                   'ttft_seconds': ttft, 'wall_seconds': elapsed, 'mlx_peak_memory_gb': mx.get_peak_memory()/1e9,
                   'finish_reason': 'stop' if tokens[-1] in engine._eos_ids() else 'length_or_unknown',
                   'terminal_event': terminal, 'output_integrity': actual == expected,
                   'actual_rows': len(actual), 'thinking_end_present': '</think>' in text,
                   'resources': sampler.stop(), 'rolling_decode': windows,
                   'drafts_attempted': stats.drafts_attempted if stats else 0, 'accepted_emitted': accepted}
            sampler = None
            event(event='case_end', case=name, **row)
            summaries.append(row)
            save('scorecard.json', {'cases': summaries})
            if not terminal or row['finish_reason'] != 'stop' or not row['output_integrity']:
                raise RuntimeError(f'{name}: terminal/output integrity failed')
            if depth and (not row['drafts_attempted'] or not accepted):
                raise RuntimeError('MTP produced no actual drafting/acceptance evidence')
            state['completed'].append(name)
            save('state.json', state)
        state.update(status='complete_with_deferred' if state.get('deferred') else 'complete', current_case=None)
    except BaseException as error:
        state.update(status='interrupted' if isinstance(error, KeyboardInterrupt) else 'needs_diagnosis', error=repr(error))
        event(event='run_error', error=repr(error))
        raise
    finally:
        if sampler:
            sampler.stop()
        power.stop()
        state['worker_finished'] = True
        save('state.json', state)
        if summaries:
            path = ROOT / 'artifacts/Qwen3.8量化对比/数据与复现/数据' / f'{args.model.upper()}速度数据-{args.run_id}.csv'
            path.parent.mkdir(parents=True, exist_ok=True)
            fields = ['model','target','mtp_depth','actual_prompt_tokens','actual_output_tokens','prefill_tok_s',
                      'decode_tok_s','ttft_seconds','wall_seconds','cached_tokens','finish_reason','output_integrity',
                      'mlx_peak_memory_gb','drafts_attempted','accepted_emitted']
            with path.open('x', newline='') as handle:
                writer = csv.DictWriter(handle, fieldnames=fields, extrasaction='ignore')
                writer.writeheader()
                writer.writerows(summaries)


if __name__ == '__main__':
    main()
