"""Offline SPEED-Bench CLI regression: selected IDs, legacy evidence and paired journals."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from scripts.benchmark import speedbench


class SpeedBenchIdentityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / "selected.jsonl"
        self.run = self.root / "runs" / "fixture"
        self.config = self.run / "configuration.json"
        self.questions = [
            {"question_id": 0, "category": "math", "sub_category": "sum", "turns": ["一加一"]},
            {"question_id": "b", "category": "coding", "turns": ["second"]},
        ]
        self.turn = {
            "content": "synthetic", "finish_reason": "stop", "prompt_tokens": 8, "output_tokens": 1,
            "processed_prompt_tokens": 3, "cached_tokens": 5, "prefill_seconds": 0.5,
            "decode_seconds": 1, "wall_seconds": 1.5, "ttft_seconds": 0.5,
            "acceptance_length": 1, "draft_acceptance_rate": 0,
        }
        self.patch("ROOT", self.root)
        self.patch("resource_snapshot", return_value={})
        self.ready = self.patch("check_backend_ready", return_value={"ready": True})
        self.stream = self.patch("stream_ollama_chat_turn", return_value=self.turn)
        self.llama = self.patch("stream_llama_server_chat_turn", return_value=self.turn)

    def patch(self, *args, **kwargs):
        patcher = patch.object(speedbench, *args, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def cli(self, rows, *flags):
        if rows is not None:
            self.data.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        with redirect_stdout(io.StringIO()) as output:
            code = speedbench.main(["--run-id", "fixture", "--dataset-path", str(self.data), *flags])
        self.assertEqual(code, 0)
        return json.loads(output.getvalue())

    def interrupt(self, *, legacy=False, backend="ollama"):
        stream = self.llama if backend == "llama-server" else self.stream
        stream.side_effect = [self.turn, KeyboardInterrupt()]
        with self.assertRaises(KeyboardInterrupt):
            self.cli(self.questions, "--backend", backend)
        self.assertEqual(json.loads((self.run / "state.json").read_bytes())["completed_count"], 1)
        stream.side_effect = None
        self.stream.reset_mock()
        self.llama.reset_mock()
        self.ready.reset_mock()
        if legacy:
            config = json.loads(self.config.read_bytes())
            config.pop("request_set_sha256", None)
            config.pop("keep_alive", None)
            self.config.write_text(json.dumps(config), encoding="utf-8")

    def reject(self, rows, error, *flags):
        # A broken baseline must not contaminate the next negative control.
        self.ready.reset_mock()
        self.stream.reset_mock()
        self.llama.reset_mock()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            if self.run.exists():
                shutil.copytree(self.run, root / "runs" / "fixture")

            def snapshot():
                return {p: p.read_bytes() if p.is_file() else None for p in root.rglob("*")}

            before = snapshot()
            with patch.object(speedbench, "ROOT", root), self.assertRaisesRegex(ValueError, error):
                self.cli(rows, *flags)
            self.ready.assert_not_called()
            self.stream.assert_not_called()
            self.llama.assert_not_called()
            self.assertEqual(snapshot(), before)

    def test_duplicate_keys_are_rejected_before_starting(self):
        for qid in ("a", 0, 7):
            with self.subTest(qid=qid):
                a, b = self.questions
                self.reject([dict(a, question_id=qid), dict(b, question_id=str(qid))], "Duplicate selected")
                self.assertFalse(self.run.exists())

    def test_empty_key_cannot_create_an_unresumable_journal(self):
        self.reject([dict(self.questions[0], question_id="")], "Empty selected")

    def test_only_selected_rows_count_and_plan_does_not_read_a_dataset(self):
        self.assertEqual(self.cli(None, "--plan")["network_requests"], 0)
        self.ready.assert_not_called()
        self.assertFalse(self.run.exists())
        a, b = self.questions
        one = self.cli([a, dict(b, question_id="0")], "--categories", "math")
        self.assertEqual(one["state"]["completed_count"], 1)

    def test_stratified_sample_limit_ignores_a_later_duplicate(self):
        a, b = self.questions
        one = self.cli([a, dict(b, question_id="0")], "--num-samples", "1")
        self.assertEqual(one["specbench"]["completed_requests"], 1)

    def test_turn_cap_cannot_convert_selected_strings_or_mapping_keys_to_prompts(self):
        a, b = self.questions
        for turns in ("一加一", {"一": "加一"}):
            with self.subTest(turns=turns):
                self.reject([a, dict(b, turns=turns)], "Invalid selected SPEED-Bench turns.*'b'", "--max-turns", "1")

    def test_capped_resume_rejects_a_string_matching_the_recorded_first_turn(self):
        a = self.questions[0]
        self.cli([dict(a, turns=["一", "old"])], "--max-turns", "1")
        self.reject([dict(a, turns="一加一")], "Invalid selected SPEED-Bench turns", "--resume", "--max-turns", "1")

    def test_turn_cap_still_ignores_unselected_rows_and_unused_suffixes(self):
        a, b = self.questions
        flags = ("--max-turns", "1", "--num-samples", "1")
        self.cli([dict(a, turns=["一加一", "old"]), dict(b, turns="ignored")], *flags)
        recorded = json.loads((self.run / "specbench_responses.jsonl").read_bytes())
        self.assertEqual(recorded["turns"], ["一加一"])
        self.stream.reset_mock()
        self.cli([dict(a, turns=["一加一", "new"]), b], *flags, "--resume")
        self.stream.assert_not_called()

    def test_legacy_conflicts_never_change_the_run(self):
        self.interrupt(legacy=True)
        a, b = self.questions
        for key, value in (("turns", ["new"]), ("category", "other"), ("sub_category", "diff"),
                           ("question_id", "renamed")):
            with self.subTest(key=key):
                self.reject([{**a, key: value}, b], key, "--resume")
        self.reject([a, dict(b, question_id="0")], "Duplicate selected", "--resume")

    def test_legacy_can_resume_pending_work_without_backfilling_identity(self):
        self.interrupt(legacy=True)
        saved = self.config.read_bytes()
        a, b = self.questions
        result = self.cli([a, dict(b, turns=["new pending"])], "--resume")
        self.assertEqual(result["state"]["completed_count"], 2)
        self.stream.assert_called_once()
        self.assertEqual(self.config.read_bytes(), saved)
        self.assertNotIn("request_set_sha256", json.loads(saved))
        self.assertEqual(result["timing"]["Prefill Tokens Per Second"]["mean"], 6)

    def test_legacy_missing_optional_response_fields_is_not_a_conflict(self):
        self.interrupt(legacy=True)
        path = self.run / "specbench_responses.jsonl"
        row = json.loads(path.read_bytes())
        del row["category"], row["turns"]
        path.write_text(json.dumps(row) + "\n", encoding="utf-8")
        self.assertEqual(self.cli(self.questions, "--resume")["state"]["completed_count"], 2)
        self.stream.assert_called_once()

    def test_new_runs_bind_pending_input_and_experiment_but_ignore_formatting(self):
        self.interrupt()
        a, b = self.questions
        self.reject([a, dict(b, turns=["new pending"])], "request_set_sha256", "--resume")
        self.reject([a, dict(b, question_id="0")], "Duplicate selected", "--resume")
        self.reject(self.questions, "model", "--model", "other", "--resume")
        self.data.write_text("".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n"
                                     for row in self.questions), encoding="utf-8")
        self.assertEqual(self.cli(None, "--resume")["state"]["completed_count"], 2)
        self.stream.assert_called_once()

    def test_journal_integrity_is_checked_before_preflight(self):
        self.interrupt()
        response = self.run / "specbench_responses.jsonl"
        results = self.run / "results.jsonl"
        for path, content in ((response, b""), (response, response.read_bytes() * 2),
                              (response, response.read_bytes() + b'{"question_id":"unknown"}\n'),
                              (results, results.read_bytes() * 2), (results, b'{"event":')):
            with self.subTest(path=path.name, size=len(content)):
                old = path.read_bytes()
                path.write_bytes(content)
                self.reject(self.questions, "Cannot resume|Expecting value", "--resume")
                path.write_bytes(old)


    def test_unterminated_physical_line_never_appends_to_either_journal(self):
        self.interrupt()
        for name in ("results.jsonl", "specbench_responses.jsonl"):
            p = self.run / name
            complete = p.read_bytes()
            for suffix in (b"", b"\r", b"\n "):
                with self.subTest(name=name, suffix=suffix):
                    p.write_bytes(complete[:-1] + suffix)
                    self.reject(self.questions, "missing final LF", "--resume")
                    p.write_bytes(complete)

    def test_crlf_and_missing_nonessential_legacy_evidence_resume(self):
        self.interrupt(legacy=True)
        self.turn["content"] = ""
        for name in ("results.jsonl", "specbench_responses.jsonl"):
            p = self.run / name
            rows = [json.loads(line) for line in p.read_bytes().splitlines()]
            for row in rows:
                if name == "results.jsonl":
                    for key in ("sub_category", "turns_count", "decode_tok_s", "prefill_tok_s",
                                "decode_seconds", "prefill_seconds", "cached_tokens"):
                        row.pop(key, None)
                else:
                    row.pop("category")
                    row.pop("turns")
                    row["choices"][0]["turns"][0] = ""
            p.write_bytes(b"".join(json.dumps(row).encode() + b"\r\n" for row in rows))
        saved = {p.name: p.read_bytes() for p in self.run.glob("*.jsonl")}
        self.assertEqual(self.cli(self.questions, "--resume")["state"]["completed_count"], 2)
        self.stream.assert_called_once()
        for p in self.run.glob("*.jsonl"):
            self.assertTrue(p.read_bytes().startswith(saved[p.name]))
            self.assertEqual(len([json.loads(line) for line in p.read_bytes().splitlines()]),
                             5 if p.name == "results.jsonl" else 2)

    def test_fingerprint_does_not_vouch_for_current_answer_or_result_content(self):
        self.interrupt()
        for name, mutations in [
            ("specbench_responses.jsonl", (
                ("turns", ["wrong"]), ("category", "other"), ("turns", None), ("category", None),
            )),
            ("results.jsonl", (
                ("category", "other"), ("sub_category", "other"), ("turns_count", 50),
            )),
        ]:
            p = self.run / name
            original = p.read_bytes()
            for key, value in mutations:
                with self.subTest(name=name, key=key, value=value):
                    rows = [json.loads(line) for line in original.splitlines()]
                    if value is None:
                        rows[0].pop(key)
                    elif name == "results.jsonl":
                        next(row for row in rows if row.get("status") == "ok")[key] = value
                    else:
                        rows[0][key] = value
                    p.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
                    self.reject(self.questions, key, "--resume")
                    p.write_bytes(original)

    def test_both_new_and_legacy_logs_require_answer_payload(self):
        self.interrupt()
        p = self.run / "specbench_responses.jsonl"
        current = self.config.read_bytes()
        original = p.read_bytes()
        for legacy in (False, True):
            if legacy:
                config = json.loads(current)
                del config["request_set_sha256"]
                self.config.write_text(json.dumps(config), encoding="utf-8")
            for choices in (None, [], {}, [{"index": 1, "turns": ["v"]}], [{"index": False, "turns": ["v"]}],
                            [{"index": 0, "turns": []}], [{"index": 0, "turns": [123]}],
                            [{"index": 0, "turns": ["v", "extra"]}]):
                with self.subTest(legacy=legacy, choices=choices):
                    response = json.loads(original)
                    if choices is None:
                        response.pop("choices")
                    else:
                        response["choices"] = choices
                    p.write_text(json.dumps(response) + "\n", encoding="utf-8")
                    self.reject(self.questions, "choices", "--resume")
            p.write_bytes(original)

    def test_preflight_checks_all_report_inputs_not_just_journal_ids(self):
        self.interrupt()
        p = self.run / "results.jsonl"
        original = p.read_bytes()
        for field in ("output_tokens", "prompt_tokens", "wall_seconds", "ttft_seconds",
                      "acceptance_length", "draft_acceptance_rate", "category"):
            with self.subTest(missing=field):
                rows = [json.loads(line) for line in original.splitlines()]
                next(row for row in rows if row.get("status") == "ok").pop(field)
                p.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
                self.reject(self.questions, field, "--resume")
        for field, value in (("output_tokens", True), ("prompt_tokens", -1), ("wall_seconds", 10**400),
                             ("ttft_seconds", None), ("decode_seconds", None), ("decode_tok_s", "zero"),
                             ("prefill_tok_s", float("nan")), ("acceptance_length", float("inf"))):
            with self.subTest(field=field, value=value):
                rows = [json.loads(line) for line in original.splitlines()]
                next(row for row in rows if row.get("status") == "ok")[field] = value
                p.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
                self.reject(self.questions, field, "--resume")

    def test_journals_cannot_forget_recorded_progress_but_state_can_lag(self):
        self.interrupt()
        for name in ("results.jsonl", "specbench_responses.jsonl"):
            (self.run / name).write_bytes(b"")
        self.reject(self.questions, "state.json.*completed_count", "--resume")
        state = self.run / "state.json"
        state.write_text(json.dumps({"completed_count": 0}), encoding="utf-8")
        self.assertEqual(self.cli(self.questions, "--resume")["state"]["completed_count"], 2)
        self.assertEqual(self.stream.call_count, 2)
        self.ready.reset_mock()
        self.stream.reset_mock()
        state.write_text(json.dumps({"completed_count": 1}), encoding="utf-8")
        self.assertEqual(self.cli(self.questions, "--resume")["state"]["completed_count"], 2)
        self.stream.assert_not_called()

    def test_selected_prompt_and_category_shapes_are_checked_before_writing(self):
        a, b = self.questions
        for field, value in (("category", None), ("turns", "a raw string"), ("turns", [1, 2])):
            with self.subTest(field=field, value=value):
                self.reject([dict(a, **{field: value}), b], field)
                self.assertFalse(self.run.exists())

    def test_earliest_default_batch_snapshot_resumes_but_new_override_does_not(self):
        self.interrupt(legacy=True)
        old = json.loads(self.config.read_bytes())
        del old["num_batch"]
        self.config.write_text(json.dumps(old), encoding="utf-8")
        saved = self.config.read_bytes()
        self.reject(self.questions, "num_batch", "--num-batch", "8", "--resume")
        self.assertEqual(self.cli(self.questions, "--resume")["state"]["completed_count"], 2)
        self.assertEqual(self.config.read_bytes(), saved)
        self.stream.assert_called_once()

    def update_completed_result(self, **changes):
        path = self.run / "results.jsonl"
        rows = [json.loads(line) for line in path.read_bytes().splitlines()]
        result = next(r for r in rows if r.get("event") == "request_end" and r.get("status") == "ok")
        result.update(changes)
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def test_cached_inclusive_history_is_rejected_in_legacy_or_fingerprinted_runs(self):
        for legacy in (False, True):
            with self.subTest(legacy=legacy), tempfile.TemporaryDirectory() as directory:
                saved = self.root, self.run, self.config, self.data
                self.root = Path(directory)
                self.run = self.root / "runs" / "fixture"
                self.config = self.run / "configuration.json"
                self.data = self.root / "selected.jsonl"
                try:
                    with patch.object(speedbench, "ROOT", self.root):
                        self.interrupt(legacy=legacy, backend="llama-server")
                        self.update_completed_result(prefill_tok_s=16.0)  # 8 / .5, not (8 - 5) / .5
                        self.reject(self.questions, "prefill_tok_s.*includes cached", "--backend", "llama-server", "--resume")
                        self.update_completed_result(prompt_tokens=1000000001, cached_tokens=1,
                                                     prefill_seconds=.25, prefill_tok_s=4000000004.0)
                        self.reject(self.questions, "prefill_tok_s.*includes cached", "--backend", "llama-server", "--resume")
                finally:
                    self.root, self.run, self.config, self.data = saved

    def test_completed_run_cannot_regenerate_a_provably_mixed_prefill_report(self):
        self.cli(self.questions, "--backend", "llama-server")
        self.update_completed_result(cached_tokens=8, prefill_tok_s=16.0)  # Old all-cache result.
        self.reject(self.questions, "prefill_tok_s.*includes cached", "--backend", "llama-server", "--resume")

    def test_prefill_detection_preserves_valid_zero_or_unprovable_history(self):
        self.interrupt(legacy=True, backend="llama-server")
        for fields in (
            {"cached_tokens": 0, "prefill_tok_s": 16.0},
            {"cached_tokens": 8, "prefill_tok_s": 0.0},   # Modern all-cache, not legacy.
            {"prefill_seconds": 0.0, "prefill_tok_s": None},
            {"prefill_seconds": None, "prefill_tok_s": None},
            {"prefill_seconds": .5, "cached_tokens": None, "prefill_tok_s": 16.0},
            {"prefill_seconds": .5, "prefill_tok_s": 15.9999},  # Never infer from near equality.
            {"prompt_tokens": 9007199254740990, "cached_tokens": 1, "prefill_seconds": .1,
             "prefill_tok_s": 9.007199254740989e16},  # Both quotients collapse to the same float.
            {"prompt_tokens": 8, "cached_tokens": 5, "prefill_seconds": 5e-324, "prefill_tok_s": 16.0},
            {"prefill_seconds": 10**400, "prefill_tok_s": 16.0},   # Unusable optional evidence.
        ):
            with self.subTest(fields=fields), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                run = root / "runs" / "fixture"
                shutil.copytree(self.run, run)
                saved = self.run
                self.run = run
                self.llama.reset_mock()
                try:
                    self.update_completed_result(**fields)
                    config = (run / "configuration.json").read_bytes()
                    with patch.object(speedbench, "ROOT", root):
                        result = self.cli(self.questions, "--backend", "llama-server", "--resume")
                    self.assertEqual(result["state"]["completed_count"], 2)
                    self.llama.assert_called_once()
                    self.assertEqual((run / "configuration.json").read_bytes(), config)
                finally:
                    self.run = saved

    def test_does_not_infer_llama_server_prefill_semantics_for_ollama_or_failed_rows(self):
        self.interrupt()
        self.update_completed_result(prefill_tok_s=16.0)
        self.assertEqual(self.cli(self.questions, "--resume")["state"]["completed_count"], 2)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(speedbench, "ROOT", root):
                self.cli(self.questions, "--backend", "llama-server")
                self.llama.reset_mock()
                p = root / "runs" / "fixture" / "results.jsonl"
                with p.open("ab") as stream:
                    stream.write(b'{"event":"request_end","status":"error","prompt_tokens":8,'
                                 b'"cached_tokens":5,"prefill_seconds":0.5,"prefill_tok_s":16.0}\n')
                self.assertEqual(self.cli(self.questions, "--backend", "llama-server", "--resume")["state"]["completed_count"], 2)
                self.llama.assert_not_called()


    def test_resume_rejects_negative_metrics_before_retry_and_report_writes(self):
        self.interrupt()
        path = self.run / "results.jsonl"
        original = path.read_bytes()
        for field in ("wall_seconds", "ttft_seconds", "decode_seconds",
                      "prefill_tok_s", "decode_tok_s", "acceptance_length",
                      "draft_acceptance_rate"):
            with self.subTest(field=field):
                rows = [json.loads(line) for line in original.splitlines()]
                next(row for row in rows if row.get("status") == "ok")[field] = -0.25
                path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
                self.reject(self.questions, f"invalid {field}", "--resume")
        path.write_bytes(original)
        self.assertEqual(self.cli(self.questions, "--resume")["state"]["completed_count"], 2)
