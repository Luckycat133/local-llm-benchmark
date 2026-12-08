import unittest
from unittest.mock import patch

from scripts.benchmark.context_speed_sweep import make_prompt, project_runtime


class ContextSweepTests(unittest.TestCase):
    def test_projection_reserves_generation_budget_and_runtime_token_tolerance(self):
        rows = [
            {
                "valid": True,
                "prompt_tokens": x,
                "prefill_seconds": x / 1000,
                "decode_tok_s": 100,
            }
            for x in [8192, 32768, 262144]
        ]
        result = project_runtime(
            rows,
            [1048576],
            3,
            1199,
            context_limit=1048576,
            native_output_reserve=2048,
        )
        self.assertEqual(result["points"][0]["prompt_tokens_target"], 1046526)
        self.assertEqual(result["output_tokens_per_case"], 1199)
        self.assertEqual(result["native_output_reserve"], 2048)
        self.assertAlmostEqual(
            result["points"][0]["central_seconds"], 3 * (1046.526 + 11.99)
        )

    def test_prompt_calibration_uses_runtime_template_token_count(self):
        def count(_base, _path, body):
            return {"input_tokens": 87 + body["messages"][0]["content"].count(" a")}

        with patch(
            "scripts.benchmark.context_speed_sweep.http_json", side_effect=count
        ):
            messages, tokens = make_prompt("http://localhost", "test", 8192, "xhigh")
        self.assertEqual(tokens, 8192)
        self.assertEqual(len(messages), 1)

    def test_projection_requires_three_completed_measured_points(self):
        self.assertEqual(
            project_runtime([], [1048576], 3, 2048)["status"],
            "insufficient_measured_points",
        )

    def test_projection_preserves_repeats_and_does_not_label_extrapolation_measured(
        self,
    ):
        rows = [
            {
                "valid": True,
                "prompt_tokens": x,
                "prefill_seconds": x / 1000,
                "decode_tok_s": 100,
            }
            for x in [8192, 32768, 262144]
        ]
        result = project_runtime(rows, [32768, 1048576], 3, 2048)
        self.assertEqual(result["measured_max_tokens"], 262144)
        self.assertEqual(result["points"][1]["source"], "linear_tail_extrapolation")
        self.assertAlmostEqual(
            result["points"][1]["central_seconds"], 3 * (1048.576 + 20.48)
        )
        self.assertGreater(
            result["pessimistic_scenario_total_seconds"],
            result["central_total_seconds"],
        )


if __name__ == "__main__":
    unittest.main()
