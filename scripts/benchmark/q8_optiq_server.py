#!/usr/bin/env python3
"""Q8 trunk + explicitly approved Q4 MTP head, strict single-model HTTP entry."""
import argparse
import hashlib
import importlib.metadata
import inspect
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
MODEL_HF_ROOT = Path(os.environ.get('MODEL_HF_ROOT', str(Path.home() / '.cache' / 'huggingface')))
APPROVED_BASE = Path(os.environ.get('QWEN38_Q8_MODEL_PATH', str(MODEL_HF_ROOT / 'mlx-community/Qwen3.8-27B-8bit')))
APPROVED_DONOR = Path(os.environ.get(
    'QWEN38_MTP_DONOR_PATH',
    str(MODEL_HF_ROOT / 'hub/models--mlx-community--Qwen3.8-27B-OptiQ-4bit/snapshots/a97e1450285cb818b0572a3515f0fc59b8cd7228/optiq/mtp.safetensors'),
))
DONOR_SHA256 = 'e3054bcb1b6fa35f482f6cca7cb3032ba9aa31a3cfb4d1e358d5ebb20b78d0f8'
DONOR_BYTES = 314300461
ARCH_KEYS = ('hidden_size', 'intermediate_size', 'num_hidden_layers', 'num_attention_heads',
             'num_key_value_heads', 'head_dim', 'linear_key_head_dim', 'linear_value_head_dim',
             'linear_num_key_heads', 'linear_num_value_heads', 'full_attention_interval',
             'mtp_num_hidden_layers', 'vocab_size')
CONTRACT = {'mtp_prequantized': True, 'mtp_quant_bits': 4, 'mtp_quant_group_size': 64,
            'mtp_quant_mode': 'affine', 'mtp_quant_policy': 'cyankiwi'}


def _is_within_root(target: Path, root: Path) -> bool:
    resolved_target = target.resolve()
    resolved_root = root.resolve()
    return resolved_target == resolved_root or resolved_root in resolved_target.parents


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def prepare_reference(reference):
    """Link approved weights read-only; never mutate Q8 config or sidecars."""
    base, donor = APPROVED_BASE, APPROVED_DONOR
    base_config = json.loads((base / 'config.json').read_text())
    donor_config = json.loads((donor.parent.parent / 'config.json').read_text())
    b, d = base_config.get('text_config', base_config), donor_config.get('text_config', donor_config)
    for key in ARCH_KEYS:
        if b.get(key) != d.get(key):
            raise RuntimeError('Q8/donor architecture mismatch: ' + key)
    if not _is_within_root(donor, MODEL_HF_ROOT) and donor.resolve() != APPROVED_DONOR.resolve():
        raise RuntimeError('approved donor outside MODEL_HF_ROOT')
    donor_stat = donor.stat()
    if donor_stat.st_size != DONOR_BYTES:
        raise RuntimeError('approved donor size mismatch')
    weights = sorted(base.glob('model*.safetensors'))
    if not weights:
        raise RuntimeError('Q8 base weights missing')
    evidence_path = reference.parent / 'q8-http-model-reference.json'
    sources = {source.name: source for source in base.iterdir() if source.name != 'optiq'}
    if reference.exists():
        # A clean schedule resume may reuse this exact immutable reference;
        # never repair or overwrite altered reference evidence in place.
        if reference.is_symlink() or not reference.is_dir():
            raise RuntimeError('existing Q8 reference must be an actual directory')
        if {p.name for p in reference.iterdir()} != set(sources) | {'optiq'}:
            raise RuntimeError('existing Q8 reference has unexpected or missing entries')
        for name, source in sources.items():
            linked = reference / name
            if not linked.is_symlink() or not _is_within_root(linked, base) or linked.resolve() != source.resolve():
                raise RuntimeError('existing Q8 reference link changed: ' + name)
        sidecar_dir = reference / 'optiq'
        if sidecar_dir.is_symlink() or not sidecar_dir.is_dir() or {p.name for p in sidecar_dir.iterdir()} != {'mtp.safetensors'}:
            raise RuntimeError('existing Q8 reference has unexpected donor/config sidecars')
        head = sidecar_dir / 'mtp.safetensors'
        if not head.is_symlink() or head.resolve() != donor.resolve():
            raise RuntimeError('existing Q8 donor reference changed')
        if not evidence_path.is_file():
            raise RuntimeError('existing Q8 reference evidence missing')
        existing_evidence = json.loads(evidence_path.read_text())
        if existing_evidence.get('base_config_sha256') != sha256(base / 'config.json'):
            raise RuntimeError('existing Q8 reference evidence identities changed')
        if existing_evidence.get('donor_sha256') != DONOR_SHA256 or existing_evidence.get('donor_bytes') != DONOR_BYTES:
            raise RuntimeError('existing Q8 reference evidence identities changed')
        if existing_evidence.get('base_source') != str(base) or existing_evidence.get('donor_source') != str(donor):
            raise RuntimeError('existing Q8 reference source paths changed')
        return existing_evidence
    donor_digest = sha256(donor)
    if donor_digest != DONOR_SHA256:
        raise RuntimeError('approved donor SHA256 mismatch')
    identities = {p.name: {'bytes': p.stat().st_size, 'sha256': sha256(p)} for p in weights}
    evidence = {'base_source': str(base), 'base_config_sha256': sha256(base / 'config.json'),
        'base_weights': identities, 'donor_source': str(donor), 'donor_sha256': DONOR_SHA256,
        'donor_bytes': DONOR_BYTES, 'explicit_contract': CONTRACT,
        'policy': 'unchanged Q8 base weights/config symlinks; only approved MTP donor added',
        'vision_policy': 'no vision sidecar injected; this entry does not assert image/video readiness'}
    if evidence_path.exists():
        raise RuntimeError('existing Q8 reference evidence without reference directory')
    reference.mkdir(exist_ok=False)
    for name, source in sources.items():
        (reference / name).symlink_to(source)
    (reference / 'optiq').mkdir()
    (reference / 'optiq/mtp.safetensors').symlink_to(donor)
    with evidence_path.open('x') as f:
        json.dump(evidence, f, ensure_ascii=False, indent=2)
    return evidence


def install_explicit_contract(engine_module, runtime_module, contract_class, reference,
                              *, version=None):
    """Preserve single-copy from_loaded; prohibit catch-and-serve-AR fallback."""
    if (version or importlib.metadata.version('mlx-optiq')) != '0.5.19':
        raise RuntimeError('Q8 HTTP MTP contract requires reviewed OptiQ 0.5.19')
    if getattr(engine_module._attach_runtime, '_q8_explicit_contract', False):
        if engine_module._attach_runtime._reference != str(reference.resolve()):
            raise RuntimeError('one Q8 model reference per server process')
        return
    attach_signature = tuple(inspect.signature(engine_module._attach_runtime).parameters)
    if attach_signature != ('model', 'tokenizer', 'model_path'):
        raise RuntimeError('unreviewed OptiQ _attach_runtime signature')
    if 'contract' not in inspect.signature(runtime_module.attach).parameters:
        raise RuntimeError('runtime attach has no explicit contract support')
    original_attach = engine_module._attach_runtime
    original_load = runtime_module.load
    allowed = str(reference.resolve())
    base = str(APPROVED_BASE.resolve())
    def check(path):
        if str(Path(path).resolve()) not in (allowed, base):
            raise RuntimeError('unexpected model path; refusing silent switch')
    def strict_attach(model, tokenizer, model_path):
        check(model_path)
        # Keep the public served model ID exact, while resolving only its head
        # through the read-only reference. The loaded Q8 trunk is reused.
        rt = runtime_module.attach(model, tokenizer, allowed, mtp=True,
                                   contract=contract_class(**CONTRACT))
        if not rt.mtp_enabled:
            raise RuntimeError('Q8 HTTP MTP head was not attached')
        print('[benchmark] q8_http_mtp_contract=' + json.dumps(CONTRACT), flush=True)
        return rt
    strict_attach._q8_explicit_contract = True
    strict_attach._reference = allowed
    def strict_load(model_path, *, mtp=True, contract=None, **kwargs):
        check(model_path)
        if mtp is not True:
            raise RuntimeError('Q8 MTP ON server refuses AR fallback')
        if contract is not None and any(getattr(contract, k) != v for k, v in CONTRACT.items()):
            raise RuntimeError('unexpected Q8 donor contract')
        rt = original_load(allowed, mtp=True, contract=contract_class(**CONTRACT), **kwargs)
        if not rt.mtp_enabled:
            raise RuntimeError('Q8 HTTP MTP head was not loaded')
        return rt
    try:
        engine_module._attach_runtime = strict_attach
        runtime_module.load = strict_load
    except (AttributeError, TypeError, ValueError):
        engine_module._attach_runtime = original_attach
        runtime_module.load = original_load
        raise


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--reference-dir', type=Path, required=True)
    parser.add_argument('--prepare-only', action='store_true')
    args, cli_args = parser.parse_known_args()
    if not args.prepare_only:
        if not cli_args or cli_args[0] != 'serve' or '--mtp' not in cli_args:
            raise RuntimeError('this server entry requires serve --mtp')
        if '--model' not in cli_args:
            raise RuntimeError('explicit approved Q8 --model required')
        model_index = cli_args.index('--model') + 1
        if model_index >= len(cli_args) or Path(cli_args[model_index]).resolve() != APPROVED_BASE.resolve():
            raise RuntimeError('only the exact approved Q8 trunk is allowed')
    prepare_reference(args.reference_dir)
    if args.prepare_only:
        print(args.reference_dir)
        return
    from optiq.runtime import engine
    from optiq.runtime.mtp import runtime
    from optiq.runtime.mtp.mtp_patch import MTPContract
    install_explicit_contract(engine, runtime, MTPContract, args.reference_dir)
    # Do not replace --model: /v1/models and exact-ID agent gates must continue
    # to report the approved Q8 base path, never a per-run reference alias.
    sys.argv = [sys.argv[0]] + cli_args
    # Reuse the corrected single-KV-trim, sampling, Prefill256 and state adapters.
    from q4_optiq_server import main as serve
    serve()


if __name__ == '__main__':
    main()
