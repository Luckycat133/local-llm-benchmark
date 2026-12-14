"""CLI contracts for complete benchmark event-log evidence, not model quality."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
AUDITOR = ROOT / 'skills/benchmark-data-curation/scripts/audit_event_log.py'


class AuditEventLogTests(unittest.TestCase):
    def audit(self, lines):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'events.jsonl'
            path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
            before = hashlib.sha256(path.read_bytes()).digest()
            completed = subprocess.run(
                [sys.executable, str(AUDITOR), str(path)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(hashlib.sha256(path.read_bytes()).digest(), before)
            self.assertEqual(completed.stderr, '')
            return completed.returncode, json.loads(completed.stdout)

    def records(self, *rows):
        return self.audit([json.dumps(row) for row in rows])

    def test_started_case_without_terminal_fails_audit(self):
        code, report = self.records({'case_id': 'pending', 'event': 'case_start'})
        self.assertEqual(code, 2)
        self.assertFalse(report['ok'])
        self.assertEqual(report['missing_terminal_cases'], ['pending'])
        self.assertEqual(report['cases'][0]['terminal_records'], 0)
        self.assertIsNone(report['cases'][0]['last_status'])

    def test_completed_case_does_not_hide_a_pending_case(self):
        code, report = self.records(
            {'case_id': 'done', 'event': 'case_end', 'status': 'success'},
            {'case_id': 'pending', 'event': 'first_token'},
        )
        self.assertEqual(code, 2)
        self.assertFalse(report['ok'])
        self.assertEqual(report['missing_terminal_cases'], ['pending'])
        self.assertEqual(report['duplicate_terminal_cases'], [])

    def test_classified_terminal_statuses_remain_valid(self):
        for status in ('success', 'failure', 'error', 'interrupted', 'safety_stop', 'skipped'):
            with self.subTest(status=status):
                code, report = self.records(
                    {'case_id': 'case', 'event': 'case_start'},
                    {'case_id': 'case', 'status': status},
                )
                self.assertEqual(code, 0)
                self.assertTrue(report['ok'])
                self.assertEqual(report['missing_terminal_cases'], [])
                self.assertEqual(report['cases'][0]['last_status'], status)

    def test_all_existing_terminal_event_forms_remain_valid(self):
        for event in ('case_end', 'terminal', 'result'):
            with self.subTest(event=event):
                code, report = self.records({'case_id': 'case', 'event': event})
                self.assertEqual(code, 0)
                self.assertTrue(report['ok'])

    def test_duplicate_terminal_still_fails(self):
        code, report = self.records(
            {'case_id': 'case', 'event': 'case_end'},
            {'case_id': 'case', 'event': 'result'},
        )
        self.assertEqual(code, 2)
        self.assertFalse(report['ok'])
        self.assertEqual(report['duplicate_terminal_cases'], [{'case_id': 'case', 'lines': [1, 2]}])

    def test_malformed_and_nonobject_records_still_fail(self):
        for line in ('{invalid', 'null', '42', '[]'):
            with self.subTest(line=line):
                code, report = self.audit([line])
                self.assertEqual(code, 2)
                self.assertFalse(report['ok'])
                self.assertEqual(report['malformed'][0]['line'], 1)

    def test_empty_and_noncase_metadata_keep_existing_behavior(self):
        for rows in ([], [json.dumps({'event': 'run_start'})]):
            with self.subTest(rows=rows):
                code, report = self.audit(rows)
                self.assertEqual(code, 0)
                self.assertTrue(report['ok'])
                self.assertEqual(report['cases'], [])


if __name__ == '__main__':
    unittest.main()
