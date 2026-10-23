import importlib.util
import unittest
import json
from datetime import datetime
from pathlib import Path

spec = importlib.util.spec_from_file_location('queue', Path(__file__).resolve().parents[1] / 'scripts/benchmark/bonsai_frontend_queue.py')
queue = importlib.util.module_from_spec(spec)
spec.loader.exec_module(queue)


class AdmissionTests(unittest.TestCase):
    def test_compact_scope_and_separate_output(self):
        tasks, destination = queue.compact_scope()
        self.assertEqual(tasks, ['05-mechanical-life-museum', '07-droplet-city', '08-dreaming-planet'])
        self.assertEqual(destination.name, 'Qwen3.8量化对比')
        plan = json.loads(queue.COMPACT_PLAN.read_text())
        self.assertEqual(plan['speed']['input_targets'], [8192, 16384, 32768, 65536])
        manifest = json.loads((queue.ROOT / plan['multimodal']['manifest']).read_text())
        available = {case['id'] for case in manifest['cases']}
        self.assertEqual(len(plan['multimodal']['cases']), 2)
        self.assertTrue(set(plan['multimodal']['cases']) <= available)
    def test_daytime(self):
        self.assertTrue(queue.admitted(datetime(2026, 10, 1, 9), [])[0])
        self.assertFalse(queue.admitted(datetime(2026, 10, 1, 8, 59), [])[0])
        self.assertFalse(queue.admitted(datetime(2026, 10, 1, 21), [])[0])

    def test_remaining_time_and_measured_prediction(self):
        self.assertFalse(queue.admitted(datetime(2026, 10, 1, 20), [])[0])
        allowed, estimate = queue.admitted(datetime(2026, 10, 1, 19), [4000])
        self.assertFalse(allowed)
        self.assertEqual(estimate, 8600)


if __name__ == '__main__':
    unittest.main()
