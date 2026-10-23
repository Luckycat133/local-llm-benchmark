#!/usr/bin/env python3
"""Independently audit completed MTP pairs and produce a fail-closed Agent gate."""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]


def audit(run, model):
    state = json.loads((run / 'state.json').read_text())
    assert state.get('worker_finished') and state['status'] == 'complete'
    snapshot = json.loads((run / 'config.snapshot.json').read_text())
    assert snapshot['points'] == [[8192, 0], [8192, 1]]
    assert snapshot['thinking_budget'] is None and snapshot['prefill_step_size'] == 256
    assert 'duplicate engine trim removed' in snapshot['mtp_commit']
    rows = [json.loads(line) for line in (run / 'results.jsonl').read_text().splitlines()]
    cases = [r for r in rows if r.get('event') == 'case_end']
    assert len(cases) == 2 and [r['mtp_depth'] for r in cases] == [0, 1]
    hashes = []
    for row in cases:
        stem = '8192-mtp' + str(row['mtp_depth'])
        prompt = (run / 'raw' / (stem + '.prompt.txt')).read_bytes()
        hashes.append(hashlib.sha256(prompt).hexdigest())
        token_path = run / 'raw' / (stem + '.tokens.jsonl')
        tokens = [json.loads(line) for line in token_path.read_text().splitlines()]
        assert len(tokens) == row['actual_output_tokens'] and tokens[-1]['done']
        assert row['actual_prompt_tokens'] == 8192 and row['cached_tokens'] == 0
        assert row['finish_reason'] == 'stop' and row['terminal_event']
        body = (run / 'raw' / (stem + '.response.txt')).read_text().rsplit('</think>', 1)[-1]
        body = re.sub(r'<\|[^>]+\|>', '', body).strip()
        assert body.splitlines() == [f'ROW {i:03d} | RETAIN' for i in range(1, 129)]
        assert row['output_integrity']
        for metric, duration, count in [('prefill_tok_s', 'prefill_seconds', 'actual_prompt_tokens'),
                                        ('decode_tok_s', 'decode_seconds', 'actual_output_tokens')]:
            assert abs(row[metric] - row[count] / row[duration]) < 1e-6
    assert hashes[0] == hashes[1]
    assert cases[1]['accepted_emitted'] > 0 and cases[1]['drafts_attempted'] > 0
    return {'passed': True, 'model': model, 'run_id': run.name,
            'actual_drafts_accepted': cases[1]['accepted_emitted'],
            'drafts_attempted': cases[1]['drafts_attempted'],
            'prompt_sha256': hashes[0], 'cases': cases,
            'decode_change_percent': 100 * (cases[1]['decode_tok_s'] / cases[0]['decode_tok_s'] - 1),
            'snapshot_sha256': hashlib.sha256((run / 'config.snapshot.json').read_bytes()).hexdigest(),
            'sampling_wrapper_sha256': snapshot['sampling_wrapper_sha256'],
            'scope': '8K direct engine pair; HTTP tools/cache still require current-runtime sanity'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run-id', required=True)
    p.add_argument('--model', required=True, choices=['q4', 'q8'])
    args = p.parse_args()
    assert Path(args.run_id).name == args.run_id
    run = ROOT / 'runs' / args.run_id
    gate = audit(run, args.model)
    with (run / 'independent-pair-gate.json').open('x') as out:
        json.dump(gate, out, ensure_ascii=False, indent=2)
    print(json.dumps({'passed': True, 'model': args.model,
                      'decode_change_percent': gate['decode_change_percent']}))


if __name__ == '__main__':
    main()
