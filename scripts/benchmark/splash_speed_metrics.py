"""Passive, model-free Splash telemetry adapter for the Agent speed collector.

Only loopback /status and existing crouter logs are read. No inference request,
model lifecycle operation, credential lookup, or request-body capture occurs.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import platform
import re
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

VERSION = 'splash-observed-v1'
MAX_LOG_BYTES = 64 * 1024 * 1024
IDENTIFIER = re.compile(r'^[A-Za-z0-9._:/-]{1,120}$')
INSTANCE = re.compile(r'^[A-Za-z0-9_-]{1,128}$')
STAMP = re.compile(r'^(\d{2}:\d{2}:\d{2})\s+(.*)$')
EVENT = re.compile(r'^(Started|Done|Cancelled|Error)\s*·\s*request\s+(\d+)\b(.*)$')
TTFT = re.compile(r'^TTFT of request (\d+):\s*([\d.]+)\s*ms:\s*(.*)$')
PART = re.compile(r'(own prefill|claim wait|decode|other prefill|unit wait|rest)\s+([\d.]+)')
STATUS_FIELDS = {
    'metrics': ('prefill_input_tokens', 'prefill_wall_ms', 'prefill_tokens_per_second',
                'decode_output_tokens', 'decode_wall_ms', 'decode_cycle_ms',
                'decode_tokens_per_second', 'drafted_tokens', 'accepted_draft_tokens',
                'draft_acceptance_rate', 'capacity_failures', 'metal_failures'),
    'requests': ('submitted', 'completed', 'cancelled', 'timed_out', 'failed'),
    'memory_actual': ('allocated_bytes', 'current_bytes', 'peak_bytes'),
    'cache': ('hits', 'cold_misses', 'reused_tokens', 'prompt_tokens',
              'reused_disk_tokens', 'token_hit_rate'),
}


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _utc_now():
    return datetime.now().astimezone().isoformat()


def _atomic(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    temporary.replace(path)


def _append(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(value, ensure_ascii=False, sort_keys=True) + '\n')


def _csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = list(dict.fromkeys(key for row in rows for key in row)) or ['status']
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else value
                             for key, value in row.items()})
    temporary.replace(path)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_loopback_status(port):
    if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
        raise ValueError('invalid loopback port')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    with opener.open(f'http://127.0.0.1:{port}/status', timeout=2) as response:
        body = response.read(4 * 1024 * 1024 + 1)
    if len(body) > 4 * 1024 * 1024:
        raise ValueError('oversized status response')
    return json.loads(body)


def status_sample(status):
    """Explicit allowlist: never persist arbitrary strings, prompts or paths."""
    result = {'ready': status.get('ready') is True}
    for key in ('maximum_context_tokens', 'active_requests'):
        if key == 'maximum_context_tokens' and _number(status.get(key)):
            result[key] = status[key]
    for section, fields in STATUS_FIELDS.items():
        source = status.get(section, {})
        if isinstance(source, dict):
            result[section] = {key: source[key] for key in fields if _number(source.get(key))}
    for key, choices in [('thermal_state', {'nominal', 'fair', 'serious', 'critical', 'unknown'}),
                         ('memory_pressure', {'normal', 'warning', 'critical', 'unknown'})]:
        result[key] = status.get(key) if status.get(key) in choices else 'unknown'
    result['active_requests'] = []
    for request in status.get('active_requests', []):
        if not isinstance(request, dict) or not _number(request.get('id')):
            continue
        row = {key: request[key] for key in ('id', 'prompt_tokens', 'prompt_processed',
                                            'generated_tokens', 'max_new_tokens', 'age_ms')
               if _number(request.get(key))}
        if request.get('phase') in {'queued', 'prefill', 'decode', 'suspended', 'restoring'}:
            row['phase'] = request['phase']
        result['active_requests'].append(row)
    return result


def _command(pid):
    return subprocess.check_output(['ps', '-ww', '-p', str(pid), '-o', 'command='],
                                   text=True, stderr=subprocess.DEVNULL, timeout=2)


def source_identity(record, command_reader=None):
    """Read Splash's existing content manifest; do not hash multi-GB weights."""
    unavailable = {'model_sha256': None, 'source_identity_available': False}
    try:
        command = (command_reader or _command)(record['process']['pid'])
        match = re.search(r'(?:^|\s)-m server\.server (.+?/\.resolved/[a-f0-9]{64})(?=\s--model\s)', command)
        if not match or not Path(match[1]).is_absolute():
            return unavailable
        assembly = Path(match[1])
        metadata = json.loads((assembly / 'model.json').read_text())
        if Path(metadata['model']).resolve() != Path(record['target']).resolve():
            return unavailable
        files = []
        for name, item in sorted(metadata.get('files', {}).items()):
            component = Path(name)
            digest = item.get('digest', '') if isinstance(item, dict) else ''
            if component.is_absolute() or '..' in component.parts or not re.fullmatch(r'[A-Fa-f0-9]{40}|[A-Fa-f0-9]{64}', digest):
                continue
            files.append({'component': name, 'digest': digest,
                          'digest_scheme': 'sha256' if len(digest) == 64 else 'git_blob_sha1',
                          'bytes': item.get('bytes') if _number(item.get('bytes')) else None})
        encoded = json.dumps(files, sort_keys=True, separators=(',', ':')).encode()
        target = [item for item in files if item['component'].startswith('target/') and item['component'].lower().endswith('.gguf')]
        return {'source_identity_available': True, 'assembly_id': assembly.name,
                'source_files': files, 'source_manifest_sha256': hashlib.sha256(encoded).hexdigest(),
                'model_sha256': target[0]['digest'] if len(target) == 1 and len(target[0]['digest']) == 64 else None,
                'model_digest_kind': 'single_gguf_sha256' if len(target) == 1 else 'component_manifest',
                'target_format': metadata.get('target_format') if metadata.get('target_format') in {'gguf', 'safetensors'} else None,
                'vision_format': metadata.get('vision_format') if metadata.get('vision_format') in {'gguf', 'safetensors'} else None}
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        return unavailable


def parse_metric_line(line):
    """Parse only metrics, dropping arbitrary tool signatures/error messages."""
    stamp = STAMP.match(line.strip())
    if not stamp:
        return None
    clock, text = stamp.groups()
    detail = TTFT.match(text)
    if detail:
        parts = {name.replace(' ', '_') + '_ms': float(value) for name, value in PART.findall(detail[3])}
        return {'clock': clock, 'event': 'ttft', 'request_id': detail[1],
                'native_start_to_first_token_ms': float(detail[2]), 'parts': parts}
    match = EVENT.match(text)
    if not match:
        return None
    kind, request_id, rest = match.groups()
    event = {'clock': clock, 'event': kind.lower(), 'request_id': request_id}
    for label, key in [('input', 'prompt_tokens'), ('cached', 'cached_tokens'),
                       ('deduplicated', 'deduplicated_tokens'), ('output', 'output_tokens'), ('tools', 'tool_calls')]:
        found = re.search(r'(?:^|\s|·)' + label + r'\s+([\d,]+)', rest)
        if found:
            event[key] = int(found[1].replace(',', ''))
    found = re.search(r'\bTTFT\s+([\d.]+)s\b', rest)
    if found:
        event['server_ttft_seconds'] = float(found[1])
    found = re.search(r'([\d.]+)\s+tok/s\b', rest)
    if found:
        event['decode_tok_s'] = float(found[1])
    found = re.search(r'([\d.]+)\s+tok/cycle\b', rest)
    if found:
        event['reported_tokens_per_cycle'] = float(found[1])
    if kind == 'Started':
        found = re.search(r'\bthinking (on|off)\b', rest)
        event['thinking_enabled'] = None if not found else found[1] == 'on'
    if kind == 'Error':
        # The first enum after the ID, never engine wording/remedy/body text.
        found = re.match(r'\s*·\s*([a-z_][a-z0-9_]*)\b', rest)
        event['failure_kind'] = found[1] if found else 'runtime_request_failure'
    return event


class SplashCollector:
    def __init__(self, state_dir, run_dir, output_dir, resource_sampler=None,
                 timezone='Asia/Shanghai', fetch_status=None, clock=None,
                 runtime_version=None, hardware_snapshot=None, command_reader=None):
        self.state_dir, self.run_dir, self.output_dir = map(Path, (state_dir, run_dir, output_dir))
        self.zone = ZoneInfo(timezone)
        self.fetch_status = fetch_status or fetch_loopback_status
        self.clock = clock or time.monotonic
        self.resource_sampler = resource_sampler
        self.command_reader = command_reader
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        configuration = {'derivation': VERSION, 'provider': 'splash', 'workload': 'agent_observed',
                         'source_binding_sha256': hashlib.sha256(str(self.state_dir.resolve()).encode()).hexdigest(),
                         'timezone': timezone, 'runtime_version': runtime_version,
                         'hardware': hardware_snapshot or {'architecture': platform.machine(), 'os': platform.system()},
                         'read_only_observer': True, 'records_request_bodies': False}
        snapshot = self.run_dir / 'config.snapshot.json'
        if snapshot.exists():
            if json.loads(snapshot.read_text()) != configuration:
                raise ValueError('collector configuration differs; use a new run-id')
        else:
            _atomic(snapshot, configuration)
        self.config_sha256 = hashlib.sha256(snapshot.read_bytes()).hexdigest()
        self.checkpoint = self.run_dir / 'splash-observer-state.json'
        self.state = json.loads(self.checkpoint.read_text()) if self.checkpoint.exists() else {'instances': {}}
        self.instances = self.state['instances']
        # A monotonic sample from a previous observer lifetime cannot bound the
        # unobserved downtime, even when the machine has not rebooted.
        for instance in self.instances.values():
            instance['progress'] = {}
        # Journals are written before the checkpoint. Recover their durable IDs
        # independently so a crash in between cannot append a second copy.
        self.journal_ids = {}
        for journal in [self.run_dir / 'results.jsonl', *self.run_dir.glob('instances/*/results.jsonl')]:
            ids = set()
            if journal.exists():
                with journal.open(encoding='utf-8') as stream:
                    for line in stream:
                        try:
                            entry = json.loads(line)
                            ids.add(entry.get('event_id') or self._event_id(entry['instance_id'], entry))
                        except (ValueError, KeyError, TypeError):
                            continue
            self.journal_ids[journal] = ids
        self.run_status = 'running'

    @staticmethod
    def _event_id(instance_id, event):
        payload = {key: value for key, value in event.items() if key not in {
            'source_byte_offset', 'source_generation', 'instance_id', 'model',
            'derivation', 'config_sha256', 'workload', 'event_id'}}
        return hashlib.sha256(json.dumps([instance_id, payload], sort_keys=True).encode()).hexdigest()

    def _event(self, instance, event):
        digest = hashlib.sha256(json.dumps(event, sort_keys=True).encode()).hexdigest()
        if digest in instance['seen_events']:
            return
        instance['seen_events'].append(digest)
        event = dict(event, instance_id=instance['id'], model=instance['model'], derivation=VERSION,
                     config_sha256=self.config_sha256, workload='agent_observed')
        event['event_id'] = self._event_id(instance['id'], event)
        for journal in (self.run_dir / 'instances' / instance['id'] / 'results.jsonl', self.run_dir / 'results.jsonl'):
            ids = self.journal_ids.setdefault(journal, set())
            if event['event_id'] not in ids:
                _append(journal, event)
                ids.add(event['event_id'])
        self._reduce(instance, event)

    def _timestamp(self, instance, clock):
        anchor = datetime.fromtimestamp(instance['started_at'], self.zone)
        if instance.get('log_datetime'):
            previous = datetime.fromisoformat(instance['log_datetime'])
            date = previous.date()
            candidate = datetime.combine(date, datetime.strptime(clock, '%H:%M:%S').time(), self.zone)
            if candidate < previous - timedelta(hours=12):
                candidate += timedelta(days=1)
        else:
            candidates = [datetime.combine(anchor.date() + timedelta(days=offset), datetime.strptime(clock, '%H:%M:%S').time(), self.zone)
                          for offset in (-1, 0, 1)]
            candidate = min(candidates, key=lambda value: abs((value - anchor).total_seconds()))
        instance['log_datetime'] = candidate.isoformat()
        return candidate.isoformat()

    def _row(self, instance, request_id, new_occurrence=False):
        current = instance['current_requests'].get(request_id)
        if current is not None:
            row = instance['requests'][current]
            if not new_occurrence or row['status'] not in {'terminal_success', 'terminal_failure', 'cancelled'}:
                return row
        row = {'instance_id': instance['id'], 'model': instance['model'], 'native_model': instance['native_model'],
               'request_id': request_id, 'request_sequence': len(instance['requests']) + 1,
               'status': 'observed_partial', 'started_at': None, 'ended_at': None,
               'prompt_tokens': None, 'cached_tokens': None, 'uncached_prompt_tokens': None,
               'output_tokens': None, 'prefill_seconds': None, 'prefill_tok_s': None,
               'uncached_prefill_tok_s': None, 'server_ttft_seconds': None,
               'decode_seconds': None, 'decode_tok_s': None, 'request_seconds': None,
               'finish_reason': None, 'reasoning_tokens': None, 'text_output_tokens': None,
               'speed_eligible': False, 'reported_speed_eligible': False,
               'quality_verified': False, 'quality_score': None,
               'workload': 'agent_observed', 'derivation': VERSION,
               'model_sha256': instance['identity'].get('model_sha256'),
               'source_manifest_sha256': instance['identity'].get('source_manifest_sha256'),
               'config_sha256': self.config_sha256, 'suite_run': self.run_dir.name,
               'ttft_scope': 'frontend_reported_total_rounded',
               'decode_rate_scope': 'native_reported_stream_rate_excludes_first_emission',
               'timing_precision': 'console_seconds_1_ttft_0.1s_rate_0.1tok_s',
               'missing_metrics': ['exact_decode_seconds', 'exact_request_seconds', 'finish_reason',
                                   'reasoning_text_split', 'independent_quality_score', 'exact_prefill_token_count']}
        instance['current_requests'][request_id] = len(instance['requests'])
        instance['requests'].append(row)
        return row

    def _reduce(self, instance, event):
        row = self._row(instance, event['request_id'], event['event'] == 'started')
        for key in ('prompt_tokens', 'cached_tokens', 'output_tokens', 'decode_tok_s', 'tool_calls',
                    'thinking_enabled', 'deduplicated_tokens', 'reported_tokens_per_cycle'):
            if key in event:
                row[key] = event[key]
        if event['event'] == 'started':
            row.update(status='started', started_at=event['timestamp'], source_start_byte=event['source_byte_offset'])
        elif event['event'] == 'ttft':
            row['native_start_to_first_token_seconds'] = event['native_start_to_first_token_ms'] / 1000
            row['native_ttft_scope'] = 'native_admission_to_first_token_wall'
            row['native_ttft_parts_ms'] = event['parts']
            # This is reported native own-prefill wall time, not isolated GPU execution.
            if 'own_prefill_ms' in event['parts']:
                row['prefill_seconds'] = event['parts']['own_prefill_ms'] / 1000
                row['prefill_time_scope'] = 'native_reported_own_prefill_wall'
            if row['status'] not in {'terminal_success', 'terminal_failure', 'cancelled'}:
                row['status'] = 'first_token'
        else:
            if 'server_ttft_seconds' in event:
                row['server_ttft_seconds'] = event['server_ttft_seconds']
            terminal = {'done': 'terminal_success', 'cancelled': 'cancelled', 'error': 'terminal_failure'}
            row.update(status=terminal[event['event']], ended_at=event['timestamp'], source_end_byte=event['source_byte_offset'])
            if 'failure_kind' in event:
                row['failure_kind'] = event['failure_kind']
            row['reported_speed_eligible'] = bool(event['event'] == 'done' and row.get('output_tokens', 0) and row.get('decode_tok_s', 0))
            # Console output does not supply decode duration/first-emission count.
            # Keep the existing collector's duration-weighted eligibility contract.
            row['speed_eligible'] = False
        if row['prompt_tokens'] is not None and row['cached_tokens'] is not None:
            row['uncached_prompt_tokens'] = max(0, row['prompt_tokens'] - row['cached_tokens'])
            row['prefix_cache_state'] = 'reused' if row['cached_tokens'] else 'no_prefix_reuse'
        else:
            row['prefix_cache_state'] = 'unknown'

    def _read_log(self, instance, log):
        try:
            stat = log.stat()
        except OSError:
            instance['log_available'] = False
            return
        instance['log_available'] = True
        cursor = instance.get('cursor')
        inode = [stat.st_dev, stat.st_ino]
        reset = cursor is None or cursor['inode'] != inode or stat.st_size < cursor['offset']
        if reset:
            offset = max(0, stat.st_size - MAX_LOG_BYTES)
            with log.open('rb') as stream:
                stream.seek(offset)
                data = stream.read(MAX_LOG_BYTES)
            if offset:
                newline = data.find(b'\n')
                if newline < 0:
                    return
                offset += newline + 1
                data = data[newline + 1:]
            markers = []
            position = 0
            for line in data.splitlines(keepends=True):
                text = line.decode('utf-8', errors='replace').strip()
                if re.fullmatch(r'\d{2}:\d{2}:\d{2} Loading · ' + re.escape(instance['native_model']), text):
                    markers.append(position + len(line))
                position += len(line)
            # New attachment without an instance-start marker cannot safely backfill
            # recycled IDs; observe future appended lines only. A rotation during
            # this capture can be replayed safely via semantic event de-duplication.
            if markers:
                offset += markers[-1]
                instance.pop('log_datetime', None)
            elif cursor is None:
                offset = stat.st_size
                instance['backfill_available'] = False
            instance['cursor'] = {'inode': inode, 'offset': offset,
                                  'generation': 0 if cursor is None else cursor['generation'] + 1}
            cursor = instance['cursor']
        with log.open('rb') as stream:
            stream.seek(cursor['offset'])
            data = stream.read(MAX_LOG_BYTES)
        last = data.rfind(b'\n')
        if last < 0:
            return
        data = data[:last + 1]
        position = cursor['offset']
        for raw in data.splitlines(keepends=True):
            event = parse_metric_line(raw.decode('utf-8', errors='replace'))
            if event:
                event['timestamp'] = self._timestamp(instance, event['clock'])
                event['source_byte_offset'] = position
                event['source_generation'] = cursor['generation']
                # De-duplicate semantically after rotations, independent of offset.
                key_event = {key: value for key, value in event.items() if key not in {'source_byte_offset', 'source_generation'}}
                digest = hashlib.sha256(json.dumps(key_event, sort_keys=True).encode()).hexdigest()
                if digest not in instance['seen_log_events']:
                    instance['seen_log_events'].append(digest)
                    self._event(instance, event)
            position += len(raw)
        cursor['offset'] += len(data)

    def _windows(self, instance, sample, sampled_at, monotonic):
        active = {str(item['id']): item for item in sample['active_requests']}
        previous = instance.get('progress', {})
        for request_id, item in active.items():
            old = previous.get(request_id)
            count = item.get('generated_tokens')
            if (old and item.get('phase') == old.get('phase') == 'decode'
                    and _number(count) and _number(old.get('generated_tokens'))
                    and old['generated_tokens'] > 0 and count >= old['generated_tokens']
                    and monotonic > old['monotonic']):
                window = {'instance_id': instance['id'], 'model': instance['model'], 'request_id': request_id,
                          'request_sequence': (instance['current_requests'].get(request_id, -1) + 1) or None,
                          'sampled_at': sampled_at, 'generated_tokens': count,
                          'observed_interval_seconds': monotonic - old['monotonic'],
                          'interval_decode_tok_s': (count - old['generated_tokens']) / (monotonic - old['monotonic']),
                          'window_scope': 'observed_status_counter_interval',
                          'complete_decode_interval': False, 'derivation': VERSION,
                          'config_sha256': self.config_sha256}
                instance['windows'].append(window)
                _append(self.run_dir / 'instances' / instance['id'] / 'decode-progress.jsonl', window)
        instance['progress'] = {rid: dict(item, monotonic=monotonic) for rid, item in active.items()}

    def _export(self):
        requests, windows = [], []
        for instance in self.instances.values():
            location = self.run_dir / 'instances' / instance['id']
            _csv(location / 'requests.csv', instance['requests'])
            _csv(location / 'decode-progress.csv', instance['windows'])
            _atomic(location / 'metadata.json', {key: instance[key] for key in ('id', 'model', 'native_model', 'started_at', 'identity')})
            requests.extend(instance['requests'])
            windows.extend(instance['windows'])
        _csv(self.output_dir / 'Agent逐请求速度.csv', requests)
        _csv(self.output_dir / 'Agent输出速度变化.csv', windows)
        _csv(self.run_dir / 'speed-data' / 'requests.csv', requests)
        _csv(self.run_dir / 'speed-data' / 'decode-progress.csv', windows)
        metadata = {'derivation': VERSION, 'updated_at': _utc_now(), 'suite_run': self.run_dir.name,
                    'queue_status': self.run_status, 'requests': len(requests),
                    'terminal_success': sum(row['status'] == 'terminal_success' for row in requests),
                    'terminal_failure': sum(row['status'] == 'terminal_failure' for row in requests),
                    'cancelled': sum(row['status'] == 'cancelled' for row in requests),
                    'verified_instances': len(self.instances),
                    'currently_verified_instances': self.state.get('currently_verified_instances', 0),
                    'reported_decode_samples': sum(row['reported_speed_eligible'] for row in requests),
                    'read_only_observer': True,
                    'notes': ['Natural Agent requests, not a fixed-prompt benchmark or independent quality score.',
                              'Console TTFT/rates are rounded. Native TTFT parts are admitted-request wall intervals.',
                              'Decode duration, first speculative emission size and exact finish reason are unavailable in console logs.',
                              'Missing fields remain null; reported stream rate is not output_tokens/decode_seconds.',
                              'Status-counter windows are observed intervals, not fixed-token or isolated GPU windows.',
                              'Only allowlisted metrics are retained; no request bodies or tool signatures are stored.']}
        _atomic(self.output_dir / 'Agent速度口径.json', metadata)
        _atomic(self.run_dir / 'speed-data' / 'metadata.json', metadata)
        _atomic(self.checkpoint, self.state)
        return metadata

    def collect_once(self):
        now, monotonic = _utc_now(), self.clock()
        verified = 0
        for record_path in sorted(self.state_dir.glob('*/server.json')):
            try:
                record = json.loads(record_path.read_text())
                model = record['model']
                native = record.get('nativeModel', model)
                ident = record['instance']
                pid, port = record['process']['pid'], record['port']
                if (record.get('schema') != 1 or not isinstance(model, str) or not IDENTIFIER.fullmatch(model)
                        or not isinstance(native, str) or not IDENTIFIER.fullmatch(native)
                        or model.startswith('/') or native.startswith('/')
                        or not isinstance(ident, str) or not INSTANCE.fullmatch(ident)
                        or not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0
                        or not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535):
                    continue
                status = self.fetch_status(port)
                actual = status.get('instance', {})
                if (actual.get('id') != ident or actual.get('pid') != pid or actual.get('model') != native
                        or not _number(actual.get('started_at'))):
                    continue
                verified += 1
                if ident not in self.instances:
                    self.instances[ident] = {'id': ident, 'model': model, 'native_model': native,
                        'started_at': actual['started_at'], 'identity': source_identity(record, self.command_reader),
                        'requests': [], 'windows': [], 'current_requests': {}, 'seen_events': [],
                        'seen_log_events': [], 'progress': {}, 'backfill_available': True}
                    _atomic(self.run_dir / 'instances' / ident / 'config.snapshot.json', {
                        'derivation': VERSION, 'model': model, 'native_model': native,
                        'instance_id': ident,
                        'maximum_context_tokens': status['maximum_context_tokens']
                            if _number(status.get('maximum_context_tokens')) and status['maximum_context_tokens'] >= 0 else None,
                        'reasoning_effort': status.get('reasoning_effort') if status.get('reasoning_effort') in {None, 'minimal', 'low', 'medium', 'high', 'xhigh', 'max'} else None,
                        'vision': status.get('vision') is True, 'source_identity': self.instances[ident]['identity'],
                        'configuration_sha256': self.config_sha256})
                instance = self.instances[ident]
                self._read_log(instance, record_path.parent / 'server.log')
                sample = status_sample(status)
                sample.update(sampled_at=now, instance_id=ident, model=model, derivation=VERSION)
                _append(self.run_dir / 'instances' / ident / 'status-samples.jsonl', sample)
                self._windows(instance, sample, now, monotonic)
                if self.resource_sampler:
                    resources = self.resource_sampler(pid, status)
                    if isinstance(resources, dict):
                        _append(self.run_dir / 'instances' / ident / 'resource-samples.jsonl', {
                            'sampled_at': now, 'instance_id': ident, 'model': model, **resources})
            except (OSError, ValueError, KeyError, TypeError, urllib.error.URLError, subprocess.SubprocessError):
                continue
        self.state['currently_verified_instances'] = verified
        metadata = self._export()
        return self.run_status, metadata

    def finalize(self, status='stopped'):
        self.run_status = status
        return self._export()
