import csv
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('collector', Path(__file__).resolve().parents[1] / 'scripts/benchmark/collect_agent_speed.py')
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)


class CollectorTests(unittest.TestCase):
    def test_bonsai_cannot_overwrite_q8_main_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            control = Path(directory)
            (control / 'config.snapshot.json').write_text(json.dumps({'provider': 'bonsai'}))
            with self.assertRaisesRegex(ValueError, 'separate quantization'):
                collector.collect(control, collector.ROOT / 'artifacts/Qwen3.8-Q8完整评测')
    @staticmethod
    def log_lines(*messages):
        return ['2026-10-01 09:17:09,459 - INFO - ' + text for text in messages]

    def collect_task(self, *messages):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            control = root / 'runs' / 'suite'
            control.mkdir(parents=True)
            task = root / 'task'
            task.mkdir()
            (task / 'run.started-at').write_text('2026-10-01T01:17:00Z')
            (task / 'run.completed-at').write_text('2026-10-01T01:18:00Z')
            (control / 'config.snapshot.json').write_text(json.dumps({'model': 'fixture'}))
            (control / 'state.json').write_text(json.dumps({
                'status': 'completed', 'completed': [{'run_paths': ['task']}],
            }))
            (control / 'server.log').write_text('\n'.join(self.log_lines(*messages)))
            with patch.object(collector, 'ROOT', root):
                _, metadata = collector.collect(control, root / 'display')
            canonical = control / 'speed-data' / 'tasks.csv'
            self.assertEqual(canonical.read_bytes(), (root / 'display' / 'Agent任务效率.csv').read_bytes())
            with canonical.open(encoding='utf-8-sig', newline='') as handle:
                task_row, = csv.DictReader(handle)
            return task_row, metadata

    def test_task_counts_successes_independently_of_decode_timing(self):
        queued = 'Generation queued: request=abc prompt_tokens=1024'
        success = 'Request completed: elapsed=9.1s prefill=256.0 finish_reason=tool_calls'
        decoded = 'Decode completed: request=abc generated_tokens=100 elapsed=5.0s rate=20.0 tok/s'
        row, metadata = self.collect_task(
            queued, decoded, success,
            queued, success,  # Terminal event but no decode telemetry.
            queued, 'Decode completed: request=abc generated_tokens=1 elapsed=0.0s rate=0.0 tok/s', success,
            queued, 'Decode completed: request=abc generated_tokens=30 elapsed=1.0s rate=30.0 tok/s', success,
            queued, decoded, 'Request failed: error=runtime',
            queued, decoded,  # No terminal event.
        )
        self.assertEqual(int(row['request_count']), 6)
        self.assertEqual(int(row['completed_requests']), metadata['terminal_success'])
        self.assertEqual(int(row['completed_requests']), 4)
        self.assertEqual(int(row['failed_requests']), 1)
        self.assertEqual(int(row['completed_output_tokens']), 131)
        self.assertAlmostEqual(float(row['weighted_decode_tok_s']), (20 * 5 + 30) / 6)

    def test_task_without_speed_samples_has_no_weighted_rate(self):
        row, _ = self.collect_task(
            'Generation queued: request=abc prompt_tokens=1024',
            'Request completed: elapsed=9.1s prefill=256.0 finish_reason=stop',
        )
        self.assertEqual(int(row['completed_requests']), 1)
        self.assertEqual(row['completed_output_tokens'], '')
        self.assertEqual(row['weighted_decode_tok_s'], '')

    def test_rejects_overlapping_queued_requests(self):
        # Terminal API logs do not carry IDs: silently switching the active
        # request here would attach the next completion to the wrong request.
        with self.assertRaises(ValueError):
            collector.parse_log(self.log_lines(
                'Generation queued: request=abc prompt_tokens=1024',
                'Generation queued: request=def prompt_tokens=2048',
            ))

    def test_terminal_without_decode_evidence_is_not_speed_eligible(self):
        # A terminal line can prove success while still lacking speed telemetry.
        rows, _ = collector.parse_log(self.log_lines(
            'Generation queued: request=abc prompt_tokens=1024',
            'Request completed: elapsed=9.1s prefill=256.0 finish_reason=tool_calls',
        ))
        self.assertEqual(rows[0]['status'], 'terminal_success')
        self.assertIs(rows[0].get('speed_eligible'), False)

    def test_rejects_mismatched_decode_request(self):
        with self.assertRaises(ValueError):
            collector.parse_log(self.log_lines(
                'Generation queued: request=abc prompt_tokens=1024',
                'Decode completed: request=def generated_tokens=100 elapsed=5.0s rate=20.0 tok/s',
            ))

    def test_partial_decode_is_not_success(self):
        rows, _ = collector.parse_log(self.log_lines(
            'Generation queued: request=abc prompt_tokens=1024',
            'Decode completed: request=abc generated_tokens=100 elapsed=5.0s rate=20.0 tok/s',
        ))
        self.assertEqual(rows[0]['status'], 'decode_complete')

    def test_terminal_failure_and_reused_id(self):
        def line(text):
            return '2026-10-01 09:17:09,459 - INFO - ' + text
        rows, windows = collector.parse_log(map(line, [
            'Generation queued: request=abc prompt_tokens=1024',
            'Prefill completed: request=abc prompt_tokens=1024 cached_tokens=0 elapsed=4.000s rate=256.0 tok/s',
            'Decode started: request=abc time_to_first_token=4.1s',
            'Decode progress: request=abc generated_tokens=10 elapsed=0.5s rate=20.0 tok/s',
            'Decode completed: request=abc generated_tokens=100 elapsed=5.0s rate=20.0 tok/s',
            'Request completed: elapsed=9.1s prefill=256.0 finish_reason=tool_calls',
            'Generation queued: request=abc prompt_tokens=2048',
            'Request failed: error=Impacting Interactivity',
            'Generation queued: request=def prompt_tokens=4096',
        ]))
        self.assertEqual([r['status'] for r in rows], ['terminal_success', 'terminal_failure', 'started'])
        self.assertEqual(rows[0]['output_tokens'], 100)
        self.assertEqual(rows[1]['failure_kind'], 'metal_interactivity')
        self.assertNotIn('decode_tok_s', rows[2])
        self.assertEqual(windows[0]['request_sequence'], 1)


if __name__ == '__main__':
    unittest.main()
