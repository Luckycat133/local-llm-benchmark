import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('diagnosis', Path(__file__).resolve().parents[1] / 'scripts/benchmark/q2_short_diagnosis.py')
diagnosis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diagnosis)


class ShortDiagnosisScoreTests(unittest.TestCase):
    def test_count_allows_comma_whitespace(self):
        self.assertTrue(diagnosis.score('count', '1, 2, 3', '1,2,3')['pass'])

    def test_thinking_is_not_answer(self):
        self.assertTrue(diagnosis.score('format', '<think>reason</think>\nROW 001 | RETAIN<|im_end|>', 'ROW 001 | RETAIN')['pass'])

    def test_missing_prefix_and_extra_prose_fail(self):
        self.assertFalse(diagnosis.score('format', '001 | RETAIN', 'ROW 001 | RETAIN')['pass'])
        self.assertFalse(diagnosis.score('arithmetic', 'The answer is 400', '400')['pass'])


if __name__ == '__main__':
    unittest.main()
