import json
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts" / "benchmark"))

import yarn_context_eval as yarn


class YarnContextEvalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = yarn.read_json(
            PROJECT_ROOT / "configs" / "qwen38_mtp_q8_yarn.json"
        )

    def test_full_matrix_has_sixteen_composite_requests(self):
        total = sum(
            len(yarn.profile_targets(self.config, "full", profile))
            for profile in yarn.PROFILE_ORDER
        )
        self.assertEqual(total, 16)

    def test_perfect_response_scores_one_hundred(self):
        expected = yarn.expected_fixture(380027)
        score = yarn.score_composite(yarn.synthetic_response(expected), expected)
        self.assertTrue(score["full_pass"])
        self.assertEqual(score["overall_score"], 100.0)
        self.assertEqual(score["position_accuracy"]["beginning"], 1.0)
        self.assertEqual(score["position_accuracy"]["middle"], 1.0)
        self.assertEqual(score["position_accuracy"]["end"], 1.0)

    def test_position_loss_and_output_loss_are_separate(self):
        expected = yarn.expected_fixture(380027)
        payload = json.loads(yarn.synthetic_response(expected))
        payload["anchors"]["ANCHOR_02"] = "WRONG"
        payload["ledger"].pop()
        score = yarn.score_composite(json.dumps(payload), expected)
        self.assertEqual(score["position_accuracy"]["beginning"], 0.8)
        self.assertEqual(score["position_accuracy"]["middle"], 1.0)
        self.assertLess(score["output_integrity_score"], 100.0)
        self.assertLess(score["overall_score"], 100.0)

    def test_yarn_command_is_explicit_and_native_is_unscaled(self):
        yarn_command = yarn.build_server_command(self.config, "yarn4")
        self.assertIn("--rope-scaling", yarn_command)
        self.assertIn("yarn", yarn_command)
        self.assertIn("--yarn-orig-ctx", yarn_command)
        self.assertIn("qwen35.context_length=int:1000000", yarn_command)
        native_command = yarn.build_server_command(self.config, "native")
        scaling_index = native_command.index("--rope-scaling")
        self.assertEqual(native_command[scaling_index + 1], "none")

    def test_mactop_parser_salvages_an_interrupted_json_array(self):
        first = {
            "timestamp": "2026-08-27T10:00:00+00:00",
            "soc_metrics": {"total_power": 100.0},
            "memory": {},
        }
        second = {
            "timestamp": "2026-08-27T10:00:02+00:00",
            "soc_metrics": {"total_power": 120.0},
            "memory": {},
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mactop.json"
            path.write_text(
                "[" + json.dumps(first) + "," + json.dumps(second) + ",",
                encoding="utf-8",
            )
            rows = yarn.read_mactop_samples(path)
        self.assertEqual(len(rows), 2)
        power = yarn.power_summary(rows, 1787824799.0, 1787824803.0)
        self.assertEqual(power["average_total_power_w"], 110.0)

    def test_resume_only_treats_success_as_completed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.jsonl"
            rows = [
                {"event": "case_end", "case_id": "native-8192", "status": "success"},
                {"event": "case_end", "case_id": "yarn4-983040", "status": "runner_failure"},
                {"event": "case_end", "case_id": "yarn4-768000", "status": "skipped"},
            ]
            path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            completed = yarn.terminal_case_ids(path)
        self.assertEqual(completed, {"native-8192"})


if __name__ == "__main__":
    unittest.main()
