"""Offline unit tests for SPEED-Bench preparation, adapters, metrics, and refactored runners."""

from __future__ import annotations

import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
BENCH_DIR = ROOT / "scripts" / "benchmark"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, BENCH_DIR / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


speedbench = _load("speedbench", "speedbench.py")
prepare_sb = _load("prepare_speedbench", "prepare_speedbench.py")
bonsai_speed = _load("bonsai_speed", "bonsai_speed.py")
q4_speed = _load("q4_optiq_speed", "q4_optiq_speed.py")


class _FakeClock:
    def __init__(self, step: float = 0.25):
        self.t = 100.0
        self.step = step

    def __call__(self) -> float:
        self.t += self.step
        return self.t


class SpeedBenchTests(unittest.TestCase):
    def test_stratified_select_balances_categories(self):
        rows = [
            {"question_id": "c1", "category": "coding", "turns": ["a"]},
            {"question_id": "c2", "category": "coding", "turns": ["b"]},
            {"question_id": "m1", "category": "math", "turns": ["c"]},
            {"question_id": "m2", "category": "math", "turns": ["d"]},
            {"question_id": "r1", "category": "rag", "turns": ["e"]},
        ]
        selected = speedbench.stratified_select(rows, 4)
        self.assertEqual([r["question_id"] for r in selected], ["c1", "m1", "r1", "c2"])

    def test_load_rejects_unresolved_placeholder(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.jsonl"
            path.write_text(
                json.dumps(
                    {
                        "question_id": "q1",
                        "category": "coding",
                        "turns": [speedbench.TURNS_PLACEHOLDER + "\nfoo"],
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "Unresolved SPEED-Bench placeholder"):
                speedbench.load_speedbench_requests(path)

    def test_shared_loader_never_benchmarks_characters_or_object_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.jsonl"
            for turns in ("天气好吗", {"wrong": "not a turn"}, ["valid", 7]):
                path.write_text(json.dumps({"question_id": "bad", "turns": turns}), encoding="utf-8")
                for cap in (None, 2):
                    with self.subTest(turns=turns, cap=cap), self.assertRaisesRegex(
                        ValueError, "Invalid selected SPEED-Bench turns.*bad"
                    ):
                        speedbench.load_speedbench_requests(path, max_turns=cap)

    def test_shared_loader_validates_only_selected_effective_turns(self):
        rows = [
            {"question_id": "a", "category": "sample", "turns": ["完整问题", 7]},
            {"question_id": "b", "category": "sample", "turns": {"ignored": "key"}},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.jsonl"
            path.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
            selected = speedbench.load_speedbench_requests(path, num_samples=1, max_turns=1)
            self.assertEqual(selected, [dict(rows[0], turns=["完整问题"])])

    def test_filtered_and_capped_runs_ignore_only_unselected_turn_problems(self):
        good = {"question_id": "good", "category": "math", "turns": ["visible"]}
        placeholder = speedbench.TURNS_PLACEHOLDER + " payload"
        cases = [
            ([{"question_id": "other", "category": "code"}, good], {"categories": ["math"]}),
            ([good, {"question_id": "other", "category": "math", "turns": [placeholder]}],
             {"num_samples": 1}),
            ([dict(good, turns=["visible", placeholder])], {"max_turns": 1}),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.jsonl"
            for rows, options in cases:
                with self.subTest(options=options):
                    path.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
                    self.assertEqual(speedbench.load_speedbench_requests(path, **options), [good])
                    bad_id = "good" if "max_turns" in options else "other"
                    with self.assertRaisesRegex(ValueError, "question_id=" + bad_id):
                        speedbench.load_speedbench_requests(path)

            for raw, error in (("null", "record 2"), ("{", "Expecting")):
                with self.subTest(raw=raw):
                    path.write_text(json.dumps(good) + "\n" + raw, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, error):
                        speedbench.load_speedbench_requests(path, num_samples=1)

    def test_parse_ollama_spec_stats(self):
        log_slice = (
            'time=2026-11-26T00:01:33+08:00 level=INFO source=speculate_stats.go:62 '
            'msg="speculative decode stats" iterations=100 drafted=300 accepted=150 '
            'acceptance=0.50 avg_draft=3.00 max_draft=7 avg_accepted=1.50 depth_over_time="3.0/7"\n'
        )
        parsed = speedbench.parse_ollama_spec_stats(log_slice)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["iterations"], 100)
        self.assertAlmostEqual(parsed["draft_acceptance_rate"], 0.5)
        self.assertAlmostEqual(parsed["acceptance_length"], 2.5)

    def test_ollama_stream_parses_metrics_and_spec_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "server.log"
            log_path.write_text("existing header\n", encoding="utf-8")
            chunks = [
                json.dumps({"message": {"thinking": "plan"}, "done": False}).encode() + b"\n",
                json.dumps({"message": {"content": "answer"}, "done": False}).encode() + b"\n",
                json.dumps(
                    {
                        "message": {"content": ""},
                        "done": True,
                        "done_reason": "stop",
                        "prompt_eval_count": 120,
                        "prompt_eval_duration": 2_000_000_000,
                        "eval_count": 60,
                        "eval_duration": 2_000_000_000,
                        "load_duration": 500_000_000,
                    }
                ).encode()
                + b"\n",
            ]

            class _Resp(io.BytesIO):
                def __enter__(self):
                    log_path.write_text(
                        'existing header\nmsg="speculative decode stats" '
                        'iterations=20 drafted=60 accepted=30 acceptance=0.50 '
                        'avg_draft=3.00 max_draft=7 avg_accepted=1.50\n',
                        encoding="utf-8",
                    )
                    return self

                def __exit__(self, *exc):
                    return False

            body = b"".join(chunks)
            with patch.object(speedbench.urllib.request, "urlopen", return_value=_Resp(body)):
                res = speedbench.stream_ollama_chat_turn(
                    "http://127.0.0.1:11434",
                    "inkling-2-mini:latest",
                    [{"role": "user", "content": "hi"}],
                    max_tokens=128,
                    temperature=0.7,
                    top_p=0.95,
                    top_k=20,
                    min_p=0.05,
                    repeat_penalty=1.12,
                    seed=1,
                    ollama_log=log_path,
                    clock=_FakeClock(),
                )
            self.assertEqual(res["content"], "answer")
            self.assertEqual(res["thinking"], "plan")
            self.assertAlmostEqual(res["prefill_tok_s"], 60.0)
            self.assertAlmostEqual(res["decode_tok_s"], 30.0)
            self.assertAlmostEqual(res["acceptance_length"], 2.5)
            self.assertAlmostEqual(res["draft_acceptance_rate"], 0.5)

    def test_ollama_stream_waits_for_delayed_spec_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "server.log"
            log_path.write_text("header\n", encoding="utf-8")
            chunk = json.dumps(
                {
                    "message": {"content": "ok"},
                    "done": True,
                    "done_reason": "stop",
                    "prompt_eval_count": 40,
                    "prompt_eval_duration": 1_000_000_000,
                    "eval_count": 20,
                    "eval_duration": 1_000_000_000,
                }
            ).encode() + b"\n"

            class _Resp(io.BytesIO):
                def __enter__(self):
                    import threading
                    def write_later():
                        with log_path.open("a", encoding="utf-8") as h:
                            h.write('msg="speculative decode stats" iterations=10 drafted=20 accepted=10 acceptance=0.50 avg_draft=2.00 max_draft=5 avg_accepted=1.00\n')
                    threading.Timer(0.03, write_later).start()
                    return self

                def __exit__(self, *exc):
                    return False

            with patch.object(speedbench.urllib.request, "urlopen", return_value=_Resp(chunk)):
                res = speedbench.stream_ollama_chat_turn(
                    "http://127.0.0.1:11434",
                    "inkling-2-mini:latest",
                    [{"role": "user", "content": "hi"}],
                    max_tokens=64,
                    temperature=0.7,
                    top_p=0.95,
                    top_k=20,
                    min_p=0.05,
                    repeat_penalty=1.12,
                    seed=1,
                    ollama_log=log_path,
                    log_wait_seconds=0.3,
                    clock=_FakeClock(),
                )
            self.assertAlmostEqual(res["acceptance_length"], 2.0)
            self.assertAlmostEqual(res["draft_acceptance_rate"], 0.5)

    def test_llama_server_stream_parses_timings_and_mtp(self):
        sse = (
            b'data: {"choices":[{"index":0,"delta":{"content":"hello"},"finish_reason":null}]}\n\n'
            b'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}],'
            b'"timings":{"prompt_n":1000,"prompt_ms":2000.0,"predicted_n":100,"predicted_ms":4000.0,'
            b'"cache_n":0,"draft_n":80,"draft_n_accepted":40}}\n\n'
            b"data: [DONE]\n"
        )

        class _Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        with patch.object(speedbench.urllib.request, "urlopen", return_value=_Resp(sse)):
            res = speedbench.stream_llama_server_chat_turn(
                "http://127.0.0.1:8080",
                "Ternary-Bonsai-2.5-27B-PQ2_0-mtp",
                [{"role": "user", "content": "hi"}],
                max_tokens=128,
                temperature=1.0,
                top_p=0.95,
                top_k=20,
                min_p=0.0,
                repeat_penalty=1.0,
                seed=1,
                clock=_FakeClock(),
            )
        self.assertEqual(res["content"], "hello")
        self.assertAlmostEqual(res["prefill_tok_s"], 500.0)
        self.assertAlmostEqual(res["decode_tok_s"], 25.0)
        self.assertAlmostEqual(res["draft_acceptance_rate"], 0.5)
        self.assertAlmostEqual(res["acceptance_length"], 100 / 60)

    def test_end_to_end_suite_and_resume_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds = root / "qualitative.jsonl"
            # The dataset exporter writes UTF-8 without escaping Unicode.
            # U+2028, U+2029 and U+0085 are prompt data, not JSONL delimiters.
            prompt = "首段\u2028换行\u2029新段\x85结束"
            rows = [
                {"question_id": "q1", "category": "coding", "turns": [prompt]},
                {"question_id": "q2", "category": "math", "turns": ["t2a", "t2b"]},
            ]
            dataset = ("\r\n\r\n".join(json.dumps(r, ensure_ascii=False) for r in rows)).encode("utf-8")
            ds.write_bytes(dataset)
            run_id = "test-sb-unit"
            fake_root = root / "repo"
            (fake_root / "runs").mkdir(parents=True)

            fake_turn = {
                "content": "ok",
                "thinking": "",
                "finish_reason": "stop",
                "prompt_tokens": 50,
                "output_tokens": 20,
                "cached_tokens": 0,
                "load_seconds": 0.0,
                "prefill_seconds": 0.5,
                "decode_seconds": 1.0,
                "prefill_tok_s": 100.0,
                "decode_tok_s": 20.0,
                "ttft_seconds": 0.5,
                "wall_seconds": 1.5,
                "token_times": [0.0, 0.5, 1.5],
                "acceptance_length": 2.0,
                "draft_acceptance_rate": 0.4,
                "spec_stats": None,
            }

            with (
                patch.object(speedbench, "ROOT", fake_root),
                patch.object(speedbench, "check_backend_ready", return_value={"ok": True}),
                patch.object(speedbench, "stream_ollama_chat_turn", return_value=fake_turn) as stream,
                patch.object(speedbench, "resource_snapshot", return_value={"mock": True}),
            ):
                out = speedbench.run_speedbench_suite(
                    run_id=run_id,
                    backend="ollama",
                    base_url="http://127.0.0.1:11434",
                    model="inkling-2-mini:latest",
                    config_name="qualitative",
                    dataset_path=ds,
                )
                self.assertEqual(stream.call_args_list[0].args[2][0]["content"], f"[run={run_id} qid=q1] {prompt}")
                self.assertEqual(out["state"]["status"], "complete")
                self.assertEqual(out["specbench"]["completed_requests"], 2)
                self.assertAlmostEqual(out["acceptance_rate"]["Average_AL"], 2.0)
                run_dir = fake_root / "runs" / run_id
                for fname in (
                    "configuration.json",
                    "timing.json",
                    "acceptance_rate.json",
                    "specbench.json",
                    "specbench_responses.jsonl",
                    "summary.csv",
                    "REPORT_CN.md",
                ):
                    self.assertTrue((run_dir / fname).exists(), fname)

                # Resume with 0 remaining items succeeds idempotently
                resumed = speedbench.run_speedbench_suite(
                    run_id=run_id,
                    backend="ollama",
                    base_url="http://127.0.0.1:11434",
                    model="inkling-2-mini:latest",
                    config_name="qualitative",
                    dataset_path=ds,
                    resume=True,
                )
                self.assertEqual(resumed["specbench"]["completed_requests"], 2)
                self.assertEqual(stream.call_count, 3)
                self.assertEqual(ds.read_bytes(), dataset)

    def test_refactored_clis_plan_are_offline(self):
        for script in (
            "prepare_speedbench.py",
            "speedbench.py",
            "bonsai_speed.py",
            "q4_optiq_speed.py",
            "quantization_speed_queue.py",
            "tune_mlx_model.py",
            "run_mlx_speedbench_window.py",
        ):
            args = [sys.executable, str(BENCH_DIR / script), "--plan"]
            if script not in ("prepare_speedbench.py", "quantization_speed_queue.py", "run_mlx_speedbench_window.py", "tune_mlx_model.py"):
                args += ["--run-id", "offline-plan-check"]
            proc = subprocess.run(args, capture_output=True, text=True, check=True)
            data = json.loads(proc.stdout)
            self.assertEqual(data.get("mode"), "offline_plan")
            self.assertEqual(data.get("network_requests"), 0)
            if script == "quantization_speed_queue.py":
                joined = " ".join(" ".join(c["command"]) for c in data["cases"])
                self.assertIn("--config", joined)
                self.assertNotIn("--targets", joined)
            elif script == "bonsai_speed.py":
                samp = data["configuration"]["sampling"]
                self.assertEqual(samp["max_tokens"], 16384)
                self.assertEqual(samp["temperature"], 1.0)
                self.assertEqual(samp["top_p"], 0.95)
                self.assertEqual(samp["top_k"], 20)
                self.assertEqual(samp["min_p"], 0.0)
                self.assertEqual(samp["repeat_penalty"], 1.0)
                self.assertEqual(samp["reasoning_effort"], "medium")
            elif script == "q4_optiq_speed.py":
                samp = data["configuration"]["sampling"]
                self.assertTrue(samp.get("use_model_defaults"))
                self.assertEqual(samp["max_tokens"], 16384)
                self.assertNotIn("min_p", samp)
            elif script == "tune_mlx_model.py":
                self.assertEqual(data["profile"], "inkling-2-mini-mlx")
                self.assertEqual(data["context_tokens"], 1048576)
                self.assertTrue(data["prefix_cache_probe"])
            elif script == "run_mlx_speedbench_window.py":
                by_name = {m["name"]: m for m in data["models_mlx_only"]}
                self.assertEqual(by_name["inkling-2-mini:latest"]["context_tokens"], 1048576)
                self.assertEqual(by_name["inkling-2-mini:latest"]["tuning_script"], "tune_mlx_model.py")
                self.assertEqual(by_name["Ternary-Bonsai-2.5-27B-mlx-2bit"]["context_tokens"], 262144)
                self.assertEqual(by_name["Ternary-Bonsai-2.5-27B-mlx-2bit"]["reasoning_effort"], "medium")
                self.assertEqual(by_name["Ternary-Bonsai-2.5-27B-mlx-2bit"]["native_sampler"]["min_p"], 0.0)

    def test_unified_tuner_supports_any_profile_without_code_changes(self):
        proc = subprocess.run(
            [sys.executable, str(BENCH_DIR / "tune_mlx_model.py"), "--profile", "bonsai-2.5-27b-mlx", "--plan"],
            capture_output=True,
            text=True,
            check=True,
        )
        data = json.loads(proc.stdout)
        self.assertEqual(data["mode"], "offline_plan")
        self.assertEqual(data["profile"], "bonsai-2.5-27b-mlx")
        self.assertEqual(data["context_tokens"], 262144)
        self.assertEqual(data["reasoning_effort"], "medium")
        self.assertEqual(data["network_requests"], 0)

        with tempfile.TemporaryDirectory() as tmp:
            custom_profiles = Path(tmp) / "profiles.json"
            custom_profiles.write_text(
                json.dumps(
                    {
                        "schema_version": 2,
                        "default_stages": [{"stage": "core", "splits": [{"config": "qualitative", "num_samples": 4, "output_tokens": 4096}]}],
                        "models": {
                            "custom-demo-model": {
                                "display_name": "custom-demo:latest",
                                "model": "custom-demo:latest",
                                "backend": "ollama",
                                "base_url": "http://127.0.0.1:11434",
                                "context_tokens": 131072,
                                "native_sampler": {"temperature": 0.7, "top_p": 0.9, "top_k": 40, "min_p": 0.0, "repeat_penalty": 1.0, "presence_penalty": 0.0},
                                "tuning_sweep": {"draft_num_predict_candidates": [3, 5], "num_batch_candidates": [512, 1024]},
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )
            p_tune = subprocess.run(
                [sys.executable, str(BENCH_DIR / "tune_mlx_model.py"), "--profiles-file", str(custom_profiles), "--profile", "custom-demo-model", "--plan"],
                capture_output=True,
                text=True,
                check=True,
            )
            p_win = subprocess.run(
                [sys.executable, str(BENCH_DIR / "run_mlx_speedbench_window.py"), "--profiles-file", str(custom_profiles), "--plan"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(json.loads(p_tune.stdout)["model"], "custom-demo:latest")
            self.assertEqual(json.loads(p_win.stdout)["models_mlx_only"][0]["profile"], "custom-demo-model")

    def test_ollama_stream_preserves_modelfile_when_sampling_unset(self):
        captured_payloads = []
        chunk = json.dumps(
            {
                "message": {"content": "ok"},
                "done": True,
                "done_reason": "stop",
                "prompt_eval_count": 20,
                "prompt_eval_duration": 1_000_000_000,
                "eval_count": 10,
                "eval_duration": 500_000_000,
            }
        ).encode() + b"\n"

        class _Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        def fake_urlopen(req, timeout=None):
            captured_payloads.append(json.loads(req.data.decode("utf-8")))
            return _Resp(chunk)

        with patch.object(speedbench.urllib.request, "urlopen", side_effect=fake_urlopen):
            res = speedbench.stream_ollama_chat_turn(
                "http://127.0.0.1:11434",
                "inkling-2-mini:latest",
                [{"role": "user", "content": "hi"}],
                max_tokens=16384,
                num_ctx=1048576,
                clock=_FakeClock(),
            )
        self.assertEqual(res["content"], "ok")
        opts = captured_payloads[0]["options"]
        self.assertEqual(opts, {"num_predict": 16384, "seed": 380027, "num_ctx": 1048576})

    def test_mlx_vlm_chunk_timings_merge_and_fallback(self):
        # First chunk carries StreamingTimings; usage chunk carries predicted_per_second without predicted_ms.
        sse = (
            b'data: {"choices":[{"index":0,"delta":{"content":"a"},"finish_reason":null}]}\n\n'
            b'data: {"choices":[{"index":0,"delta":{"content":"b"},"finish_reason":"stop"}],"timings":{"predicted_per_second":50.0}}\n\n'
            b'data: {"choices":[],"usage":{"prompt_tokens":200,"completion_tokens":50},"timings":{"prompt_n":200,"cache_n":0,"predicted_n":50,"prompt_ms":1000.0,"predicted_ms":0.0,"predicted_per_second":50.0,"draft_n":40,"draft_n_accepted":20}}\n\n'
            b"data: [DONE]\n"
        )

        class _Resp(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        with patch.object(speedbench.urllib.request, "urlopen", return_value=_Resp(sse)):
            res = speedbench.stream_llama_server_chat_turn(
                "http://127.0.0.1:8081",
                "Ternary-Bonsai-2.5-27B-mlx-2bit",
                [{"role": "user", "content": "hi"}],
                max_tokens=128,
                temperature=1.0,
                top_p=0.95,
                top_k=20,
                min_p=0.0,
                repeat_penalty=1.0,
                seed=1,
                clock=_FakeClock(),
            )
        self.assertEqual(res["timing_source"], "predicted_per_second")
        self.assertAlmostEqual(res["decode_tok_s"], 50.0)
        self.assertAlmostEqual(res["prefill_tok_s"], 200.0)
        self.assertAlmostEqual(res["draft_acceptance_rate"], 0.5)

    def test_check_backend_ready_supports_mlx_vlm_openai_fallback(self):
        err_404 = speedbench.urllib.error.HTTPError("http://127.0.0.1:8081/props", 404, "Not Found", {}, None)
        with patch.object(
            speedbench,
            "_http_get_json",
            side_effect=[err_404, {"status": "ok"}, {"data": [{"id": "Ternary-Bonsai-2.5-27B-mlx-2bit"}]}],
        ):
            info = speedbench.check_backend_ready("llama-server", "http://127.0.0.1:8081")
        self.assertEqual(info["server_flavor"], "openai-compatible")
        self.assertTrue(info["idle"])
        self.assertEqual(info["available_models"], ["Ternary-Bonsai-2.5-27B-mlx-2bit"])

    def test_window_runner_cmd_survives_timeout(self):
        win = _load("run_mlx_speedbench_window", "run_mlx_speedbench_window.py")
        with patch.object(
            win.subprocess,
            "run",
            side_effect=win.subprocess.TimeoutExpired(["darkbloom", "status"], 60.0),
        ):
            res = win._run_cmd(["darkbloom", "status"], timeout=60.0)
        self.assertEqual(res.returncode, 124)
        self.assertIn("TimeoutExpired", res.stderr)

    def test_bonsai_compatibility_helpers(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "a.bin"
            p.write_bytes(b"abc")
            self.assertEqual(len(bonsai_speed.digest(p)), 64)
            bonsai_speed.configure_metal_submission("repair")
            bonsai_speed.configure_metal_submission("default")
            self.assertTrue(hasattr(q4_speed, "prepare_prompt"))

    def test_clients_bound_http_error_body_reads(self):
        import http.client
        from scripts.benchmark.ollama_client import OllamaClient
        from scripts.benchmark.yarn_llama_client import LlamaClient

        class _HugeErrorResp:
            status = 502
            def __init__(self):
                self.reads = []
            def read(self, amt=-1):
                self.reads.append(amt)
                return b"x" * (65536 if amt == 65536 else 1024)

        class _FakeConn:
            def __init__(self, resp):
                self._resp = resp
            def request(self, *args, **kwargs):
                pass
            def getresponse(self):
                return self._resp
            def close(self):
                pass

        ollama_resp = _HugeErrorResp()
        with patch.object(http.client, "HTTPConnection", return_value=_FakeConn(ollama_resp)):
            client = OllamaClient("127.0.0.1", 11434, 5)
            with self.assertRaises(Exception):
                client.get("/api/tags")
        self.assertEqual(ollama_resp.reads, [65536])

        llama_resp = _HugeErrorResp()
        with patch.object(http.client, "HTTPConnection", return_value=_FakeConn(llama_resp)):
            lclient = LlamaClient("127.0.0.1", 8081)
            with self.assertRaises(Exception):
                lclient.get("/props")
        self.assertEqual(llama_resp.reads, [65536])


if __name__ == "__main__":
    unittest.main()
