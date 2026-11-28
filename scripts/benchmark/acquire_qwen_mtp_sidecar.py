#!/usr/bin/env python3
"""Acquire only the pinned MTP sidecar; never modify Q8 weights/config."""
import hashlib
import json
import os
import shutil
import struct
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPO = 'mlx-community/Qwen3.8-27B-OptiQ-4bit'
REVISION = 'a97e1450285cb818b0572a3515f0fc59b8cd7228'
MODEL_HF_ROOT = Path(os.environ.get('MODEL_HF_ROOT', str(Path.home() / '.cache' / 'huggingface')))
CACHE = Path(os.environ.get('MODEL_HF_CACHE', str(MODEL_HF_ROOT / 'hub')))
Q8 = Path(os.environ.get('QWEN38_Q8_MODEL_PATH', str(MODEL_HF_ROOT / 'mlx-community/Qwen3.8-27B-8bit')))
EVIDENCE = ROOT / 'runs/qwen-q8-mtp-acquisition-20261001'


def main():
    EVIDENCE.mkdir(exist_ok=True)
    def save(data):
        data['updated_at'] = datetime.now(timezone.utc).isoformat()
        temp = EVIDENCE / 'state.json.tmp'
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        temp.replace(EVIDENCE / 'state.json')
    state = {'status': 'downloading', 'repo': REPO, 'revision': REVISION,
             'files': ['optiq/mtp.safetensors', 'config.json', 'README.md'],
             'q8_main_weights_modified': False, 'runtime_verified': False}
    save(state)
    try:
        if shutil.disk_usage(CACHE).free < 1024 ** 3:
            raise RuntimeError('less than 1 GiB free for sidecar acquisition')
        with urllib.request.urlopen(f'https://huggingface.co/api/models/{REPO}/revision/{REVISION}?blobs=true') as response:
            metadata = json.load(response)
        target = next(item for item in metadata['siblings'] if item['rfilename'] == 'optiq/mtp.safetensors')
        snapshot = subprocess.check_output([str(ROOT / '.venv/bin/hf'), 'download', REPO,
            *state['files'], '--revision', REVISION, '--cache-dir', str(CACHE),
            '--max-workers', '2', '--quiet'], text=True).strip()
        sidecar = Path(snapshot) / 'optiq/mtp.safetensors'
        with sidecar.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        expected = target['lfs']['sha256']
        if sidecar.stat().st_size != target['size'] or digest != expected:
            raise RuntimeError('sidecar size/digest differs from pinned Hub metadata')
        with sidecar.open('rb') as stream:
            header_length = struct.unpack('<Q', stream.read(8))[0]
            if header_length > 16 * 1024 * 1024:
                raise RuntimeError('invalid safetensors header length')
            header = json.loads(stream.read(header_length))
        q8_config_bytes = (Q8 / 'config.json').read_bytes()
        q8 = json.loads(q8_config_bytes)['text_config']
        donor_config = json.loads((Path(snapshot) / 'config.json').read_text())
        donor = donor_config['text_config']
        fields = ['hidden_size', 'intermediate_size', 'num_attention_heads', 'num_key_value_heads',
                  'head_dim', 'vocab_size', 'mtp_num_hidden_layers', 'rms_norm_eps', 'rope_parameters']
        def canonical(key, value):
            if key == 'rope_parameters':
                value = dict(value)
                if 'type' in value and 'rope_type' not in value:
                    value['rope_type'] = value.pop('type')
            return value
        matching = {key: canonical(key, q8[key]) == canonical(key, donor[key]) for key in fields}
        state['architecture_fields_match'] = matching
        state['rope_schema_alias'] = {'q8': q8['rope_parameters'], 'donor': donor['rope_parameters']}
        if not all(matching.values()):
            raise RuntimeError('donor/Q8 architecture mismatch')
        tensors = {key: value for key, value in header.items() if key != '__metadata__'}
        if not tensors or not any('mtp' in key for key in tensors):
            raise RuntimeError('downloaded file is not an MTP tensor pack')
        state.update(status='downloaded_and_checksum_verified_not_runtime_tested',
                     sidecar_path=str(sidecar), sha256=digest, size_bytes=sidecar.stat().st_size,
                     tensor_count=len(tensors), tensor_manifest=tensors,
                     sidecar_metadata=header.get('__metadata__', {}),
                     mtp_loader_config={key: donor_config.get(key) for key in (
                         'mtp_policy', 'mtplx_mtp_quantization', 'mtp_num_hidden_layers')},
                     architecture_fields_match=matching,
                     q8_config_sha256=hashlib.sha256(q8_config_bytes).hexdigest(),
                     pending=['strict runtime shape/loading test', 'actual draft attempts and OFF/ON answer sanity',
                              'exact source base revision not recorded by Q8 publisher'])
        save(state)
        print(json.dumps({key: state[key] for key in ('status', 'sidecar_path', 'sha256', 'size_bytes', 'tensor_count')}, indent=2))
    except Exception as exc:
        state.update(status='needs_attention', error=f'{type(exc).__name__}: {exc}')
        save(state)
        raise


if __name__ == '__main__':
    main()
