#!/usr/bin/env python3
"""Resume the approved pinned Q4 artifact and verify every upstream LFS hash."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from huggingface_hub import HfApi, snapshot_download

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

try:
    from scripts.benchmark.benchmark_io import append_jsonl, atomic_write_json
except ImportError:
    from benchmark_io import append_jsonl, atomic_write_json

DEFAULT_IO_TIMEOUT = 600.0

REPO = 'mlx-community/Qwen3.8-27B-OptiQ-4bit'
REVISION = 'a97e1450285cb818b0572a3515f0fc59b8cd7228'
MODEL_HF_ROOT = Path(os.environ.get('MODEL_HF_ROOT', str(Path.home() / '.cache' / 'huggingface')))
CACHE = os.environ.get('MODEL_HF_CACHE', str(MODEL_HF_ROOT / 'hub'))
ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    args = parser.parse_args()
    if Path(args.run_id).name != args.run_id:
        parser.error('invalid run-id')
    run = ROOT / 'runs' / args.run_id
    run.mkdir(exist_ok=True)
    def save(value):
        value['pid'] = os.getpid()
        atomic_write_json(run / 'state.json', value)
    def event(value):
        append_jsonl(run / 'results.jsonl', value)
    try:
        info = HfApi().model_info(REPO, revision=REVISION, files_metadata=True)
        if info.sha != REVISION:
            raise RuntimeError('revision mismatch')
        files = [s for s in info.siblings if s.rfilename != '.gitattributes']
        manifest = [{'file': s.rfilename, 'bytes': s.size,
                     'sha256': s.lfs.sha256 if s.lfs else None} for s in files]
        snapshot = {'repo': REPO, 'revision': REVISION, 'files': manifest,
                    'cache_dir': CACHE, 'quantization': 'OptiQ mixed 4/8-bit'}
        config = run / 'config.snapshot.json'
        if config.exists() and json.loads(config.read_text()) != snapshot:
            raise RuntimeError('immutable source manifest changed')
        if not config.exists():
            atomic_write_json(config, snapshot)
        for attempt in range(1, 4):
            event({'event': 'download_attempt', 'attempt': attempt,
                   'transport': 'HTTP' if os.environ.get('HF_HUB_DISABLE_XET') == '1' else 'Xet'})
            save({'status': 'downloading', 'attempt': attempt, 'total_bytes': sum(s.size for s in files)})
            try:
                path = Path(snapshot_download(REPO, revision=REVISION, cache_dir=CACHE,
                    allow_patterns=[s.rfilename for s in files], max_workers=2))
                break
            except Exception as error:
                event({'event': 'download_error', 'attempt': attempt, 'error': str(error)})
                if attempt == 3:
                    raise
                time.sleep(10 * attempt)
        verified = []
        for item in manifest:
            save({'status': 'verifying', 'current_file': item['file'], 'model_path': str(path),
                  'verified': verified})
            artifact = path / item['file']
            if artifact.stat().st_size != item['bytes']:
                raise RuntimeError('size mismatch: ' + item['file'])
            if item['sha256']:
                digest = hashlib.sha256()
                with artifact.open('rb') as handle:
                    for block in iter(lambda: handle.read(8 * 1024 * 1024), b''):
                        digest.update(block)
                if digest.hexdigest() != item['sha256']:
                    raise RuntimeError('hash mismatch: ' + item['file'])
            verified.append(item['file'])
            event({'event': 'artifact_verified', **item})
        index = json.loads((path / 'model.safetensors.index.json').read_text())
        if not set(index['weight_map'].values()).issubset(set(verified)):
            raise RuntimeError('weight index references missing shard')
        save({'status': 'artifacts_verified', 'model_path': str(path), 'revision': REVISION,
              'verified': verified, 'runtime_sanity': 'NOT_RUN'})
        print('ARTIFACTS_VERIFIED ' + str(path), flush=True)
    except BaseException as error:
        save({'status': 'failed', 'error': repr(error)})
        event({'event': 'acquisition_failure', 'error': repr(error)})
        raise


if __name__ == '__main__':
    main()
