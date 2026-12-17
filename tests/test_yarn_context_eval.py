import csv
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

    @staticmethod
    def report_case(profile, target, actual, **changes):
        return {
            "event": "case_end",
            "case_id": f"{profile}-case",
            "profile": profile,
            "target_prompt_tokens": target,
            "actual_prompt_tokens": actual,
            "status": "success",
            "score": {"attention_score": 93, "overall_score": 94},
            **changes,
        }

    def test_pairs_require_both_positive_lengths_to_match(self):
        baseline = self.report_case("native", 8192, 8185)
        candidate = self.report_case("yarn2", 8192, 8185)
        pair, = yarn.paired_comparisons([candidate, baseline])
        self.assertEqual((pair["target_prompt_tokens"], pair["actual_prompt_tokens"]), (8192, 8185))
        for key in ("target_prompt_tokens", "actual_prompt_tokens"):
            for bad in (None, 0, -1, True, "8192", 8192.0, 8192.7):
                with self.subTest(key=key, bad=bad):
                    rows = [{**row, key: bad} for row in (baseline, candidate)]
                    self.assertEqual(yarn.paired_comparisons(rows), [])
            missing = [row.copy() for row in (baseline, candidate)]
            for row in missing:
                del row[key]
            self.assertEqual(yarn.paired_comparisons(missing), [])
        for override in ({"actual_prompt_tokens": 8184}, {"target_prompt_tokens": 8320},
                         {"target_prompt_tokens": 8192.5}, {"status": "failed"}):
            with self.subTest(override=override):
                self.assertEqual(yarn.paired_comparisons([baseline, {**candidate, **override}]), [])

    def test_report_keeps_missing_and_zero_measurements_distinct(self):
        cases = [
            self.report_case("native", 8192, 0),
            self.report_case("yarn2", 507904, None, status="failed", score={}),
            self.report_case("yarn4", "unknown", 24),
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger = root / "results.jsonl"
            original = "".join(json.dumps(row) + "\n" for row in cases)
            ledger.write_text(original, encoding="utf-8")
            yarn.write_report(root, {})
            report = (root / "REPORT_CN.md").read_text(encoding="utf-8")
            self.assertIn("| native | success | 8192 | 0 |", report)
            self.assertIn("| yarn2 | failed | 507904 | — |", report)
            self.assertIn("| yarn4 | success | — | 24 |", report)
            self.assertEqual(json.loads((root / "scorecard.json").read_text())["comparisons"], [])
            self.assertEqual(ledger.read_text(encoding="utf-8"), original)

    def test_paired_report_keeps_unmeasured_scores_distinct_from_zero(self):
        baseline = self.report_case("native", 8192, 8185, score={"attention_score": 80, "overall_score": 90})
        for score in (None, {}, {"attention_score": True}, {"attention_score": float("inf")}):
            candidate = self.report_case("yarn2", 8192, 8185, score=score)
            with self.subTest(score=score):
                pair, = yarn.paired_comparisons([baseline, candidate])
                self.assertIsNone(pair["attention_loss_points"])
                self.assertIsNone(pair["overall_quality_loss_points"])
        candidate = self.report_case("yarn2", 8192, 8185, score={"attention_score": 0})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger = root / "results.jsonl"
            original = "".join(json.dumps(row) + "\n" for row in [baseline, candidate])
            ledger.write_text(original, encoding="utf-8")
            yarn.write_report(root, {})
            pair, = json.loads((root / "scorecard.json").read_text())["comparisons"]
            self.assertEqual(pair["attention_loss_points"], 80)
            self.assertIsNone(pair["overall_quality_loss_points"])
            self.assertIn("| native → yarn2 | 8192 | 8185 | 80.000 | — |",
                          (root / "REPORT_CN.md").read_text())
            self.assertEqual(ledger.read_text(), original)

    def test_paired_table_headers_match_actual_values_after_score_revision(self):
        rows = [
            self.report_case("native", 8192, 8185, prefill_tok_s=200, ttft_seconds=4, decode_tok_s=30),
            self.report_case("yarn2", 8192, 8185, prefill_tok_s=180, ttft_seconds=5, decode_tok_s=33),
            {"event": "score_revision", "case_id": "yarn2-case",
             "score": {"attention_score": 89, "overall_score": 91}},
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            yarn.write_report(root, {})
            md = (root / "REPORT_CN.md").read_text(encoding="utf-8")
            table = md.split("## 同长度配对损失", 1)[1].split("\n## ", 1)[0]
            cells = [[col.strip() for col in line.strip("|").split("|")]
                     for line in table.splitlines() if line.startswith("|")]
            self.assertEqual([len(row) for row in cells], [8, 8, 8])
            self.assertEqual(cells[0], ["基线 → 候选", "目标输入 token", "实测输入 token",
                                        "注意力损失分", "总质量损失分", "Prefill 比", "TTFT 倍数", "Decode 比"])
            self.assertEqual(cells[2], ["native → yarn2", "8192", "8185", "4.000",
                                        "3.000", "0.900", "1.250", "1.100"])
            with (root / "comparisons.csv").open(encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                self.assertEqual(reader.fieldnames[-1], "actual_prompt_tokens")
                paired, = reader
            self.assertEqual((paired["target_prompt_tokens"], paired["actual_prompt_tokens"]),
                             ("8192", "8185"))

    def test_peak_rss_difference_requires_two_measured_values(self):
        native = self.report_case("native", 8192, 8185, resources={"server_rss_peak_gib": 46.1})
        yarn2 = self.report_case("yarn2", 8192, 8185, resources={"server_rss_peak_gib": 63.0})
        invalid = (None, False, -1, "46.1", float("nan"), float("inf"))
        for resources in [None, {}, ["unavailable"]] + [{"server_rss_peak_gib": v} for v in invalid]:
            with self.subTest(resources=resources):
                for rows in ([{**native, "resources": resources}, yarn2],
                             [native, {**yarn2, "resources": resources}]):
                    pair, = yarn.paired_comparisons(rows)
                    self.assertIsNone(pair["peak_rss_delta_gib"])
        for peak in (0, 0.0, 46.1, 63):
            with self.subTest(peak=peak):
                candidate = {**yarn2, "resources": {"server_rss_peak_gib": peak}}
                pair, = yarn.paired_comparisons([native, candidate])
                self.assertEqual(pair["peak_rss_delta_gib"], peak - 46.1)

    def test_unavailable_rss_keeps_pairs_and_blank_csv_cells(self):
        rows = [
            self.report_case("native", 8192, 8185, resources={"server_rss_peak_gib": 46.1}),
            self.report_case("yarn2", 8192, 8185, resources={"server_rss_peak_gib": None}),
            self.report_case("yarn4", 8192, 8185),
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger = root / "results.jsonl"
            original = "".join(json.dumps(row) + "\n" for row in rows)
            ledger.write_text(original, encoding="utf-8")
            yarn.write_report(root, {})
            pairs = json.loads((root / "scorecard.json").read_text(encoding="utf-8"))["comparisons"]
            self.assertEqual([p["peak_rss_delta_gib"] for p in pairs], [None] * 3)
            with (root / "comparisons.csv").open(encoding="utf-8", newline="") as handle:
                self.assertEqual([p["peak_rss_delta_gib"] for p in csv.DictReader(handle)], [""] * 3)
            self.assertEqual(ledger.read_text(encoding="utf-8"), original)

    def test_energy_per_token_rejects_invalid_denominators_independently(self):
        samples = [{"timestamp": "1970-01-01T00:00:01Z", "soc_metrics": {"total_power": 50.0}}]
        for bad in (None, False, True, 0, -1, "50", 8.3):
            with self.subTest(bad=bad):
                rows = [self.report_case("native", 100, bad, output_tokens=25),
                        self.report_case("yarn2", 100, 50, output_tokens=bad)]
                for row in rows:
                    row.update(started_epoch=0, ended_epoch=2)
                yarn.enrich_power(rows, samples)
                for row in rows:
                    self.assertEqual(row["power"]["system_energy_estimate_j"], 100)
                self.assertIsNone(rows[0]["power"]["joules_per_input_token"])
                self.assertEqual(rows[0]["power"]["joules_per_output_token"], 4)
                self.assertEqual(rows[1]["power"]["joules_per_input_token"], 2)
                self.assertIsNone(rows[1]["power"]["joules_per_output_token"])


if __name__ == "__main__":
    unittest.main()
