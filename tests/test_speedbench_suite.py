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



if __name__ == "__main__":
    unittest.main()
