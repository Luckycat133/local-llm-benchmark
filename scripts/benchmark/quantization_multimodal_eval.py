#!/usr/bin/env python3
"""Two common image/temporal-frame tasks, official thinking, one existing server.

Does not start or download models. Video is timestamped frames, NOT native video.
"""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.request
import urllib.error

from benchmark_io import file_sha256 as digest
from agent_profile_check import ROOT, request_settings, load_profile

MANIFEST = ROOT / 'runs/qwen38-multimodal-assets-hard-v2-20260912/manifest.json'
CASES = ('hard_image_chart_rule_binding', 'hard_video_crossing_occlusion')
DEFAULT_STREAM_TIMEOUT = 600.0
PROMPTS = {
    CASES[0]: '按图中完整规则判断哪些产线达标，并给出每条达标产线用于判断的有效产量和返工率。只返回JSON，格式为{"qualified":[{"line":...,"effective_output":...,"rework_rate":...}]}。不得遗漏脚注条件。',
    CASES[1]: '下列图片按视频时间顺序排列，每张图前标有时间戳。跟踪红色圆和蓝色方块，即使中途被灰色闸门遮挡。只返回JSON，格式为{"red":{"start":...,"end":...,"direction":...},"blue":{"start":...,"end":...,"direction":...}}。',
}


def score(case, text):
    import importlib.util
    spec = importlib.util.spec_from_file_location('legacy_hard_score', ROOT / 'scripts/benchmark/qwen38_mlx_multimodal_hard_eval.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if case != CASES[0]:
        return module.score(case, text)
    parsed = module.extract_json(text)
    items = parsed.get('qualified') if parsed else None
    exact = isinstance(items, list) and len(items) == 1 and isinstance(items[0], dict)
    item = items[0] if exact else {}
    rate = module.number(item.get('rework_rate'))
    # Both percent-string 2.6% and fractional numeric .026 are unambiguous.
    checks = {
        'qualified_exact_set': exact and module.norm(item.get('line')) == '乙线',
        'effective_output': exact and module.close(item.get('effective_output'), 910, .001),
        'rework_rate': exact and rate is not None and (abs(rate - 2.6) < .00001 or abs(rate - .026) < .000001),
    }
    return {'parsed_json': parsed, 'checks': checks, 'passed': all(checks.values()),
            'score': sum(checks.values()) / len(checks)}


def image_part(path):
    return {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + base64.b64encode(path.read_bytes()).decode()}}


def fixed_frames(video, directory):
    directory.mkdir(exist_ok=False)
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(video), '-vf', 'fps=3:start_time=0',
                    '-frames:v', '24', str(directory / 'frame-%03d.png')], check=True)
    files = sorted(directory.glob('frame-*.png'))
    if len(files) != 24:
        raise RuntimeError(f'expected 24 frames at 3fps; got {len(files)}')
    return [{'index': i, 'timestamp_seconds': i / 3, 'path': str(path),
             'sha256': digest(path), 'bytes': path.stat().st_size} for i, path in enumerate(files)]


def temporal_content(frames):
    content = []
    for frame in frames:
        content += [{'type': 'text', 'text': f"视频时间戳 {frame['timestamp_seconds']:.6f} 秒"},
                    image_part(Path(frame['path']))]
    return content


def frame_fingerprint(frames):
    stable = [{k: frame[k] for k in ('index', 'timestamp_seconds', 'sha256')} for frame in frames]
    return hashlib.sha256(json.dumps(stable, sort_keys=True).encode()).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--run-id', required=True)
    p.add_argument('--model', choices=('bonsai', 'q2', 'q4', 'q8'), required=True)
    p.add_argument('--base-url', default='http://127.0.0.1:8000')
    p.add_argument('--server-pid', type=int)
    p.add_argument('--server-log', type=Path)
    p.add_argument('--prepare-only', action='store_true')
    p.add_argument('--allow-darkbloom', action='store_true')
    args = p.parse_args()
    if not args.prepare_only and (not args.server_pid or not args.server_log):
        p.error('real requests require precise --server-pid and --server-log')
    if Path(args.run_id).name != args.run_id:
        p.error('run-id must be a directory name')
    run = ROOT / 'runs' / args.run_id
    run.mkdir(exist_ok=False)
    raw = run / 'raw'
    raw.mkdir()
    state = {'status': 'preparing', 'model': args.model, 'pid': os.getpid(), 'current_case': None,
             'completed': [], 'worker_finished': False, 'native_video_gate': 'NOT_RUN',
             'video_transport': 'video_as_timestamped_frames'}
    def write(name, data):
        with (run / name).open('x') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    def update(**fields):
        state.update(fields)
        state['updated_at'] = datetime.now(timezone.utc).isoformat()
        tmp = run / 'state.tmp'
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2))
        tmp.replace(run / 'state.json')
    def event(**fields):
        fields['at'] = datetime.now(timezone.utc).isoformat()
        with (run / 'results.jsonl').open('a') as f:
            f.write(json.dumps(fields, ensure_ascii=False) + '\n')
        print(json.dumps(fields, ensure_ascii=False), flush=True)
    update()
    try:
        manifest = json.loads(MANIFEST.read_text())
        cases = {item['id']: item for item in manifest['cases']}
        for name in CASES:
            for evidence in cases[name]['file_evidence']:
                path = MANIFEST.parent / evidence['path']
                if path.stat().st_size != evidence['bytes'] or digest(path) != evidence['sha256']:
                    raise RuntimeError(f'asset mismatch: {path}')
        video = MANIFEST.parent / 'media' / cases[CASES[1]]['files'][0]
        frames = fixed_frames(video, run / 'frames')
        write('frame-sequence.json', {'transport': 'video_as_timestamped_frames', 'source_sha256': digest(video),
              'fps': 3, 'frame_count': 24, 'fingerprint': frame_fingerprint(frames), 'frames': frames})
        common, profile = load_profile(args.model)
        write('config.snapshot.json', {'model': args.model, 'profile': profile, 'common': common,
              'request_settings': request_settings(args.model), 'seed': 380027, 'cases': CASES,
              'thinking_budget': None, 'mtp': False, 'metal_submission': 'device defaults',
              'manifest_sha256': digest(MANIFEST), 'script_sha256': digest(Path(__file__)),
              'video_transport': 'video_as_timestamped_frames', 'native_video_gate': 'NOT_RUN',
              'frame_fingerprint': frame_fingerprint(frames), 'accepted_darkbloom': args.allow_darkbloom})
        if args.prepare_only:
            update(status='prepared_only', worker_finished=True)
            return 0
        if not 9 <= time.localtime().tm_hour < 21:
            raise RuntimeError('outside 09–21 daytime window')
        def admitted(estimate=1200):
            clock = time.localtime()
            remaining = 21 * 3600 - (clock.tm_hour * 3600 + clock.tm_min * 60 + clock.tm_sec)
            return clock.tm_hour >= 9 and remaining >= estimate
        if not admitted():
            update(status='paused_schedule', reason='insufficient conservative window for real media gates')
            return 0
        processes = subprocess.check_output(['ps', 'ax', '-o', 'pid=,command='], text=True)
        markers = ('speed.py', 'speed_queue.py', 'frontend_queue.py', 'short_diagnosis.py', 'mtp_repair',
                   'quantization_multimodal_eval.py')
        conflicts = [line for line in processes.splitlines() if any(m in line for m in markers)
                     and int(line.strip().split()[0]) not in (os.getpid(), args.server_pid)]
        if conflicts:
            raise RuntimeError('another benchmark active: ' + '\n'.join(conflicts))
        try:
            with urllib.request.urlopen('http://127.0.0.1:11434/api/ps', timeout=5) as response:
                if json.load(response).get('models'):
                    raise RuntimeError('Ollama has a loaded model')
        except urllib.error.URLError as error:
            if not isinstance(error.reason, ConnectionRefusedError):
                raise
        os.kill(args.server_pid, 0)
        weights = sorted(Path(profile['model_path']).glob('model*.safetensors'))
        if not weights:
            raise RuntimeError('approved model weights missing')
        actual_weights = {path.name: digest(path) for path in weights}
        if profile.get('weight_sha256') and actual_weights.get('model.safetensors') != profile['weight_sha256']:
            raise RuntimeError('approved Bonsai digest mismatch')
        write('model-digests.json', actual_weights)
        def request(name, content, prompt, expected=None):
            body = {'model': profile['model_path'], 'messages': [{'role': 'user', 'content': content +
                    [{'type': 'text', 'text': prompt}]}], **request_settings(args.model), 'seed': 380027,
                    'stream': True, 'stream_options': {'include_usage': True}}
            write('raw/' + name + '.request.json', body)
            update(status='prompt_started', current_case=name)
            start = time.monotonic()
            event(event='prompt_started', case=name)
            answer, reasoning, usage, terminal, first = '', '', {}, None, None
            log_offset = args.server_log.stat().st_size if args.server_log.exists() else 0
            from mlx_four_point_eval import ResourceSampler, MactopRecorder
            sampler = ResourceSampler(raw / (name + '.resources.jsonl'), args.server_pid, 5, 90, lambda: None)
            sampler.start()
            power = MactopRecorder(run / (name + '-power'))
            power.start()
            response = None
            stream = None
            try:
                req = urllib.request.Request(args.base_url.rstrip('/') + '/v1/chat/completions',
                    data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
                response = urllib.request.urlopen(req, timeout=DEFAULT_STREAM_TIMEOUT)
                stream = (raw / (name + '.sse.jsonl')).open('x')
                for line in response:
                    line = line.decode().strip()
                    if not line.startswith('data: '):
                        continue
                    if line[6:] == '[DONE]':
                        break
                    chunk = json.loads(line[6:])
                    stream.write(json.dumps(chunk) + '\n')
                    stream.flush()
                    usage = chunk.get('usage') or usage
                    for choice in chunk.get('choices', []):
                        delta = choice.get('delta', {})
                        text = delta.get('content') or ''
                        thought = delta.get('reasoning_content') or delta.get('reasoning') or ''
                        if first is None and (text or thought):
                            first = time.monotonic() - start
                            event(event='first_token', case=name, ttft=first)
                        answer += text
                        reasoning += thought
                        terminal = choice.get('finish_reason') or terminal
                    if sampler.safety_event.is_set():
                        raise RuntimeError('resource_safety_stop: ' + str(sampler.reason))
            finally:
                if stream is not None:
                    stream.close()
                if response is not None:
                    response.close()
                resources = sampler.stop()
                power.stop()
            if not terminal or not usage.get('prompt_tokens') or not usage.get('completion_tokens'):
                raise RuntimeError('missing real terminal or actual usage')
            if '</think>' in answer:
                thought_prefix, answer = answer.rsplit('</think>', 1)
                reasoning += thought_prefix
            write('raw/' + name + '.response.json', {'answer': answer, 'reasoning': reasoning,
                'usage': usage, 'finish_reason': terminal, 'ttft_seconds': first,
                'wall_seconds': time.monotonic() - start, 'resources': resources})
            (raw / (name + '.answer.txt')).write_text(answer)
            if args.server_log.exists():
                with args.server_log.open('rb') as f:
                    f.seek(log_offset)
                    (raw / (name + '.server.log')).write_bytes(f.read())
            assessment = {'passed': terminal == 'stop' and answer.strip() == expected} if expected else score(name, answer)
            assessment['runtime_terminal_valid'] = terminal == 'stop'
            assessment['passed'] = assessment['passed'] and terminal == 'stop'
            event(event='case_end', case=name, finish_reason=terminal, usage=usage, score=assessment,
                  transport='video_as_timestamped_frames' if name == CASES[1] else 'image_url')
            return terminal == 'stop' and assessment['passed'], assessment
        from PIL import Image
        gates = []
        for color in ('red', 'blue'):
            path = raw / (color + '.png')
            Image.new('RGB', (112, 112), color).save(path)
            gates.append(path)
        ok, _ = request('image_gate', [image_part(gates[0])], '只返回图片的英文颜色名称，小写一个单词。', 'red')
        if not ok:
            raise RuntimeError('real image sanity failed; formal cases not started')
        sequence = [{'index': i, 'timestamp_seconds': i, 'path': str(path)} for i, path in enumerate(gates)]
        ok, _ = request('temporal_frame_gate', temporal_content(sequence),
                        '按时间顺序只返回两个英文颜色名称，逗号连接，无其他文字。', 'red,blue')
        if not ok:
            raise RuntimeError('two-frame temporal sanity failed; formal cases not started')
        scores = {}
        for name in CASES:
            if not admitted():
                update(status='paused_schedule')
                return 0
            content = temporal_content(frames) if name == CASES[1] else [image_part(MANIFEST.parent / 'media' / cases[name]['files'][0])]
            _, scores[name] = request(name, content, PROMPTS[name])
            state['completed'].append(name)
            write('raw/' + name + '.score.json', scores[name])
        write('scorecard.json', {'cases': scores, 'passed': sum(s['passed'] for s in scores.values()),
                              'total': 2, 'native_video_gate': 'NOT_RUN'})
        update(status='complete' if all(s['passed'] for s in scores.values()) else 'complete_with_output_failures')
        return 0
    except BaseException as error:
        event(event='run_error', error=f'{type(error).__name__}: {error}')
        update(status='failed', error=f'{type(error).__name__}: {error}')
        raise
    finally:
        update(worker_finished=True)


if __name__ == '__main__':
    raise SystemExit(main())
