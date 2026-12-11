"""Read-only snapshot of existing request journals; never sends requests."""
import argparse
import collections
import hashlib
import json
import math
import statistics
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


def quantile(values, q):
    values = sorted(values)
    return values[max(0, math.ceil(len(values) * q) - 1)] if values else None


def aggregate(rows):
    ttft = [r['server_ttft_seconds'] for r in rows
            if isinstance(r.get('server_ttft_seconds'), (int, float))
            and math.isfinite(r['server_ttft_seconds']) and r['server_ttft_seconds'] >= 0]
    ratios = [r['cached_tokens'] / r['prompt_tokens'] for r in rows]
    return {
        'requests': len(rows), 'ttft_samples': len(ttft),
        'ttft_median_seconds': statistics.median(ttft) if ttft else None,
        'ttft_p90_seconds': quantile(ttft, .90),
        'ttft_min_seconds': min(ttft) if ttft else None,
        'ttft_max_seconds': max(ttft) if ttft else None,
        'median_cache_hit_fraction': statistics.median(ratios) if ratios else None,
        'token_weighted_cache_hit_fraction': sum(r['cached_tokens'] for r in rows) / sum(r['prompt_tokens'] for r in rows) if rows else None,
        'prompt_tokens_min': min((r['prompt_tokens'] for r in rows), default=None),
        'prompt_tokens_max': max((r['prompt_tokens'] for r in rows), default=None),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--known-validation', type=Path, action='append', default=[])
    p.add_argument('--run', type=Path, required=True)
    p.add_argument('--public-json', type=Path, required=True)
    args = p.parse_args()
    if args.run.exists() or args.public_json.exists():
        raise RuntimeError('Use fresh output paths; source and old results are never overwritten')
    raw = args.source.read_bytes()
    boundary = raw.rfind(b'\n') + 1
    prefix = raw[:boundary]
    source_rows = []
    for i, line in enumerate(prefix.splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if isinstance(row.get('metrics'), dict) and isinstance(row.get('source_line'), int):
            source_rows.append((row['source_line'], row['metrics']))
        else:
            source_rows.append((i, row))
    selected = [(i, r) for i, r in source_rows if 'qwen4' in str(r.get('model', '')).lower()]
    ids = [r['request_id'] for _, r in selected]
    if len(ids) != len(set(ids)):
        raise RuntimeError('Duplicate request IDs require diagnosis before aggregation')
    validation = set()
    def collect(x):
        if isinstance(x, list):
            for y in x: collect(y)
        elif isinstance(x, dict):
            if isinstance(x.get('request_id'), str): validation.add(x['request_id'])
            for y in x.values():
                if isinstance(y, (dict, list)): collect(y)
    for path in args.known_validation:
        collect(json.loads(path.read_text()))
    groups = collections.defaultdict(list)
    excluded = collections.Counter()
    normalized = []
    for line_number, r in selected:
        c = r.get('configuration', {})
        reason = None
        limit = r.get('request_settings', {}).get('max_tokens')
        if r['request_id'] in validation: reason = 'known_validation_request'
        elif r.get('status') != 'terminal_success': reason = 'not_terminal_success'
        elif r.get('finish_reason') not in ('stop', 'tool_calls'): reason = 'not_natural_terminal'
        elif isinstance(limit, (int, float)) and limit <= 128: reason = 'small_output_limit_probe'
        elif not isinstance(r.get('prompt_tokens'), (int, float)) or r['prompt_tokens'] <= 0: reason = 'missing_prompt_tokens'
        elif not isinstance(r.get('cached_tokens'), (int, float)) or not 0 <= r['cached_tokens'] <= r['prompt_tokens']: reason = 'invalid_cache_tokens'
        key = c.get('snapshot_sha256')
        if reason: excluded[reason] += 1
        else: groups[key].append(r)
        normalized.append({'event': 'existing_request_observation', 'source_line': line_number,
                           'source_record_sha256': hashlib.sha256(json.dumps(r, sort_keys=True).encode()).hexdigest(),
                           'request_id': r['request_id'], 'configuration_hash': key,
                           'status': r.get('status'), 'finish_reason': r.get('finish_reason'),
                           'prompt_tokens': r.get('prompt_tokens'), 'cached_tokens': r.get('cached_tokens'),
                           'server_ttft_seconds': r.get('server_ttft_seconds'),
                           'cache_hit_fraction': r['cached_tokens'] / r['prompt_tokens'] if reason is None else None,
                           'excluded_reason': reason})
    candidates = [(key, rs) for key, rs in groups.items()
                  if rs[0].get('configuration', {}).get('serving_engine') == 'splash'
                  and str(rs[0].get('configuration', {}).get('adapter_revision', '')).startswith('base-')]
    if not candidates:
        raise RuntimeError('No eligible same-configuration Splash base cohort')
    key, cohort = max(candidates, key=lambda pair: len(pair[1]))
    hits = [r for r in cohort if r['cached_tokens'] > 0]
    misses = [r for r in cohort if r['cached_tokens'] == 0]
    local_dates = [datetime.fromisoformat(r['observed_at'].replace('Z', '+00:00')).astimezone(ZoneInfo('Asia/Shanghai')).date().isoformat() for r in cohort]
    inclusive_hits = [r for _, r in selected if r.get('configuration', {}).get('snapshot_sha256') == key
        and r.get('status') == 'terminal_success' and r.get('finish_reason') in ('stop', 'tool_calls', 'length')
        and r['request_id'] not in validation and r.get('cached_tokens', 0) > 0
        and r.get('prompt_tokens', 0) >= r.get('cached_tokens', 0)
        and not (isinstance(r.get('request_settings', {}).get('max_tokens'), (int, float)) and r['request_settings']['max_tokens'] <= 128)]
    observed = datetime.now().astimezone().isoformat()
    result = {
        'schema_version': 1, 'kind': 'existing_agent_request_observation',
        'snapshot_date': observed[:10], 'source_run': args.run.name,
        'source_label': 'songe/request-metrics/results.jsonl',
        'source_snapshot_sha256': hashlib.sha256(prefix).hexdigest(),
        'source_requests_examined': len(selected), 'new_requests_sent': 0,
        'primary_cohort': {
            'label': '同配置 Splash 基础权重的既有 Agent 请求',
            'configuration_hash': key,
            'backend': 'splash', 'request_journal_runtime_version': cohort[0]['configuration'].get('runtime_version'),
            'request_journal_runtime_version_component': 'Songe',
            'exact_splash_version': 'not_recorded_in_journal',
            'observed_date_range': [min(local_dates), max(local_dates)], 'observed_timezone': 'Asia/Shanghai',
            'records_in_configuration': sum(r.get('configuration', {}).get('snapshot_sha256') == key for _, r in selected),
            'eligible': aggregate(cohort), 'cache_reused': aggregate(hits), 'cache_not_reused': aggregate(misses)},
        'sensitivity_including_output_length_stops': {
            'interpretation': '输出截断不影响既有缓存和首字字段；单列敏感性核验，不当作自然完成生成成绩',
            'cache_reused': aggregate(inclusive_hits)},
        'selection': {
            'terminal': 'terminal_success + finish_reason in stop/tool_calls',
            'cache': '0 <= cached_tokens <= prompt_tokens; prompt_tokens > 0',
            'excluded': '已知验收脚本请求、输出上限不超过128的探针、截断、错误和字段不全记录',
            'cohort': '按配置快照隔离；训练版、Burst和其他运行时未混入基础权重主组',
            'ttft': 'Songe接收请求至首个可见流式输出，含思考或工具调用；不是纯预填充时间',
            'median': 'statistics.median', 'p90': 'nearest rank ceil(0.90*n)'},
        'interpretation': {
            'strict_second_user_turn': False,
            'reason': '日志未保存会话轮次；这些是命中缓存的真实调用观测，不能断言全部为第二次用户提问',
            'causal_speedup': False,
            'reason_causal': '请求内容、长度、排队及模型驻留状态未配对，不计算冷/热因果加速倍数',
            'one_million_hot_ttft_measured': False,
            'memory_power': '没有独立逐请求峰值内存和功耗记录，不填造缺失值'},
        'scope': {'omlx128k': 'cancelled_by_user', 'synthetic_warm_cache': 'replaced_by_real_request_observation',
                  'multi_needle': 'cancelled_by_user'},
    }
    (args.run / 'raw').mkdir(parents=True)
    source_copy = args.run / 'raw' / 'source-qwen4-metrics.jsonl'
    source_copy.write_text(''.join(json.dumps({'source_line': i, 'metrics': r}, ensure_ascii=False) + '\n' for i, r in selected))
    (args.run / 'raw' / 'extractor.py').write_bytes(Path(__file__).read_bytes())
    (args.run / 'results.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in normalized))
    (args.run / 'config.json').write_text(json.dumps({'observed_at': observed, 'source_label': result['source_label'],
        'source_prefix_bytes': len(prefix), 'ignored_trailing_bytes': len(raw) - len(prefix),
        'source_sha256': result['source_snapshot_sha256'], 'new_requests_sent': 0,
        'known_validation_ids_count': len(validation), 'derivation_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}, indent=2) + '\n')
    (args.run / 'audit.json').write_text(json.dumps({'qwen4_events': len(selected), 'unique_request_ids': len(ids),
        'excluded_counts': dict(excluded), 'cohort_eligible_counts': {str(k): len(v) for k, v in groups.items()},
        'raw_contains_prompt_text': False}, indent=2) + '\n')
    args.public_json.parent.mkdir(parents=True, exist_ok=True)
    args.public_json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    (args.run / 'summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    (args.run / 'state.json').write_text(json.dumps({'status': 'complete_read_only_observation', 'new_requests_sent': 0}) + '\n')
    print(json.dumps(result['primary_cohort'], ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
