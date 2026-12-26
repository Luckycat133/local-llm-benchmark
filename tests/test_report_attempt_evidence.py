import contextlib
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts.benchmark import benchmark, benchmark_io, report


FIXTURE_DIGEST = "a123b456c789d0ef" * 4
OTHER_DIGEST = "f765e432d109c8ba" * 4


class OfflineMonitor:
    reason = None

    def __init__(self, *args):
        pass

    def start(self):
        return self

    def stop(self):
        return []


class ReportAttemptEvidenceTest(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.runs = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(patch.object(report, "RUNS", self.runs))
        stack.enter_context(patch.object(benchmark, "ResourceMonitor", OfflineMonitor))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))

    def runner(self, name, mode="full", digest=FIXTURE_DIGEST):
        root = self.runs / name
        root.mkdir()
        benchmark_io.atomic_json(root / "environment.json", {"model_digest": digest})
        runner = object.__new__(benchmark.BenchmarkRunner)
        runner.paths = SimpleNamespace(results=root / "results.jsonl", state=root / "state.json")
        runner.config = {}
        runner.completed = set()
        runner.client = None
        runner.stop_requested = runner.capture_screen = runner.smoke = False
        runner.dry_run = mode == "dry_run"
        runner.state = {"run_mode": mode, "run_status": "running"}
        runner._save_state()
        return root, runner

    def resume(self, runner, mode):
        with patch.object(benchmark, "OllamaClient", return_value=None), patch.object(
            benchmark.signal, "signal"
        ):
            resumed = benchmark.BenchmarkRunner(
                {"ollama_host": "synthetic", "ollama_port": 1, "request_timeout_seconds": 1},
                runner.paths, dry_run=mode == "dry_run", smoke=False, capture_screen=False,
                retry_failed=True,
            )
        resumed._save_state(run_mode=mode, run_status="in_progress")
        return resumed

    def case(self, runner, case_id, action, phase="output"):
        return runner._case(phase, case_id, {"output_cap": 4096}, action)

    def report_cli(self, primary, *includes):
        argv = ["report.py", "--run-id", primary.name]
        for source in includes:
            argv += ["--include-run", source.name if isinstance(source, Path) else source]
        inputs = [
            root / name
            for root in (primary, *(self.runs / source for source in includes))
            for name in ("environment.json", "state.json", "results.jsonl")
            if (root / name).exists()
        ]
        before = {path: path.read_bytes() for path in inputs}
        with patch.object(sys, "argv", argv), patch.object(
            report, "generate_charts", return_value=[]
        ) as charts:
            self.assertEqual(report.main(), 0)
        self.assertEqual({path: path.read_bytes() for path in inputs}, before)
        return (
            (primary / "REPORT.md").read_text(encoding="utf-8"),
            (primary / "VIDEO_NOTES.md").read_text(encoding="utf-8"),
            charts.call_args.args[1],
        )

    def test_score_cards_and_chart_count_only_explicit_boolean_judgments(self):
        root, runner = self.runner("typed-scores")
        for phase, field, key in (("reasoning", "quality_score", "correct"),
                                  ("stability", "retrieval", "full_pass")):
            for n, result in enumerate((True, False, "false", "no", 1, {}, None)):
                score = {} if result is None else {field: {key: result}}
                self.case(runner, f"{phase}-{n}", lambda _, v=score: v, phase=phase)
        md, _, events = self.report_cli(root)
        from scripts.benchmark.report_charts import summary_measurements
        chart = summary_measurements(events)
        for label, measured in (("推理题正确率", chart[0]), ("最高档稳定性通过率", chart[-1])):
            with self.subTest(label=label):
                self.assertEqual(measured, 50)
                self.assertIn(f"{label}：**50%**", md)

    def test_unscored_quality_is_not_zero_percent_or_a_report_failure(self):
        for n, record in enumerate(({}, {"quality_score": None, "retrieval": []})):
            root, runner = self.runner(f"unscored-{n}")
            for phase in ("reasoning", "stability"):
                self.case(runner, f"{phase}-unscored", lambda _, v=record: v, phase=phase)
            md, _, _ = self.report_cli(root)
            for label in ("推理题正确率", "最高档稳定性通过率"):
                self.assertIn(f"{label}：**N/A**", md)

    def test_include_run_requires_recorded_digests_on_both_runs(self):
        for index, (primary_digest, secondary_digest) in enumerate([
            (None, OTHER_DIGEST),
            (FIXTURE_DIGEST, None),
            (None, None),
            (" \t ", OTHER_DIGEST),
            ("Unknown", "unknown"),
            (17, 17),
            ("sha256:" + "4" * 63, "sha256:" + "4" * 63),
            ("sha256:" + "4" * 65, "sha256:" + "4" * 65),
            ("sha256:" + "g" * 64, "sha256:" + "g" * 64),
            ("sha512:" + FIXTURE_DIGEST, "sha512:" + FIXTURE_DIGEST),
        ]):
            with self.subTest(primary=primary_digest, included=secondary_digest):
                primary, runner = self.runner(f"primary-{index}", digest=primary_digest)
                self.case(runner, "a", lambda _: {"actual_output_tokens": 4096})
                included, runner = self.runner(f"included-{index}", digest=secondary_digest)
                self.case(runner, "b", lambda _: {"actual_output_tokens": 32768})
                existing_report = primary / "REPORT.md"
                existing_report.write_text("existing report\n", encoding="utf-8")
                argv = ["report.py", "--run-id", primary.name, "--include-run", included.name]
                with patch.object(sys, "argv", argv), patch.object(report, "generate_charts") as charts:
                    with self.assertRaisesRegex(SystemExit, "缺少可核验的模型 digest"):
                        report.main()
                    charts.assert_not_called()
                self.assertEqual(existing_report.read_text(encoding="utf-8"), "existing report\n")

    def test_include_run_still_rejects_distinct_recorded_digests(self):
        primary, _ = self.runner("model-a", digest=FIXTURE_DIGEST)
        included, _ = self.runner("model-b", digest=f"sha256:{OTHER_DIGEST}")
        with self.assertRaisesRegex(SystemExit, "不能合并不同模型 digest"):
            report.combined_rows(primary, [included.name])

    def test_real_cli_rejects_placeholder_digests_before_writing_any_report(self):
        for index, digest in enumerate(("N/A", "sha256:", "sha256:3af9bec02c41")):
            with self.subTest(digest=digest):
                primary, runner = self.runner(f"cli-primary-{index}", digest=digest)
                self.case(runner, "matching-primary", lambda _: {"actual_output_tokens": 4096})
                included, runner = self.runner(f"cli-included-{index}", digest=digest)
                self.case(runner, "unrelated-included", lambda _: {"actual_output_tokens": 32768})
                for root, model in ((primary, "fixture-model-a"), (included, "fixture-model-b")):
                    benchmark_io.atomic_json(
                        root / "environment.json", {"model_digest": digest, "config": {"model": model}}
                    )
                previous = {primary / name: b"existing report\n" for name in ("REPORT.md", "VIDEO_NOTES.md")}
                for path, content in previous.items():
                    path.write_bytes(content)
                result = subprocess.run(
                    [sys.executable, "-X", "utf8", report.__file__, "--run-id", str(primary),
                     "--include-run", str(included)],
                    capture_output=True, text=True, encoding="utf-8", timeout=30, check=False,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("缺少可核验的模型 digest", result.stderr)
                self.assertEqual({path: path.read_bytes() for path in previous}, previous)
                self.assertFalse((primary / "charts").exists())

    def test_include_run_accepts_same_sha256_despite_case_whitespace_and_prefix(self):
        primary, runner = self.runner("bare", digest=FIXTURE_DIGEST)
        self.case(runner, "primary", lambda _: {"actual_output_tokens": 4096})
        included, runner = self.runner("prefixed", digest=f"  SHA256:{FIXTURE_DIGEST.upper()} \t")
        self.case(runner, "included", lambda _: {"actual_output_tokens": 32768})
        md, _, data = self.report_cli(primary, included)
        self.assertIn("最大成功连续输出：**32.0K tokens**", md)
        self.assertEqual([(row["source_run"], row["case_id"]) for row in data],
                         [(primary.name, "primary"), (included.name, "included")])

    def test_distinct_path_spellings_do_not_duplicate_one_legacy_run(self):
        local, runner = self.runner("same-legacy-run", digest=None)
        self.case(runner, "one-measurement", lambda _: {"actual_output_tokens": 4096})
        (self.runs / "empty-sibling").mkdir()
        md, _, data = self.report_cli(local, "empty-sibling/../same-legacy-run", local)
        self.assertIn("最大成功连续输出：**4.0K tokens**", md)
        self.assertEqual([(row["source_run"], row["case_id"]) for row in data],
                         [(local.name, "one-measurement")])

    def test_symlink_alias_of_included_run_does_not_duplicate_results(self):
        primary, runner = self.runner("primary-run")
        self.case(runner, "primary", lambda _: {"actual_output_tokens": 4096})
        included, runner = self.runner("included-run")
        self.case(runner, "included", lambda _: {"actual_output_tokens": 32768})
        alias = self.runs / "other-name-for-included"
        alias.symlink_to(included, target_is_directory=True)
        _, _, data = self.report_cli(primary, included, alias)
        self.assertEqual([(row["source_run"], row["case_id"]) for row in data],
                         [(primary.name, "primary"), (included.name, "included")])

    def test_same_run_duplicate_include_keeps_legacy_single_run_supported(self):
        local, runner = self.runner("same-run", digest=None)
        self.case(runner, "fixture-a", lambda _: {"actual_output_tokens": 4096})
        md, _, data = self.report_cli(local, local)
        self.assertIn("最大成功连续输出：**4.0K tokens**", md)
        self.assertEqual([row["case_id"] for row in data], ["fixture-a"])

    def test_dry_writer_plan_never_becomes_measured_success(self):
        root, runner = self.runner("plan", "dry_run")
        row = self.case(runner, "stability-plan", lambda _: self.fail("dry-run requested a model"))
        self.assertEqual((row["status"], row["dry_run"]), ("success", True))
        runner._save_state(run_status="complete")
        md, video, data = self.report_cli(root)
        self.assertIn("计划（未请求）", md)
        self.assertIn("| output | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |", md)
        self.assertIn("最大成功连续输出：**未测得 tokens**", md)
        self.assertIn("账本流程状态：`complete`", md)
        self.assertIn("未记录成功测量", video)
        self.assertNotIn("stability-plan — success", video)
        self.assertEqual(data, [])

    def test_mixed_report_keeps_observed_output_in_both_directions(self):
        actual, runner = self.runner("measured")
        self.case(runner, "actual", lambda _: {"actual_output_tokens": 2048})
        actual_end = report.rows(runner.paths.results)[-1]
        planned, runner = self.runner("plan", "dry_run")
        self.case(runner, "plan", lambda _: self.fail("dry-run requested a model"))
        for primary, other in ((actual, planned), (planned, actual)):
            with self.subTest(primary=primary.name):
                md, video, data = self.report_cli(primary, other)
                self.assertIn("含 DRY-RUN", md)
                self.assertIn("| output | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |", md)
                self.assertIn("最大成功连续输出：**2.0K tokens**", md)
                self.assertIn("最大成功连续输出：2.0K", video)
                self.assertEqual(data, [{"source_run": actual.name, **actual_end}])

    def test_resume_with_new_mode_preserves_earlier_case_provenance(self):
        root, runner = self.runner("resumed", "formal")
        self.case(runner, "actual", lambda _: {"actual_output_tokens": 2048})
        runner.dry_run = True
        runner._save_state(run_mode="dry_run")
        self.case(runner, "plan", lambda _: self.fail("dry-run requested a model"))
        for final_mode in ("dry_run", "formal"):
            with self.subTest(final_mode=final_mode):
                runner._save_state(run_mode=final_mode, run_status="complete")
                md, _, data = self.report_cli(root)
                self.assertIn("最大成功连续输出：**2.0K tokens**", md)
                self.assertIn("| output | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |", md)
                self.assertEqual([row["case_id"] for row in data], ["actual"])

    def test_row_flag_excludes_plan_even_without_state(self):
        root, runner = self.runner("legacy", "dry_run")
        self.case(runner, "plan", lambda _: self.fail("dry-run requested a model"))
        runner.paths.state.unlink()
        md, _, data = self.report_cli(root)
        self.assertIn("| output | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |", md)
        self.assertEqual(data, [])

    def test_interrupted_terminal_is_not_success_or_a_silent_zero(self):
        root, runner = self.runner("explicit-stop")

        def stop(_):
            raise benchmark.Interrupted("fixture stop")

        with self.assertRaises(benchmark.Interrupted):
            self.case(runner, "explicit-stop", stop)
        runner._save_state(run_status="interrupted")
        md, video, _ = self.report_cli(root)
        self.assertIn("| output | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 |", md)
        self.assertIn("账本流程状态：`interrupted`", md)
        self.assertIn("explicit-stop — interrupted", video)
        self.assertNotIn("尚无失败或稳定性事件", video)

    def test_unmatched_retry_start_preserves_last_observed_terminal(self):
        root, runner = self.runner("hard-stop")
        self.case(runner, "retry", lambda _: {"status": "failed"})
        runner.completed.remove("retry")

        def stop(_):
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            self.case(runner, "retry", stop)
        self.assertEqual(
            [row["event"] for row in report.rows(runner.paths.results)],
            ["case_start", "case_end", "case_start"],
        )
        # The existing terminal-only helper still exposes the last recorded end.
        self.assertEqual([row["status"] for row in report.terminal_rows(root)], ["failed"])
        md, video, _ = self.report_cli(root)
        self.assertIn("| output | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |", md)
        self.assertIn("retry — unfinished", video)
        self.assertIn("retry — failed", video)

    def test_dry_retry_failed_preserves_preceding_real_failure_boundary(self):
        root, runner = self.runner("dry-retry", "formal")
        runner._case("allocation", "allocation-8192", {"requested_num_ctx": 8192},
                     lambda _: {"observed_num_ctx": 8192})
        runner._case("allocation", "allocation-32768", {"requested_num_ctx": 32768},
                     lambda _: {"status": "failed"})
        resumed = self.resume(runner, "dry_run")
        self.assertEqual(resumed.completed, {"allocation-8192"})
        plan = resumed._case(
            "allocation", "allocation-32768", {"requested_num_ctx": 32768},
            lambda _: self.fail("dry-run retried a model"),
        )
        self.assertIs(plan["dry_run"], True)
        md, _, data = self.report_cli(root)
        self.assertIn("最大成功 KV 分配：**8.0K**", md)
        self.assertIn("最小失败 KV 分配：**32.0K**", md)
        self.assertIn("| allocation | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 1 |", md)
        self.assertEqual([row["status"] for row in data], ["success", "failed"])

    def test_later_observed_terminal_supersedes_earlier_real_and_plan(self):
        root, runner = self.runner("later-observed")
        self.case(runner, "retried", lambda _: {"status": "failed"})
        resumed = self.resume(runner, "dry_run")
        self.case(resumed, "retried", lambda _: self.fail("dry-run requested a model"))
        # Supply a later real observation to test report precedence only. This
        # does not assert that the unmodified resume rules reopen dry successes.
        resumed.completed.remove("retried")
        resumed.dry_run = False
        resumed._save_state(run_mode="formal", run_status="in_progress")
        self.case(resumed, "retried", lambda _: {"actual_output_tokens": 4096})
        md, _, data = self.report_cli(root)
        self.assertIn("最大成功连续输出：**4.0K tokens**", md)
        self.assertIn("| output | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |", md)
        self.assertEqual([row["status"] for row in data], ["success"])

    def test_final_retry_replaces_prior_failure_preserving_supporting_events(self):
        root, runner = self.runner("recovered")
        self.case(runner, "recovered", lambda _: {"status": "failed"})
        runner.completed.remove("recovered")
        benchmark_io.append_jsonl(runner.paths.results, {
            "event": "power_sample", "case_id": "recovered", "average_power_watts": 8,
        })
        self.case(runner, "recovered", lambda _: {"actual_output_tokens": 4096})
        benchmark_io.append_jsonl(runner.paths.results, {
            "event": "case_annotation", "case_id": "recovered",
            "classification": "recovery_reprefill_second_cold", "n_prompt_tokens_cache": 123,
        })
        md, _, data = self.report_cli(root)
        self.assertIn("| output | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |", md)
        self.assertIn("最大成功连续输出：**4.0K tokens**", md)
        self.assertIn("恢复后重新预填充", md)
        self.assertEqual(
            [row["event"] for row in data], ["power_sample", "case_end", "case_annotation"]
        )

    def test_empty_interrupted_run_does_not_invent_an_attempt(self):
        root, runner = self.runner("empty")
        runner._save_state(run_status="interrupted")
        runner.paths.results.write_text("", encoding="utf-8")
        md, video, data = self.report_cli(root)
        self.assertIn("账本流程状态：`interrupted`", md)
        self.assertNotIn("| output |", md)
        self.assertIn("未记录成功测量", video)
        self.assertEqual(data, [])


if __name__ == "__main__":
    unittest.main()
