import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts/benchmark'))
import quantization_engineering_agent as agent


class FixedScorerTests(unittest.TestCase):
    def test_cross_file_baseline_really_fails_external_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            agent.prepare(directory, 'cross_file_flow')
            result = agent.fixed_score(directory)
            self.assertFalse(result['solved'])
            self.assertEqual(result['test_returncode'], 1)
            self.assertTrue(result['fixed_tests_unchanged'])

    def test_modified_workspace_tests_never_count_as_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            agent.prepare(directory, 'cross_file_flow')
            (directory / 'workspace/tests/test_service.py').write_text('')
            result = agent.fixed_score(directory)
            self.assertFalse(result['solved'])
            self.assertEqual(result['status'], 'tests_modified')
            self.assertIsNone(result['test_returncode'])

    def test_modified_fixed_tests_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            agent.prepare(directory, 'cross_file_flow')
            (directory / 'fixed-scorer/tests/test_service.py').write_text('')
            self.assertFalse(agent.fixed_score(directory)['fixed_tests_unchanged'])

    def test_correct_app_passes_fixed_external_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            agent.prepare(directory, 'cross_file_flow')
            # Test-only stub in temporary workspace, never a model submission.
            (directory / 'workspace/app/service.py').write_text(
                'def active_feature_names(rows):\n'
                '    return [r["name"] for r in rows if str(r["enabled"]).lower() == "true"]\n')
            self.assertTrue(agent.fixed_score(directory)['solved'])

    def test_invoice_baseline_preserves_old_case_and_missing_feature_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            agent.prepare(directory, 'large_repo_change')
            self.assertGreater(sum(p.stat().st_size for p in (directory / 'workspace/reference').glob('*.md')), 800000)
            result = agent.fixed_score(directory)
            self.assertFalse(result['solved'])
            log = (directory / 'fixed-tests.stderr.log').read_text()
            self.assertIn('test_default_tax_preserves_existing_total', log)
            self.assertIn('FAILED (errors=2)', log)


if __name__ == '__main__':
    unittest.main()
