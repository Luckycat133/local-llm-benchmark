"""CPU-only fixture and existing temporal scorer checks; never load models."""
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
import sys

ROOT = Path(__file__).resolve().parents[1]
# Point this at the immutable directory containing manifest.json and media/ to
# require the historical integration check, including the untracked video.
FIXTURE_ROOT_ENV = 'LOCAL_LLM_MULTIMODAL_FIXTURE_ROOT'
DEFAULT_FIXTURE_ROOT = ROOT / 'runs/qwen38-multimodal-assets-hard-v2-20260912'
MANIFEST = Path(os.environ.get(FIXTURE_ROOT_ENV, DEFAULT_FIXTURE_ROOT)) / 'manifest.json'
CASES = ('hard_image_chart_rule_binding', 'hard_video_crossing_occlusion')


class MultimodalPreflightTests(unittest.TestCase):
    def assert_case_files_match_manifest(self, name, *, optional_video=False):
        cases = {item['id']: item for item in json.loads(MANIFEST.read_text())['cases']}
        evidence_rows = cases[name]['file_evidence']
        self.assertTrue(evidence_rows, f'Manifest contains no file evidence for {name}')
        for evidence in evidence_rows:
            path = MANIFEST.parent / evidence['path']
            if optional_video and not path.exists() and FIXTURE_ROOT_ENV not in os.environ:
                self.skipTest(f'Historical video unavailable. Set {FIXTURE_ROOT_ENV} to the complete fixture directory.')
            self.assertTrue(path.is_file(), f'Historical fixture missing: {path}')
            self.assertEqual(path.stat().st_size, evidence['bytes'], path)
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), evidence['sha256'], path)

    def test_historical_chart_matches_manifest(self):
        self.assert_case_files_match_manifest(CASES[0])

    def test_historical_video_matches_manifest(self):
        self.assert_case_files_match_manifest(CASES[1], optional_video=True)

    def test_timestamped_frame_uses_verified_local_bytes(self):
        sys.path.insert(0, str(ROOT / 'scripts/benchmark'))
        import quantization_multimodal_eval as runner
        png = base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC'
        )
        with tempfile.TemporaryDirectory() as raw:
            frame = Path(raw) / 'frame.png'
            frame.write_bytes(png)
            checksum = runner.digest(frame)
            self.assertEqual(checksum, hashlib.sha256(png).hexdigest())
            parts = runner.temporal_content([{
                'path': str(frame), 'index': 0, 'timestamp_seconds': 1.5, 'sha256': checksum,
            }])
            self.assertIn('1.500000', parts[0]['text'])
            prefix, payload = parts[1]['image_url']['url'].split(',', 1)
            self.assertEqual(prefix, 'data:image/png;base64')
            self.assertEqual(base64.b64decode(payload), png)

    def test_chart_expected_answer_is_bound_to_rule(self):
        cases = {item['id']: item for item in json.loads(MANIFEST.read_text())['cases']}
        self.assertEqual(cases[CASES[0]]['expected'], {
            'qualified': [{'line': '乙线', 'effective_output': 910, 'rework_rate': '2.6%'}]})

    def test_temporal_score_rejects_direction_reversal(self):
        spec = importlib.util.spec_from_file_location('hard_eval_cpu',
            ROOT / 'scripts/benchmark/qwen38_mlx_multimodal_hard_eval.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        answer = {'red': {'start': '左', 'end': '右', 'direction': '从左向右'},
                  'blue': {'start': '右', 'end': '左', 'direction': '从右向左'}}
        self.assertTrue(module.score(CASES[1], json.dumps(answer))['passed'])
        answer['red']['direction'] = '从右向左'
        self.assertFalse(module.score(CASES[1], json.dumps(answer))['passed'])

    def test_new_chart_scorer_rejects_extra_lines(self):
        sys.path.insert(0, str(ROOT / 'scripts/benchmark'))
        import quantization_multimodal_eval as runner
        answer = {'qualified': [{'line': '乙线', 'effective_output': 910, 'rework_rate': '2.6%'}]}
        self.assertTrue(runner.score(CASES[0], json.dumps(answer))['passed'])
        answer['qualified'].append({'line': '甲线', 'effective_output': 999, 'rework_rate': '1%'})
        self.assertFalse(runner.score(CASES[0], json.dumps(answer))['passed'])

    def test_frame_fingerprint_ignores_run_directory(self):
        sys.path.insert(0, str(ROOT / 'scripts/benchmark'))
        import quantization_multimodal_eval as runner
        first = [{'index': 0, 'timestamp_seconds': 0, 'path': '/run/a.png', 'sha256': 'abc'}]
        second = [{**first[0], 'path': '/different/a.png'}]
        self.assertEqual(runner.frame_fingerprint(first), runner.frame_fingerprint(second))
        second[0]['timestamp_seconds'] = 1
        self.assertNotEqual(runner.frame_fingerprint(first), runner.frame_fingerprint(second))


if __name__ == '__main__':
    unittest.main()
