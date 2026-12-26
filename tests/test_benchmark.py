import gzip
import json
import tempfile
import unittest
import sys
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts" / "benchmark"))

import benchmark
import agent_tasks
import input_memory_boundary
import power_probe
import report


class BenchmarkUnitTests(unittest.TestCase):
    def test_extracts_agent_stream_tool_metrics(self):
        stream = "\n".join(
            [
                json.dumps({"type": "system", "subtype": "init"}),
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {
                            "content": [
                                {"type": "tool_use", "name": "Read"},
                                {"type": "tool_use", "name": "Bash"},
                            ]
                        },
                    }
                ),
                json.dumps(
                    {
                        "type": "user",
                        "message": {
                            "content": [
                                {"type": "tool_result", "is_error": False},
                                {"type": "tool_result", "is_error": True},
                            ]
                        },
                    }
                ),
                json.dumps({"type": "result", "num_turns": 2}),
            ]
        )
        metrics = agent_tasks.extract_transcript_metrics(stream)
        self.assertEqual(metrics["output_format"], "stream-json")
        self.assertEqual(metrics["tool_calls"], 2)
        self.assertEqual(metrics["tool_results"], 2)
        self.assertEqual(metrics["failed_tool_results"], 1)
        self.assertEqual(metrics["tool_names"], {"Read": 1, "Bash": 1})

    def test_report_uses_latest_attempt_for_retried_case(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            records = [
                {
                    "event": "case_end",
                    "case_id": "retried",
                    "status": "failed",
                },
                {"event": "power_sample", "case_id": "retried"},
                {
                    "event": "case_end",
                    "case_id": "retried",
                    "status": "success",
                },
                {
                    "event": "case_annotation",
                    "case_id": "retried",
                    "classification": "recovery_reprefill_second_cold",
                },
            ]
            (run / "results.jsonl").write_text(
                "".join(json.dumps(row) + "\n" for row in records)
            )
            terminal = report.terminal_rows(run)
            self.assertEqual(
                [row.get("status") for row in terminal if row["event"] == "case_end"],
                ["success"],
            )
            self.assertEqual(
                sum(row["event"] == "power_sample" for row in terminal), 1
            )
            self.assertEqual(
                sum(row["event"] == "case_annotation" for row in terminal), 1
            )

    def test_retry_failed_only_reopens_failed_cases(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.jsonl"
            records = [
                {"event": "case_end", "case_id": "ok", "status": "success"},
                {"event": "case_end", "case_id": "bad", "status": "failed"},
                {"event": "case_end", "case_id": "skip", "status": "skipped"},
                {
                    "event": "case_end",
                    "case_id": "safety",
                    "status": "safety_stop",
                },
                {
                    "event": "case_end",
                    "case_id": "deferred_after_failure",
                    "status": "failed",
                },
                {
                    "event": "case_end",
                    "case_id": "deferred_after_failure",
                    "status": "deferred",
                },
            ]
            path.write_text("".join(json.dumps(row) + "\n" for row in records))
            self.assertEqual(
                benchmark.terminal_case_ids(path),
                {"ok", "bad", "skip", "safety"},
            )
            self.assertEqual(
                benchmark.terminal_case_ids(path, retry_failed=True),
                {"ok", "skip", "safety"},
            )

    def test_allocation_resume_reuses_successful_refinement(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = benchmark.RunPaths(Path(directory))
            for case_id, value, status in (
                ("allocation-4", 4, "success"),
                ("allocation-12", 12, "failed"),
                ("allocation-refine-8", 8, "success"),
                ("allocation-refine-10", 10, "failed"),
            ):
                benchmark.append_jsonl(paths.results, {
                    "event": "case_end", "phase": "allocation", "case_id": case_id,
                    "parameters": {"requested_num_ctx": value}, "status": status,
                })
            original = paths.results.read_bytes()
            config = benchmark.read_json(benchmark.CONFIG_PATH)
            config.update(allocation_candidates=[4, 12], allocation_refine_coarse=4, allocation_refine_fine=2)
            with patch.object(benchmark.signal, "signal"):
                runner = benchmark.BenchmarkRunner(config, paths, dry_run=False, smoke=False, capture_screen=False)
            with patch.object(runner, "recover_if_needed"), patch.object(
                benchmark.ResourceMonitor, "start", side_effect=AssertionError("all candidates already completed")
            ):
                runner.phase_allocation()
            self.assertEqual(runner.state["allocation"], {"max_success": 8, "min_failure": 10})
            self.assertEqual(paths.results.read_bytes(), original)

    def test_extracts_last_json_after_reasoning_trace(self):
        text = (
            'analysis example {"answer":"wrong"}</think>'
            '{"answer":"Delta","evidence":"ordered constraints"}'
        )
        parsed = benchmark.parse_json_object(text)
        self.assertEqual(parsed["answer"], "Delta")

    def test_retrieval_prompt_scores_full_pass(self):
        _prompt, expected = benchmark.retrieval_prompt(2048, 4.0, 42)
        response = json.dumps(expected)
        score = benchmark.score_retrieval(response, expected)
        self.assertTrue(score["full_pass"])
        self.assertEqual(score["retrieval_accuracy"], 1.0)

    def test_retrieval_rejects_obsolete_value(self):
        _prompt, expected = benchmark.retrieval_prompt(2048, 4.0, 42)
        response = json.loads(json.dumps(expected))
        response["anchors"]["ANCHOR_06"] = "OLD" + expected["anchors"]["ANCHOR_06"]
        score = benchmark.score_retrieval(json.dumps(response), expected)
        self.assertFalse(score["full_pass"])
        self.assertFalse(score["anchor_exact"]["ANCHOR_06"])

    def test_aggregation_prompt_and_score_full_pass(self):
        prompt, expected = benchmark.aggregation_prompt(2048, 4.0, 42)
        self.assertIn("KEY=A; VALUE=193", prompt)
        self.assertIn("KEY=B; VALUE=111; STATUS=INVALID", prompt)
        response = json.dumps(
            {
                **expected,
                "evidence": {key: "AUTHORITATIVE" for key in expected["values"]},
            }
        )
        score = benchmark.score_aggregation(response, expected)
        self.assertTrue(score["full_pass"])
        self.assertEqual(score["value_exact_count"], 4)

    def test_aggregation_score_extracts_outer_json_from_boundary_stream(self):
        _prompt, expected = benchmark.aggregation_prompt(2048, 4.0, 42)
        payload = {
            **expected,
            "evidence": {key: "AUTHORITATIVE" for key in expected["values"]},
        }
        response = "BOUNDARY_OK\n" + json.dumps(payload) + "\nROW 000000001 | x"
        score = benchmark.score_aggregation(response, expected)
        self.assertTrue(score["full_pass"])

    def test_aggregation_rejects_obsolete_value(self):
        _prompt, expected = benchmark.aggregation_prompt(2048, 4.0, 42)
        response = {
            **expected,
            "values": {**expected["values"], "B": 111},
            "evidence": {key: "record" for key in expected["values"]},
        }
        score = benchmark.score_aggregation(json.dumps(response), expected)
        self.assertFalse(score["full_pass"])
        self.assertFalse(score["obsolete_rejected"])

    def test_context_summary_separates_processed_and_reliable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "results.jsonl"
            records = [
                {
                    "event": "case_end",
                    "phase": "context",
                    "case_id": "context-100-s1",
                    "status": "success",
                    "actual_prompt_tokens": 100,
                    "target_prompt_tokens": 100,
                    "parameters": {"target_prompt_tokens": 100},
                    "retrieval": {"full_pass": True},
                },
                {
                    "event": "case_end",
                    "phase": "context",
                    "case_id": "context-200-s1",
                    "status": "success",
                    "actual_prompt_tokens": 200,
                    "target_prompt_tokens": 200,
                    "parameters": {"target_prompt_tokens": 200},
                    "retrieval": {"full_pass": False},
                },
            ]
            path.write_text("".join(json.dumps(row) + "\n" for row in records))
            summary = benchmark.context_summary(path)
        self.assertEqual(summary["max_success_actual"], 100)
        self.assertEqual(summary["max_processed_actual"], 200)

    def test_gzip_artifact_hashes_uncompressed_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "artifact.txt.gz"
            metadata = benchmark.write_gzip(path, "hello")
            with gzip.open(path, "rt") as handle:
                self.assertEqual(handle.read(), "hello")
            self.assertEqual(metadata["bytes"], 5)

    def test_output_integrity_detects_duplicate_numbers(self):
        score = benchmark.output_integrity("ROW 0001 x\nROW 0001 y\n")
        self.assertEqual(score["duplicate_row_numbers"], 1)

    def test_boundary_midpoint_stays_inside_bracket(self):
        midpoint = input_memory_boundary.boundary_midpoint(
            262_144, 1_040_384, 16_384
        )
        self.assertEqual(midpoint % 16_384, 0)
        self.assertGreater(midpoint, 262_144)
        self.assertLess(midpoint, 1_040_384)

    def test_medium_phases_and_agent_fixtures_exist(self):
        self.assertIn("depth_decode", benchmark.PHASES)
        self.assertIn("aggregation", benchmark.PHASES)
        self.assertEqual(len(agent_tasks.TASK_IDS), 5)
        for task_id in agent_tasks.TASK_IDS:
            self.assertTrue((agent_tasks.FIXTURES / task_id / "TASK.md").exists())

    def test_power_parser_normalizes_milliwatts(self):
        parsed = power_probe.parse_power_text(
            "CPU Power: 120000 mW\nGPU Power: 40000 mW\nANE Power: 0 mW\n"
        )
        self.assertEqual(parsed["average_power_watts"], 160.0)
        self.assertEqual(parsed["sample_counts"]["cpu_power"], 1)


if __name__ == "__main__":
    unittest.main()
