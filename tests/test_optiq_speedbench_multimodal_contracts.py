"""Offline unit and fault-injection tests for q4_optiq_server, run_mlx_speedbench_window, and quantization_multimodal_eval."""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK_DIR = ROOT / "scripts" / "benchmark"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


class OptiqServerSpeedbenchAndMultimodalTests(unittest.TestCase):
    def test_q4_optiq_server_sampling_and_prefill_guards(self):
        mod = _load_module("q4_optiq_server", BENCHMARK_DIR / "q4_optiq_server.py")

        class FakeArgs:
            temperature = 0.7
            top_p = 0.8
            top_k = 20
            min_p = 0.0

        class FakeGenerator:
            def __init__(self):
                self.prompt_cache = mock.MagicMock()
                self.model_provider = SimpleNamespace(model_key="m")

            def _tokenize(self, tokenizer, request, args):
                return ([1, 2, 3, 4, 5],)

            def _serve_single(self, request):
                sampling = mod.REQUEST_SAMPLING.get()
                cache = mod.REQUEST_CACHE.get()
                return sampling, cache is not None

        server_mod = types.SimpleNamespace(ResponseGenerator=FakeGenerator)
        mod.install_server_sampling(server_mod)
        gen = FakeGenerator()
        sampling, has_cache = gen._serve_single((None, None, SimpleNamespace(sampling=FakeArgs())))
        self.assertEqual(sampling, {"top_p": 0.8, "top_k": 20, "min_p": 0.0, "temp": 0.7})
        self.assertTrue(has_cache)

        class FakeEngine:
            def _prefill_chunked(self, ids, cache, step=256):
                return f"h:{len(ids)}", f"l:{len(ids)}"

        eval_calls = []
        cleared = []
        mod.install_engine_prefill(
            FakeEngine,
            step=256,
            evaluate=lambda h, l, states: eval_calls.append((h, l, len(states))),
            clear_cache=lambda: cleared.append(True),
        )
        eng = FakeEngine()
        entry = SimpleNamespace(state="s")
        out_h, out_l = eng._prefill_chunked(list(range(300)), [entry])
        self.assertEqual((out_h, out_l), ("h:44", "l:44"))
        self.assertEqual(len(eval_calls), 2)
        self.assertEqual(len(cleared), 2)

        with self.assertRaises(ValueError):
            eng._prefill_chunked(list(range(10)), [entry], step_override=128)

    def test_speedbench_window_timeout_and_darkbloom_parsing(self):
        fake_profile_runner = types.SimpleNamespace(
            DEFAULT_PROFILES_PATH=ROOT / "configs/mlx_speedbench_profiles.json",
            ROOT=ROOT,
            load_profiles_registry=mock.MagicMock(return_value={}),
            resolve_template_str=lambda s, _d: s,
            runtime_env=lambda: {"HF_HUB_OFFLINE": "1"},
            start_managed_server=mock.MagicMock(),
            stop_process_group=lambda proc: __import__("os").killpg(proc.pid, __import__("signal").SIGTERM),
        )
        with mock.patch.dict(sys.modules, {"mlx_profile_runner": fake_profile_runner}):
            mod = _load_module("run_mlx_speedbench_window", BENCHMARK_DIR / "run_mlx_speedbench_window.py")

        self.assertEqual(mod._darkbloom_in_flight("Answers in progress: 3\n"), 3)
        self.assertEqual(mod._darkbloom_in_flight("Idle"), 0)

        with tempfile.TemporaryDirectory() as tmp:
            log_path = Path(tmp) / "win.log"
            deadline = dt.datetime.now(mod.TZ) - dt.timedelta(seconds=1)
            fake_proc = mock.MagicMock()
            fake_proc.poll.return_value = None
            fake_proc.returncode = None
            fake_proc.pid = 424242
            with mock.patch("subprocess.Popen", return_value=fake_proc), \
                 mock.patch("os.killpg") as killpg, \
                 mock.patch("time.sleep", return_value=None):
                rc, timed_out = mod._run_bounded_command(["echo", "hi"], log_file=log_path, deadline=deadline)
                self.assertTrue(timed_out)
                self.assertIsNone(rc)
                killpg.assert_called()  # SIGTERM then SIGKILL on deadline

    def test_multimodal_eval_run_id_and_prepare_guards(self):
        with mock.patch.object(sys, "path", [str(BENCHMARK_DIR), *sys.path]):
            mod = _load_module("quantization_multimodal_eval", BENCHMARK_DIR / "quantization_multimodal_eval.py")
        with mock.patch("sys.argv", ["quantization_multimodal_eval.py", "--run-id", "../bad", "--model", "q4", "--prepare-only"]), \
             self.assertRaises(SystemExit):
            mod.main()

        with tempfile.TemporaryDirectory() as tmp:
            runs_root = Path(tmp) / "runs"
            runs_root.mkdir()
            manifest_dir = Path(tmp) / "manifest"
            manifest_dir.mkdir()
            (manifest_dir / "media").mkdir()
            video = manifest_dir / "media" / "v.mp4"
            video.write_bytes(b"fake")
            img = manifest_dir / "media" / "c.png"
            img.write_bytes(b"png")
            import hashlib
            manifest = {
                "cases": [
                    {"id": "hard_image_chart_rule_binding", "file_evidence": [{"path": "media/c.png", "bytes": 3, "sha256": hashlib.sha256(b"png").hexdigest()}]},
                    {"id": "hard_video_crossing_occlusion", "files": ["v.mp4"], "file_evidence": [{"path": "media/v.mp4", "bytes": 4, "sha256": hashlib.sha256(b"fake").hexdigest()}]},
                ]
            }
            manifest_path = manifest_dir / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            def fake_ffmpeg(cmd, **_kwargs):
                out_pattern = Path(cmd[-1])
                parent = out_pattern.parent
                for i in range(24):
                    (parent / f"frame-{i + 1:03d}.png").write_bytes(b"f")
                return subprocess.CompletedProcess(cmd, 0)

            fake_root = Path(tmp)
            (fake_root / "runs").mkdir(exist_ok=True)
            with mock.patch.object(mod, "ROOT", fake_root), \
                 mock.patch.object(mod, "MANIFEST", manifest_path), \
                 mock.patch("subprocess.run", side_effect=fake_ffmpeg), \
                 mock.patch("sys.argv", ["quantization_multimodal_eval.py", "--run-id", "prep-ok", "--model", "q4", "--prepare-only"]):
                rc = mod.main()
                self.assertEqual(rc, 0)
                state = json.loads((fake_root / "runs/prep-ok/state.json").read_text(encoding="utf-8"))
                self.assertEqual(state["status"], "prepared_only")
                self.assertTrue(state["worker_finished"])


if __name__ == "__main__":
    unittest.main()
