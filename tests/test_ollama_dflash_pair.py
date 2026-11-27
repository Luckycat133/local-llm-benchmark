"""Offline protocol/state tests; never load weights or contact a real server."""
import argparse
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("pair", Path(__file__).parents[1] / "scripts/benchmark/ollama_dflash_pair.py")
pair = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pair)


def terminal(on=False):
    return {"stop": True, "content": "", "tokens_evaluated": 8000,
            "stop_type": "eos", "timings": {"prompt_n": 8000, "prompt_ms": 10000,
            "predicted_n": 10, "predicted_ms": 100 if on else 200,
            "cache_n": 0, "draft_n": 12 if on else 0, "draft_n_accepted": 8 if on else 0}}


def stream(on=False):
    return io.BytesIO(b'data: {"content":"READY", "stop":false}\n\n' +
                      b'data: ' + json.dumps(terminal(on)).encode() + b'\n\ndata: [DONE]\n')


class PairTests(unittest.TestCase):
    def test_plan_is_offline(self):
        with patch.object(pair, "http", side_effect=AssertionError("network")), patch.object(pair, "command", side_effect=AssertionError("process")), contextlib.redirect_stdout(io.StringIO()) as output:
            pair.run(argparse.Namespace(plan=True, seed=123, output_tokens=512, target_prompt_tokens=8192))
        self.assertEqual(json.loads(output.getvalue())["network_requests"], 0)

    def test_terminal_required_and_ttft_is_streamed(self):
        result = pair.parse_stream(stream(), 10, clock=lambda: 12)
        self.assertEqual(result[0], "READY")
        self.assertEqual(result[3], 2)
        with self.assertRaisesRegex(ValueError, "without terminal"):
            pair.parse_stream([b'data: {"content":"partial"}\n'], 10, clock=lambda: 12)

    def test_independent_score_rejects_extra_or_missing_lines(self):
        self.assertTrue(pair.score_output("READY\n", "READY")["passed"])
        self.assertFalse(pair.score_output("I think READY", "READY")["passed"])
        self.assertFalse(pair.score_output("READY\nextra", "READY")["passed"])

    def test_launch_mode_cannot_be_faked_with_request_field(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = argparse.Namespace(model_file=Path(tmp)/"model", draft_file=Path(tmp)/"draft", draft_tokens=5, arm="off_1")
            argv = ["llama-server", "-m", str(args.model_file), "-b", "2048", "-ub", "2048", "-np", "1", "-c", "262144"]
            pair.verify_argv(argv, args)
            with self.assertRaisesRegex(ValueError, "mode"):
                pair.verify_argv(argv + ["--spec-type", "draft-dflash"], args)
            args.arm = "on_1"
            pair.verify_argv(argv + ["--spec-type", "draft-dflash", "--spec-draft-model", str(args.draft_file), "--spec-draft-n-max", "5"], args)

    def test_target_tolerance_and_source_metric_semantics(self):
        rows = []
        for arm in pair.ARMS:
            rows.append({"event": "independently_scored", "arm": arm,
                         "score": {"passed": True}, "output_sha256": "same",
                         "ttft_seconds": 1, "wall_seconds": 2, **pair.metrics(terminal(arm.startswith("on")))})
        for entry in rows:
            entry["actual_prompt_tokens"] = 62259  # just outside 65536 * .95
        self.assertFalse(pair.summarize(rows, 65536)["gates"]["actual_target_input"])
        for entry in rows:
            entry["actual_prompt_tokens"] = 62260
        self.assertTrue(pair.summarize(rows, 65536)["gates"]["actual_target_input"])
        for entry in rows:
            entry["actual_prompt_tokens"] = 68813  # just outside 65536 * 1.05
        self.assertFalse(pair.summarize(rows, 65536)["gates"]["actual_target_input"])
        final = terminal()
        # tokens_cached is the slot's total residency, NOT reused prompt tokens.
        final["tokens_cached"] = 8010
        final["timings"]["cache_n"] = 7
        self.assertEqual(pair.metrics(final)["cached_tokens"], 7)
        self.assertEqual(pair.metrics(final)["actual_prompt_tokens"], 8000)
        self.assertEqual(pair.metrics(final)["stop_type"], "eos")

    def test_four_arms_resume_append_only_and_gate_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prompt, expected = root/"prompt", root/"expected"
            prompt.write_text("fixture")
            expected.write_text("READY")
            args = argparse.Namespace(plan=False, run_dir=root/"run", arm="off_1", base_url="http://127.0.0.1:9999", server_pid=123,
                model_file=root/"model", model_sha256="model", draft_file=root/"draft", draft_sha256="draft", template_sha256="template",
                runtime_version="fixture", prompt_file=prompt, expected_file=expected, seed=1, output_tokens=512, draft_tokens=5, target_prompt_tokens=8192, resume=False)
            with patch.object(pair, "preflight", return_value={"mock_only":True}), patch.object(pair, "resource_snapshot", return_value={"mock_only":True}), contextlib.redirect_stdout(io.StringIO()):
                for arm in pair.ARMS:
                    args.arm = arm
                    args.resume = arm != "off_1"
                    with patch.object(pair.urllib.request, "urlopen", return_value=stream(arm.startswith("on"))):
                        pair.run(args)
                rows = [json.loads(x) for x in (args.run_dir/"results.jsonl").read_text().splitlines()]
                self.assertEqual(len(rows), 8)
                summary = pair.summarize(rows)
                self.assertTrue(summary["comparison_valid"])
                self.assertEqual(summary["decode_speedup"], 2)
                self.assertEqual(json.loads((args.run_dir/"config.json").read_text())["target_prompt_tokens"], 8192)
                self.assertFalse(pair.summarize(rows, 65536)["gates"]["actual_target_input"])
                for entry in rows:
                    if entry.get("event") == "independently_scored":
                        entry["actual_prompt_tokens"] = 65536
                self.assertTrue(pair.summarize(rows, 65536)["comparison_valid"])
                for entry in rows:
                    if entry.get("event") == "independently_scored":
                        entry["actual_prompt_tokens"] = 8000
                scored = [r for r in rows if r["event"] == "independently_scored"]
                scored[1]["cached_tokens"] = 1
                self.assertNotIn("decode_speedup", pair.summarize(scored))
                self.assertFalse(pair.summarize(scored)["comparison_valid"])
                before = (args.run_dir/"results.jsonl").read_bytes()
                with self.assertRaisesRegex(ValueError, "next uncompleted"):
                    pair.run(args)
                self.assertEqual((args.run_dir/"results.jsonl").read_bytes(), before)
                args.seed = 2
                with self.assertRaisesRegex(ValueError, "changed"):
                    pair.run(args)

    def test_verify_argv_supports_draft_mtp(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = argparse.Namespace(model_file=Path(tmp) / "bonsai.gguf", draft_file=None, draft_tokens=1, arm="on_1", spec_kind="draft-mtp")
            argv = ["llama-server", "-m", str(args.model_file), "-b", "2048", "-ub", "2048", "-np", "1", "-c", "262144", "--spec-type", "draft-mtp", "--spec-draft-n-max", "1"]
            pair.verify_argv(argv, args)

    def test_speedbench_plan_and_four_arm_pair(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            pair.run(argparse.Namespace(
                dataset="speedbench", plan=True, speedbench_config="qualitative",
                quick=True, num_samples=None, backend="llama-server", model="Ternary-Bonsai-2.5-27B-PQ2_0-mtp",
                spec_kind="draft-mtp", output_tokens=512, seed=42,
            ))
        plan_obj = json.loads(out.getvalue())
        self.assertEqual(plan_obj["dataset"], "nvidia/SPEED-Bench")
        self.assertEqual(plan_obj["network_requests"], 0)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sb_path = root / "sb.jsonl"
            sb_path.write_text(
                json.dumps({"question_id": "q1", "category": "coding", "turns": ["hello"]}) + "\n"
                + json.dumps({"question_id": "q2", "category": "math", "turns": ["world"]}) + "\n",
                encoding="utf-8",
            )
            args = argparse.Namespace(
                dataset="speedbench", plan=False, run_dir=root / "sb-run", arm="off_1",
                base_url="http://127.0.0.1:8080", speedbench_config="qualitative",
                speedbench_path=sb_path, data_dir=None, quick=False, num_samples=None,
                backend="llama-server", model="Ternary-Bonsai-2.5-27B-PQ2_0-mtp",
                spec_kind="draft-mtp", output_tokens=512, seed=42, resume=False,
            )

            def _fake_chat(base_url, model, messages, **kwargs):
                on = args.arm.startswith("on")
                return {
                    "content": "ok", "thinking": "", "finish_reason": "stop",
                    "prompt_tokens": 100, "output_tokens": 50, "cached_tokens": 0,
                    "load_seconds": 0.0, "prefill_seconds": 0.5,
                    "decode_seconds": 1.0 if on else 2.0,
                    "prefill_tok_s": 200.0, "decode_tok_s": 50.0 if on else 25.0,
                    "ttft_seconds": 0.5, "wall_seconds": 1.5 if on else 2.5,
                    "token_times": [0.0, 0.5, 1.5 if on else 2.5],
                    "acceptance_length": 1.8 if on else 1.0,
                    "draft_acceptance_rate": 0.6 if on else 0.0,
                }

            with patch.object(pair, "stream_llama_server_chat_turn", side_effect=_fake_chat), contextlib.redirect_stdout(io.StringIO()):
                for arm in pair.ARMS:
                    args.arm = arm
                    args.resume = arm != "off_1"
                    pair.run(args)
            scorecard = json.loads((args.run_dir / "scorecard.json").read_text())
            self.assertTrue(scorecard["comparison_valid"])
            self.assertAlmostEqual(scorecard["decode_speedup"], 2.0)
            self.assertAlmostEqual(scorecard["on_average_al"], 1.8)

    def test_verify_speedbench_server_checks_pid_and_spec_type(self):
        ns = argparse.Namespace(base_url="http://127.0.0.1:8080", server_pid=1234, backend="llama-server", arm="on_1", spec_kind="draft-mtp")
        with patch.object(pair, "command", side_effect=["1234", "llama-server --port 8080 --spec-type draft-mtp"]):
            proof = pair._verify_speedbench_server(ns)
            self.assertTrue(proof["process_verified"])
            self.assertEqual(proof["verified_spec_type"], "draft-mtp")
        with patch.object(pair, "command", side_effect=["1234", "llama-server --port 8080 --spec-type none"]):
            with self.assertRaisesRegex(ValueError, "speculative mode"):
                pair._verify_speedbench_server(ns)


if __name__ == "__main__":
    unittest.main()
