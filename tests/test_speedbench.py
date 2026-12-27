"""Unit tests verifying decomposed speedbench test modules and script exports."""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

class SpeedBenchDecompositionTests(unittest.TestCase):
    def test_split_test_modules_exist_and_stay_compact(self):
        for name in ("test_speedbench_streams.py", "test_speedbench_suite.py"):
            p = ROOT / "tests" / name
            self.assertTrue(p.is_file(), f"missing {name}")
            line_count = len(p.read_text().splitlines())
            self.assertLess(line_count, 450, f"{name} has {line_count} lines")

    def test_scripts_remain_importable_and_under_450_lines(self):
        for rel in (
            "scripts/report/quantization_comparison_charts.py",
            "scripts/benchmark/yarn_context_eval.py",
            "scripts/benchmark/tune_mlx_model.py",
        ):
            p = ROOT / rel
            self.assertLess(len(p.read_text().splitlines()), 450, f"{rel} too long")
            spec = importlib.util.spec_from_file_location(p.stem, p)
            self.assertIsNotNone(spec)

if __name__ == "__main__":
    unittest.main()
