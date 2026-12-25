"""Shared, model-free checks and failure policy for benchmark runtimes."""
import json
import hashlib
import subprocess
import threading
import time
from pathlib import Path

try:
    from benchmark_io import append_jsonl
except ImportError:
    from scripts.benchmark.benchmark_io import append_jsonl

BUDGET_KEYS = ('MLX_VLM_THINKING_BUDGET', 'MLX_THINKING_BUDGET',
               'BONSAI_THINKING_BUDGET', 'THINKING_BUDGET')


def validate_image_runtime_gate(run, model_path, source_dir, minimum_deep=80000, integrity_run=None):
    """Require completed real-image evidence for exactly these runtime patches."""
    run, source_dir = Path(run), Path(source_dir)
    state = json.loads((run / 'state.json').read_text())
    config = json.loads((run / 'config.snapshot.json').read_text())
    stopped = json.loads((run / 'server-stopped.json').read_text())
    if state.get('status') != 'complete' or not stopped.get('stopped'):
        raise RuntimeError('image runtime validation is incomplete or still owns the model')
    command = config['command']
    if '--model' not in command:
        raise RuntimeError('image validation command missing --model')
    model_idx = command.index('--model') + 1
    if model_idx >= len(command) or command[model_idx] != str(model_path):
        raise RuntimeError('image validation model identity differs')
    if not config.get('verify_image_cache') or not config.get('deep_image') or config.get('skip_deep'):
        raise RuntimeError('image gate requires cache and deep image validation')
    for field, filename in [('image_patch_sha256', 'image_apc_hash_fix.py'),
                            ('prompt_patch_sha256', 'bonsai_prompt_alias.py'),
                            ('attention_patch_sha256', 'long_kv_vector_attention.py')]:
        expected = hashlib.sha256((source_dir / filename).read_bytes()).hexdigest()
        if config.get(field) != expected:
            raise RuntimeError('runtime patch changed since validation: ' + filename)
    cases = {row['case']: row for row in state['cases']}
    for name in ('image-cache-cold', 'image-cache-append', 'image-cache-changed',
                 'image-cache-changed-append', 'agent-failure-depth'):
        if name not in cases or cases[name].get('passed') is not True:
            raise RuntimeError('missing or failed runtime image gate: ' + name)
    depth_usage = cases['agent-failure-depth'].get('usage') or {}
    if depth_usage.get('prompt_tokens', 0) < minimum_deep:
        raise RuntimeError('image failure depth was not reached')
    for name in ('image-cache-append', 'image-cache-changed-append'):
        usage = cases[name].get('usage') or {}
        if (usage.get('prompt_tokens_details') or {}).get('cached_tokens', 0) <= 7000:
            raise RuntimeError('actual image APC hit missing')
    changed_usage = cases['image-cache-changed'].get('usage') or {}
    if (changed_usage.get('prompt_tokens_details') or {}).get('cached_tokens', 0) != 0:
        raise RuntimeError('changed image incorrectly reused the old image cache')
    integrity_run = Path(integrity_run) if integrity_run else run
    integrity_config = json.loads((integrity_run / 'config.snapshot.json').read_text())
    integrity_state = json.loads((integrity_run / 'state.json').read_text())
    integrity_stopped = json.loads((integrity_run / 'server-stopped.json').read_text())
    for key in ('command', 'image_patch_sha256', 'prompt_patch_sha256', 'attention_patch_sha256',
                'prefill_step_size', 'long_kv_vector_attention', 'metal_command_buffer_limits'):
        if integrity_config.get(key) != config.get(key):
            raise RuntimeError('cold/warm integrity validation uses a different runtime stage')
    if not integrity_config.get('verify_cold_image_append') or integrity_state.get('status') != 'complete' or not integrity_stopped.get('stopped'):
        raise RuntimeError('cold/warm image integrity validation missing')
    integrity_cases = {row['case']: row for row in integrity_state['cases']}
    warm, cold = (integrity_cases.get(name, {}) for name in ('image-cache-append', 'image-cache-append-cold'))
    if not warm.get('passed') or not cold.get('passed') or warm['answer'].strip() != cold['answer'].strip():
        raise RuntimeError('cold/warm image final answers differ or are unverified')
    cold_usage = cold.get('usage') or {}
    warm_usage = warm.get('usage') or {}
    if (cold_usage.get('prompt_tokens_details') or {}).get('cached_tokens', 0) != 0:
        raise RuntimeError('cold integrity request was not actually uncached')
    if (warm_usage.get('prompt_tokens_details') or {}).get('cached_tokens', 0) <= 7000:
        raise RuntimeError('warm integrity request lacked actual prefix reuse')
    warm_request = json.loads((integrity_run / 'image-cache-append.request.json').read_text())
    cold_request = json.loads((integrity_run / 'image-cache-append-cold.request.json').read_text())
    if warm_request != cold_request:
        raise RuntimeError('cold/warm integrity request payloads differ')
    return {'passed': True, 'validation_run': str(run), 'minimum_deep': minimum_deep,
            'integrity_run': str(integrity_run), 'same_payload_final_answer_equal': True,
            'same_image_hit': True, 'changed_image_invalidates': True, 'patch_identity_matches': True,
            'runtime_settings': {key: config.get(key) for key in ('prefill_step_size', 'long_kv_vector_attention', 'metal_command_buffer_limits')}}


def check_environment(common, env, model_path, vector=False, ops=None, mb=None, image_apc=False):
    if not model_path:
        raise RuntimeError('exact local model path is not prepared; launch refused')
    errors = []
    required = {'APC_ENABLED': '1', 'APC_TEXT_EMBED_HASH_FIX': '1',
                'MLX_VLM_TOKEN_QUEUE_TIMEOUT': '0',
                'MLX_UPSTREAM_MODEL': str(model_path),
                'MLX_MAX_OUTPUT_TOKENS': str(common['context_tokens']),
                'CLAUDE_CODE_MAX_OUTPUT_TOKENS': str(common['context_tokens']),
                'MLX_REASONING_EFFORT': common['reasoning_effort']}
    for key, value in common['sampler'].items():
        required['MLX_' + key.upper()] = str(value)
    for key, expected in required.items():
        if env.get(key) != expected:
            errors.append(f'{key} differs from prepared settings')
    for key in BUDGET_KEYS:
        if key in env:
            errors.append(f'unexpected thinking budget: {key}')
    for key, expected in [('LONG_KV_VECTOR_ATTENTION', '1' if vector else None),
                          ('APC_IMAGE_EMBED_HASH_FIX', '1' if image_apc else None),
                          ('MLX_MAX_OPS_PER_BUFFER', str(ops) if ops is not None else None),
                          ('MLX_MAX_MB_PER_BUFFER', str(mb) if mb is not None else None)]:
        if env.get(key) != expected:
            errors.append(f'{key} differs from explicitly selected runtime stage')
    if errors:
        raise RuntimeError('; '.join(errors))
    return {'passed': True, 'checks': list(required), 'thinking_budget_absent': True,
            'token_wait_timeout_disabled': True, 'runtime_stage_explicit': True}


def failure_policy(message, attempts=0):
    if 'Impacting Interactivity' in message:
        return {'kind': 'metal_interactivity', 'action': 'diagnose_attention_kernel', 'retry': False}
    if 'Timed out waiting' in message or 'QueueEmpty' in message:
        return {'kind': 'token_wait_timeout', 'action': 'audit_effective_timeout', 'retry': False}
    if any(term in message.lower() for term in ('out of memory', 'allocation failed')):
        return {'kind': 'allocation_failure', 'action': 'inspect_memory_and_residency', 'retry': False}
    if any(term in message.lower() for term in ('connection reset', 'connection refused', 'remote end closed', 'broken pipe')):
        return {'kind': 'connection_failure', 'action': 'verify_service_then_continue_checkpoint' if attempts < 2 else 'escalate_diagnosis',
                'retry': attempts < 2}
    return {'kind': 'runtime_failure', 'action': 'diagnose_before_retry', 'retry': False}


class IncidentMonitor:
    """Deduplicated log alerts; does not cancel requests or mistake logs for scores."""
    def __init__(self, run):
        self.run = Path(run)
        self.seen = set()
        self.events = self.run / 'runtime-alerts.jsonl'
        self._line_offset = 0
        self._byte_offset = 0
        self._tail_lines = []
        if self.events.exists():
            for line in self.events.read_text().splitlines():
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                    source_line = record.get('source_line') if isinstance(record, dict) else None
                    if isinstance(source_line, int):
                        self.seen.add(source_line)
                except json.JSONDecodeError:
                    continue

    def poll(self):
        log = self.run / 'server.log'
        if not log.exists():
            return []
        size = log.stat().st_size
        if size < self._byte_offset:
            self._byte_offset = 0
            self._line_offset = 0
            self._tail_lines = []
        if size == self._byte_offset:
            return []
        with log.open('rb') as handle:
            handle.seek(self._byte_offset)
            chunk = handle.read()
            self._byte_offset = handle.tell()
        new_lines = chunk.decode('utf-8', errors='replace').splitlines()
        if not new_lines:
            return []
        window = self._tail_lines + new_lines
        base_line_number = self._line_offset + 1
        found = []
        for idx, line in enumerate(new_lines):
            number = base_line_number + idx
            is_traceback = line.startswith('Traceback (most recent call last):')
            is_worker_exception = line.startswith('Exception in thread ')
            if not ('Request failed:' in line or is_traceback or is_worker_exception) or number in self.seen:
                continue
            # GPU worker exceptions may never reach the Request failed logger.
            # Use the traceback window for classification without changing raw logs.
            win_start = len(self._tail_lines) + idx
            detail = '\n'.join(window[win_start:win_start + 31]) if is_traceback or is_worker_exception else line
            event = {'detected_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                     'source_log': 'server.log', 'source_line': number, **failure_policy(detail),
                     'scope': 'runtime incident, not model quality result'}
            append_jsonl(self.events, event)
            self.seen.add(number)
            found.append(event)
            now_mono = time.monotonic()
            last_notify = getattr(self, '_last_notify_mono', 0.0)
            if now_mono - last_notify >= 30.0:
                self._last_notify_mono = now_mono
                def _send_notification(msg: str, target_event: dict = event) -> None:
                    try:
                        result = subprocess.run(['osascript', '-e',
                            'on run argv\n display notification (item 1 of argv) with title "本地模型运行故障"\nend run',
                            msg],
                            capture_output=True, timeout=5)
                        target_event['local_notification_command_ok'] = result.returncode == 0
                    except (OSError, subprocess.TimeoutExpired):
                        pass
                threading.Thread(
                    target=_send_notification,
                    args=(event['kind'] + '：证据已保存，自动检查将处理。',),
                    daemon=True,
                ).start()
        self._line_offset += len(new_lines)
        self._tail_lines = window[-31:]
        return found
