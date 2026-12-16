import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts.benchmark import benchmark, benchmark_io, benchmark_phases_scaling, benchmark_phases_tasks


class FixtureMonitor:
    reason = None

    def __init__(self, *args):
        self.safety_event = SimpleNamespace(is_set=lambda: False)

    def start(self):
        return self

    def stop(self):
        return []


class BenchmarkDryResumeTest(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.config = self.root / "config.json"
        self.config_data = {
            "model": "fixture",
            "ollama_host": "fixture",
            "ollama_port": 1,
            "request_timeout_seconds": 1,
            "allocation_candidates": [8192, 32768],
            "allocation_refine_coarse": 32768,
            "allocation_refine_fine": 32768,
            "aggregation_targets": [8192],
            "filler_seed": 7,
        }
        benchmark_io.atomic_json(self.config, self.config_data)
        self.actions = []
        self.failed_allocations = set()
        self.prompt_scales = []
        self.digest = "fixture-sha"

        def fake_generate(runner, case, prompt, context, *args, **kwargs):
            self.assertFalse(runner.dry_run, "dry run must not execute a model action")
            self.actions.append(case)
            runner.fixture_context = context
            return {"response_text": "fixture", "actual_prompt_tokens": 10}

        def fake_context(runner):
            requested = runner.fixture_context
            return requested - 1 if requested in self.failed_allocations else requested

        def fake_aggregation_prompt(target, chars_per_token, seed):
            self.prompt_scales.append(chars_per_token)
            return "fixture", {}

        def metadata_post(path, *args, **kwargs):
            self.assertEqual(path, "/api/show")
            return {"digest": self.digest}

        def metadata_get(path, *args, **kwargs):
            self.assertEqual(path, "/api/tags")
            return {"models": [{"name": "fixture", "digest": self.digest}]}

        for module, name, replacement in (
            (benchmark, "RUNS_DIR", self.root),
            (benchmark, "ResourceMonitor", FixtureMonitor),
            (
                benchmark, "OllamaClient",
                lambda *args: SimpleNamespace(post=metadata_post, get=metadata_get),
            ),
            (
                benchmark, "collect_environment",
                lambda config, _: {
                    "model_digest": self.digest,
                    "config_hash": benchmark.stable_hash(config),
                },
            ),
            (benchmark.signal, "signal", lambda *args: None),
            (benchmark.BenchmarkRunner, "generate", fake_generate),
            (benchmark.BenchmarkRunner, "allocated_context", fake_context),
            (benchmark.BenchmarkRunner, "unload", lambda runner: None),
            (benchmark.BenchmarkRunner, "recover_if_needed", lambda runner: None),
            (benchmark_phases_scaling, "generate_filler", lambda *args: "x" * 20),
            (benchmark_phases_tasks, "aggregation_prompt", fake_aggregation_prompt),
            (benchmark_phases_tasks, "score_aggregation", lambda *args: {"correct": True}),
        ):
            stack.enter_context(patch.object(module, name, replacement))

    def cli(self, phases, *flags, expected=0):
        argv = [
            "benchmark.py", "--config", str(self.config), "run",
            "--run-id", "case-run", "--phase", phases, *flags,
        ]
        before = len(self.actions)
        output = io.StringIO()
        with patch.object(sys, "argv", argv), contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            self.assertEqual(benchmark.main(), expected, output.getvalue())
        return self.actions[before:]

    @property
    def ledger(self):
        return self.root / "case-run" / "results.jsonl"

    @property
    def state_file(self):
        return self.root / "case-run" / "state.json"

    def state(self):
        return benchmark_io.read_json(self.state_file)

    def update_state(self, **fields):
        benchmark_io.atomic_json(self.state_file, {**self.state(), **fields})

    def record_legacy_terminal(self, phase, case_id, status, **fields):
        benchmark_io.append_jsonl(self.ledger, {
            "event": "case_end", "phase": phase, "case_id": case_id,
            "status": status, **fields,
        })

    def test_dry_preview_is_idempotent_and_the_first_formal_resume_runs_once(self):
        self.assertEqual(self.cli("allocation", "--dry-run"), [])
        planned = self.ledger.read_bytes()
        self.assertEqual(planned.count(b'"dry_run":true'), 2)
        self.assertEqual(self.cli("allocation", "--dry-run", "--resume"), [])
        self.assertEqual(self.ledger.read_bytes(), planned)
        self.assertEqual(self.cli("allocation", "--resume"), ["allocation-8192", "allocation-32768"])
        measured = self.ledger.read_bytes()
        self.assertTrue(measured.startswith(planned))
        self.assertEqual(self.cli("allocation", "--resume"), [])
        self.assertEqual(self.ledger.read_bytes(), measured)

    def test_dry_retry_neither_shadows_failure_nor_creates_a_false_allocation_bound(self):
        self.failed_allocations.add(32768)
        self.assertEqual(self.cli("allocation"), ["allocation-8192", "allocation-32768"])
        observed = self.ledger.read_bytes()
        self.assertEqual(self.cli("allocation", "--resume", "--retry-failed", "--dry-run"), [])
        mixed = self.ledger.read_bytes()
        self.assertTrue(mixed.startswith(observed))
        self.assertEqual(mixed.count(b'"dry_run":true'), 1)
        self.assertEqual(self.cli("allocation", "--resume"), [])
        self.assertEqual(self.ledger.read_bytes(), mixed)
        self.assertEqual(self.state()["allocation"], {"max_success": 8192, "min_failure": 32768})
        self.failed_allocations.clear()
        self.assertEqual(self.cli("allocation", "--resume", "--retry-failed"), ["allocation-32768"])
        recovered = self.ledger.read_bytes()
        self.assertTrue(recovered.startswith(mixed))
        self.assertEqual(self.cli("allocation", "--resume", "--retry-failed"), [])
        self.assertEqual(self.ledger.read_bytes(), recovered)

    def test_formal_aggregation_cannot_use_a_planned_only_allocation(self):
        self.assertEqual(self.cli("allocation", "--dry-run"), [])
        planned = self.ledger.read_bytes()
        self.assertEqual(self.cli("aggregation", "--resume", expected=1), [])
        self.assertEqual(self.ledger.read_bytes(), planned)
        self.assertIsNone(benchmark_phases_scaling.allocation_summary(
            self.ledger, include_planned=False
        )["max_success"])

    def test_marked_dry_skip_reopens_when_real_bounds_change_without_caching_estimate(self):
        self.failed_allocations.add(32768)
        self.cli("allocation")
        self.assertEqual(self.cli("aggregation", "--resume", "--dry-run"), [])
        skipped = benchmark_io.read_jsonl(self.ledger)[-1]
        self.assertEqual((skipped["case_id"], skipped["status"]), ("aggregation-8192", "skipped"))
        self.assertIs(skipped.get("dry_run"), True)
        self.assertNotIn("chars_per_token", self.state())
        previous = self.ledger.read_bytes()
        self.failed_allocations.clear()
        self.assertEqual(self.cli("allocation,aggregation", "--resume", "--retry-failed"), [
            "allocation-32768", "context-calibration", "aggregation-8192",
        ])
        self.assertTrue(self.ledger.read_bytes().startswith(previous))
        self.assertEqual(self.prompt_scales, [2.0])
        self.assertEqual(self.state()["chars_per_token"], 2.0)
        self.assertEqual(self.cli("allocation,aggregation", "--resume", "--dry-run"), [])
        self.assertEqual(self.state()["chars_per_token"], 2.0)

    def test_proven_dry_only_legacy_cache_promotes_to_calibration_once(self):
        self.assertEqual(self.cli("allocation,aggregation", "--dry-run"), [])
        self.assertNotIn("chars_per_token", self.state())
        self.update_state(chars_per_token=4.0)
        planned = self.ledger.read_bytes()
        self.assertEqual(self.cli("allocation,aggregation", "--resume"), [
            "allocation-8192", "allocation-32768", "context-calibration", "aggregation-8192",
        ])
        measured = self.ledger.read_bytes()
        self.assertTrue(measured.startswith(planned))
        self.assertEqual(self.state()["chars_per_token"], 2.0)
        self.assertEqual(self.cli("allocation,aggregation", "--resume"), [])
        self.assertEqual(self.ledger.read_bytes(), measured)

    def test_unmarked_history_does_not_get_reclassified_from_last_run_mode(self):
        self.cli("allocation", "--dry-run")
        self.ledger.write_bytes(b"")
        self.record_legacy_terminal("allocation", "allocation-8192", "success", observed_num_ctx=8192)
        self.record_legacy_terminal("allocation", "allocation-32768", "safety_stop")
        self.record_legacy_terminal("aggregation", "aggregation-8192", "skipped")
        self.update_state(chars_per_token=4.0, run_mode="dry_run")
        prior = self.ledger.read_bytes()
        self.assertEqual(self.cli("allocation,aggregation", "--resume", "--retry-failed"), [])
        self.assertEqual(self.ledger.read_bytes(), prior)
        self.assertEqual(self.state()["chars_per_token"], 4.0)

    def test_known_measured_calibration_can_repair_an_old_cache_without_request(self):
        self.cli("allocation")
        self.record_legacy_terminal("context", "context-calibration", "success", chars_per_token=3.25)
        self.update_state(chars_per_token=4.0)
        prior = self.ledger.read_bytes()
        self.assertEqual(self.cli("aggregation", "--resume"), ["aggregation-8192"])
        self.assertEqual(self.prompt_scales, [3.25])
        self.assertEqual(self.state()["chars_per_token"], 3.25)
        self.assertTrue(self.ledger.read_bytes().startswith(prior))

    def test_incomplete_history_is_not_proof_the_legacy_cache_was_planned(self):
        self.cli("allocation", "--dry-run")
        benchmark_io.append_jsonl(self.ledger, {
            "event": "case_start", "phase": "context", "case_id": "context-calibration",
        })
        self.update_state(chars_per_token=4.0)
        prior = self.ledger.read_bytes()
        self.assertEqual(self.cli("allocation,aggregation", "--resume"), [
            "allocation-8192", "allocation-32768", "aggregation-8192",
        ])
        self.assertTrue(self.ledger.read_bytes().startswith(prior))
        self.assertEqual(self.prompt_scales, [4.0])
        self.assertEqual(self.state()["chars_per_token"], 4.0)

    def test_completed_history_cannot_be_resumed_with_a_different_digest(self):
        self.cli("allocation", "--dry-run")
        prior = self.ledger.read_bytes()
        self.digest = "other-fixture-sha"
        self.assertEqual(self.cli("allocation", "--resume", expected=1), [])
        self.assertEqual(self.ledger.read_bytes(), prior)

    def test_history_proof_rejects_overlapping_or_malformed_attempts(self):
        self.cli("allocation", "--dry-run")
        self.assertTrue(benchmark._recorded_attempts_all_planned(self.ledger))
        prior = self.ledger.read_bytes()
        with self.ledger.open("ab") as stream:
            stream.write(b"invalid json\n")
        self.assertFalse(benchmark._recorded_attempts_all_planned(self.ledger))
        for second in ("allocation-8192", "allocation-32768"):
            with self.subTest(second=second):
                self.ledger.write_bytes(prior)
                for case_id in ("allocation-8192", second):
                    benchmark_io.append_jsonl(self.ledger, {
                        "event": "case_start", "phase": "allocation", "case_id": case_id,
                    })
                for case_id in (second, "allocation-8192"):
                    benchmark_io.append_jsonl(self.ledger, {
                        "event": "case_end", "phase": "allocation", "case_id": case_id, "dry_run": True,
                    })
                self.assertFalse(benchmark._recorded_attempts_all_planned(self.ledger))


if __name__ == "__main__":
    unittest.main()
