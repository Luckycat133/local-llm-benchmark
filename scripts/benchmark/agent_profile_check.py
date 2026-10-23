#!/usr/bin/env python3
"""Audit prepared profiles without loading/downloading models; never guess readiness."""
import argparse
import json
import urllib.request
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROFILES = ROOT / 'configs/agent_model_profiles.json'


def load_profile(name):
    data = json.loads(PROFILES.read_text())
    validate(data)
    return data['common'], data['models'][name]


def agent_environment(name, inherited=None):
    """One source of effective settings for future queues and crouter adapters."""
    common, profile = load_profile(name)
    env = dict(os.environ if inherited is None else inherited)
    # Image workaround is opt-in per recorded runtime phase, never ambient.
    env.pop('APC_IMAGE_EMBED_HASH_FIX', None)
    for key in ('MLX_VLM_THINKING_BUDGET', 'MLX_THINKING_BUDGET',
                'BONSAI_THINKING_BUDGET', 'THINKING_BUDGET'):
        env.pop(key, None)
    sampler = common['sampler']
    env.update(common['mlx_vlm_environment'])
    env.update(MLX_MAX_OUTPUT_TOKENS=str(common['context_tokens']),
               CLAUDE_CODE_MAX_OUTPUT_TOKENS=str(common['context_tokens']),
               MLX_TOP_K=str(sampler['top_k']), MLX_MIN_P=str(sampler['min_p']),
               MLX_REASONING_EFFORT=common['reasoning_effort'],
               MLX_UPSTREAM_MODEL=profile['model_path'] or '',
               LOCAL_AGENT_PROFILE=name, ISOLATE_WORKSPACE='1', SCREEN_RECORDING_MODE='off')
    for key in ('temperature', 'top_p', 'repetition_penalty', 'presence_penalty', 'frequency_penalty'):
        env['MLX_' + key.upper()] = str(sampler[key])
        if name == 'bonsai':
            env['BONSAI_' + key.upper()] = str(sampler[key])
    return env


def request_settings(name):
    common, _ = load_profile(name)
    return {**common['sampler'], 'max_tokens': common['context_tokens'],
            'reasoning_effort': common['reasoning_effort'],
            'chat_template_kwargs': {'enable_thinking': True, 'preserve_thinking': True,
                                     'reasoning_effort': common['reasoning_effort']}}


def server_plan(name, mtp=None, reference_dir=None):
    common, profile = load_profile(name)
    enabled = profile['mtp_requested'] if mtp is None else mtp
    if enabled and name in ('bonsai', 'q2'):
        raise ValueError('MTP is disabled by the agreed Bonsai/Q2 test policy')
    path = profile['model_path'] or '<verified-local-snapshot>'
    if name == 'q8' and enabled and reference_dir is not None:
        reference_dir = Path(reference_dir).parent / 'q8-model-reference'
        command = [str(ROOT / '.venv-optiq/bin/python'), str(ROOT / 'scripts/benchmark/q8_optiq_server.py'),
                   '--reference-dir', str(reference_dir), 'serve', '--model', path,
                   '--host', '127.0.0.1', '--port', '8000', '--max-tokens', str(common['context_tokens']),
                   '--temp', '1.0', '--top-p', '0.95', '--top-k', '20',
                   '--prompt-cache-bytes', '8000000000', '--max-concurrent', '1',
                   '--prefill-step-size', str(common['prefill_step_size']), '--max-context', 'off',
                   '--on-generation-death', 'exit', '--mtp', '--mtp-depth', '1']
        return {'profile': name, 'mtp_requested': True, 'command': command, 'environment': {},
                'request_settings': request_settings(name), 'runtime_verified': False,
                'pending': ['actual HTTP tools/cache/MTP gate'], 'launch_allowed': False,
                'purpose': 'explicit approved donor entry; current-runtime gates required'}
    if profile['runtime'] == 'optiq':
        command = [profile.get('runtime_executable', '<isolated-optiq-env>/bin/optiq'), 'serve', '--model', path,
                   '--host', '127.0.0.1', '--port', '8000', '--max-tokens', str(common['context_tokens']),
                   '--temp', '1.0', '--top-p', '0.95', '--top-k', '20',
                   '--prompt-cache-bytes', '8000000000', '--max-concurrent', '1',
                   '--prefill-step-size', str(common['prefill_step_size']),
                   '--max-context', 'off', '--on-generation-death', 'exit']
        if enabled:
            command += ['--mtp', '--mtp-depth', '1']
        environment = {}
        if profile.get('server_entry'):
            command = [profile['runtime_python'], str(ROOT / profile['server_entry'])] + command[1:]
    else:
        command = [str(ROOT / '.venv/bin/python'), str(ROOT / 'scripts/benchmark/bonsai_agent_server.py'),
                   '--model', path, '--host', '127.0.0.1', '--port', '8000',
                   '--prefill-step-size', str(common['prefill_step_size']),
                   '--max-tokens', str(common['context_tokens']), '--enable-thinking']
        environment = common['mlx_vlm_environment']
        # A config flag without an actual verified head is never an ON command.
        if enabled:
            command = None
    return {'profile': name, 'mtp_requested': enabled, 'command': command,
            'environment': environment, 'request_settings': request_settings(name),
            'runtime_verified': False, 'pending': profile['pending'],
            'launch_allowed': False, 'purpose': 'prepared plan; runtime gates required before formal queue'}


def validate(data):
    common = data['common']
    assert common['thinking_budget'] is None
    assert common['agent_wall_timeout'] is None
    assert common['context_tokens'] == 262144
    assert common['output_policy'] == 'native_context_minus_actual_prompt_tokens'
    assert common['reasoning_effort'] == 'xhigh'
    assert common['preserve_thinking'] is True
    assert common['agent_concurrency'] == 1
    assert common['prefix_cache_required'] is True
    assert common['mlx_vlm_environment']['APC_ENABLED'] == '1'
    assert common['mlx_vlm_environment']['MLX_VLM_TOKEN_QUEUE_TIMEOUT'] == '0'
    assert common['sampler'] == {'temperature': 1.0, 'top_p': .95, 'top_k': 20, 'min_p': 0.0,
                                 'presence_penalty': 0.0, 'repetition_penalty': 1.0, 'frequency_penalty': 0.0}
    assert set(data['models']) == {'bonsai', 'q2', 'q4', 'q8'}
    assert not data['models']['bonsai']['mtp_requested'] and not data['models']['q2']['mtp_requested']
    assert data['models']['q4']['mtp_requested'] and data['models']['q8']['mtp_requested']


def inspect(name, profile, url=None):
    report = {'profile': name, 'repo': profile['repo'], 'configuration_valid': True,
              'runtime_verified': False, 'pending': profile['pending'], 'model_present': False}
    path = Path(profile['model_path']) if profile['model_path'] else None
    if path and (path / 'config.json').exists():
        config = json.loads((path / 'config.json').read_text())
        report.update(model_present=True, model_type=config.get('model_type'),
                      vision_config_present=bool(config.get('vision_config')), configured_quantization=config.get('quantization'))
        index_path = path / 'model.safetensors.index.json'
        if index_path.exists():
            index = json.loads(index_path.read_text())
            keys = index.get('weight_map', {})
            report['mtp_weight_names_present'] = any('mtp.' in key or 'nextn.' in key for key in keys)
        else:
            report['mtp_weight_names_present'] = None
        report['mtp_config_layers'] = config.get('text_config', config).get('mtp_num_hidden_layers', 0)
    if url:
        with urllib.request.urlopen(url.rstrip('/') + '/health', timeout=5) as response:
            health = json.load(response)
        if not path or health.get('loaded_model') != str(path):
            raise ValueError('live model identity mismatch; refusing to approve a different model')
        report['health'] = health
        with urllib.request.urlopen(url.rstrip('/') + '/v1/cache/stats', timeout=5) as response:
            report['cache_stats'] = json.load(response)
        report['cache_enabled_live'] = health.get('apc_enabled', False)
        # Keep overall runtime readiness false: cache flag alone cannot prove
        # sampler, tool binding, actual restore, vision, video or active MTP.
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model', choices=['bonsai', 'q2', 'q4', 'q8'])
    parser.add_argument('--base-url')
    parser.add_argument('--plan', action='store_true')
    args = parser.parse_args()
    if args.base_url and not args.model:
        parser.error('base-url requires exact --model')
    data = json.loads(PROFILES.read_text())
    validate(data)
    names = [args.model] if args.model else list(data['models'])
    print(json.dumps([server_plan(name) if args.plan else inspect(name, data['models'][name], args.base_url)
                      for name in names], ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
