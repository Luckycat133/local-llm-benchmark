#!/usr/bin/env python3
"""Independent, read-only raw checks; derived audit never replaces run evidence."""
import argparse
import datetime as dt
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def audit(run_id):
    run = ROOT / 'runs' / run_id
    score = json.loads((run / 'scorecard.json').read_text()) if (run / 'scorecard.json').exists() else {'cases': []}
    entries = []
    for row in score['cases']:
        name = f"{row['target']}-mtp{row['mtp_depth']}" if 'mtp_depth' in row else str(row['target'])
        response = run / 'raw' / f'{name}.response.txt'
        text = response.read_text()
        body = text.split('</think>')[-1]
        rows = [line.split('<|')[0].strip() for line in body.splitlines() if line.strip().startswith('ROW ')]
        expected = [f'ROW {i:03d} | RETAIN' for i in range(1, 129)]
        tokens_path = run / 'raw' / f'{name}.tokens.jsonl'
        token_count = None
        done = None
        if tokens_path.exists():
            events = [json.loads(line) for line in tokens_path.read_text().splitlines()]
            token_count = len(events)
            done = bool(events and events[-1].get('done'))
        checks = {
            'row128_exact': rows == expected,
            'declared_integrity_matches_raw': bool(row['output_integrity']) == (rows == expected),
            'natural_stop': row['finish_reason'] == 'stop',
            'raw_token_count': token_count,
            'raw_done': done,
            'token_count_matches': token_count is None or token_count == row['actual_output_tokens'],
            'prefill_formula_matches': abs(row['prefill_tok_s'] - row['actual_prompt_tokens'] / row['prefill_seconds']) < 1e-6,
            'decode_formula_matches': abs(row['decode_tok_s'] - row['actual_output_tokens'] / row['decode_seconds']) < 1e-6,
        }
        entries.append({'run': run_id, 'case': name, 'source': str(response.relative_to(ROOT)),
                        'classification': 'valid_fixed_output_speed' if checks['row128_exact'] and checks['natural_stop'] else 'terminal_output_invalid_speed_observation',
                        'metrics': {k: row[k] for k in ('actual_prompt_tokens','actual_output_tokens','prefill_tok_s','decode_tok_s','wall_seconds')},
                        'checks': checks})
    state = json.loads((run / 'state.json').read_text())
    return {'run': run_id, 'recorded_state': state, 'cases': entries,
            'not_terminal_cases': sorted(p.stem.replace('.tokens','') for p in (run/'raw').glob('*.tokens.jsonl')
                                         if p.stem.replace('.tokens','') not in {x['case'] for x in entries})}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('runs', nargs='+')
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    payload = {'reviewed_at': dt.datetime.now(dt.timezone.utc).isoformat(), 'runs': [audit(x) for x in args.runs]}
    with Path(args.output).open('x') as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    for item in payload['runs']:
        print(item['run'], [(row['case'],row['classification']) for row in item['cases']], 'nonterminal', item['not_terminal_cases'])
    assert all(row['checks'][key] for item in payload['runs'] for row in item['cases']
               for key in ('declared_integrity_matches_raw','token_count_matches','prefill_formula_matches','decode_formula_matches'))


if __name__ == '__main__':
    main()
