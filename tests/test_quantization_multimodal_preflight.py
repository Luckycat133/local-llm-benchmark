"""CPU-only fixture and existing temporal scorer checks; never load models."""
import hashlib
import importlib.util
import json
from pathlib import Path
import unittest
import sys

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'runs/qwen38-multimodal-assets-hard-v2-20260912/manifest.json'
CASES = ('hard_image_chart_rule_binding', 'hard_video_crossing_occlusion')


class MultimodalPreflightTests(unittest.TestCase):
    def test_selected_assets_match_manifest(self):
        cases = {item['id']: item for item in json.loads(MANIFEST.read_text())['cases']}
        for name in CASES:
            for evidence in cases[name]['file_evidence']:
                path = MANIFEST.parent / evidence['path']
                self.assertEqual(path.stat().st_size, evidence['bytes'])
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), evidence['sha256'])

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
