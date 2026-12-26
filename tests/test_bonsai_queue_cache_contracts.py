"""Unit and fault-injection tests for bonsai_frontend_queue, bonsai_cache_handover, and bonsai_request_cache_switch."""
from __future__ import annotations

import importlib.util
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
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


class BonsaiQueueAndCacheTests(unittest.TestCase):
    def test_frontend_queue_save_is_atomic_and_preserves_on_error(self):
        mod = _load_module("bonsai_frontend_queue", BENCHMARK_DIR / "bonsai_frontend_queue.py")
        with tempfile.TemporaryDirectory() as tmp:
            control = Path(tmp) / "run"
            control.mkdir()
            with mock.patch.object(mod, "CONTROL", control):
                mod.save({"status": "running", "step": 1})
                state_path = control / "state.json"
                self.assertTrue(state_path.exists())
                self.assertEqual(json.loads(state_path.read_text(encoding="utf-8"))["step"], 1)
                self.assertEqual([p.name for p in control.iterdir()], ["state.json"])

                with self.assertRaises(TypeError):
                    mod.save({"bad": object()})
                self.assertEqual(json.loads(state_path.read_text(encoding="utf-8"))["step"], 1)

    def test_frontend_queue_compact_scope_validation(self):
        mod = _load_module("bonsai_frontend_queue", BENCHMARK_DIR / "bonsai_frontend_queue.py")
        with tempfile.TemporaryDirectory() as tmp:
            plan_path = Path(tmp) / "compact.json"
            plan_path.write_text(json.dumps({
                "artifact_directory": "artifacts/out",
                "agent": {"tasks": ["01-threejs-ocean", "01-threejs-ocean"]},
            }), encoding="utf-8")
            with mock.patch.object(mod, "COMPACT_PLAN", plan_path):
                with self.assertRaises(ValueError):
                    mod.compact_scope()

    def test_frontend_queue_admission_window(self):
        mod = _load_module("bonsai_frontend_queue", BENCHMARK_DIR / "bonsai_frontend_queue.py")
        morning = SimpleNamespace(hour=9, minute=0, second=0)
        ok, estimate = mod.admitted(morning, [1000, 2000])
        self.assertTrue(ok)
        self.assertEqual(estimate, 5400)

        evening = SimpleNamespace(hour=20, minute=59, second=59)
        ok_late, _ = mod.admitted(evening, [1000])
        self.assertFalse(ok_late)

    def test_cache_handover_record_atomic_and_pid_guard(self):
        mod = _load_module("bonsai_cache_handover", BENCHMARK_DIR / "bonsai_cache_handover.py")
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "src"
            source.mkdir()
            (source / "state.json").write_text(json.dumps({
                "server_pid": 999999,
                "agent_harness_pid": 999998,
                "current_task": "01-threejs-ocean",
            }), encoding="utf-8")
            with mock.patch.object(mod, "SOURCE", source):
                mod.record(status="init")
                handover = source / "cache-handover.json"
                self.assertTrue(handover.exists())
                self.assertEqual(json.loads(handover.read_text(encoding="utf-8"))["status"], "init")

                with mock.patch.object(mod, "SERVER_PID", 12345), self.assertRaises(RuntimeError):
                    mod.main()

    def test_cache_handover_releases_sigstop_on_failure(self):
        mod = _load_module("bonsai_cache_handover", BENCHMARK_DIR / "bonsai_cache_handover.py")
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "src"
            source.mkdir()
            (source / "state.json").write_text(json.dumps({
                "server_pid": 111,
                "agent_harness_pid": 222,
                "current_task": "01-threejs-ocean",
            }), encoding="utf-8")
            signals: list[tuple[int, int]] = []

            def fake_kill(pid, sig):
                signals.append((pid, sig))

            def fake_run(cmd, **_kwargs):
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

            def fake_check_output(cmd, **_kwargs):
                return f"bonsai-agent-web-prefill256-20261001 {source.name} bonsai_frontend_queue.py"

            def fake_status(pid):
                return "Z" if pid == 222 else "S"

            with mock.patch.object(mod, "SOURCE", source), \
                 mock.patch.object(mod, "QUEUE_PID", 100), \
                 mock.patch.object(mod, "HARNESS_PID", 222), \
                 mock.patch.object(mod, "SERVER_PID", 111), \
                 mock.patch.object(mod, "status", side_effect=fake_status), \
                 mock.patch("os.kill", side_effect=fake_kill), \
                 mock.patch("subprocess.run", side_effect=fake_run), \
                 mock.patch("subprocess.check_output", side_effect=fake_check_output), \
                 mock.patch("time.sleep", return_value=None):
                with self.assertRaises(RuntimeError):
                    mod.main()
                handover_path = source / "cache-handover.json"
                self.assertTrue(handover_path.exists())
                record = json.loads(handover_path.read_text(encoding="utf-8"))
                self.assertEqual(record["status"], "needs_attention")
                self.assertIn((100, signal.SIGCONT), signals)

    def test_request_cache_switch_save_and_session_guard(self):
        mod = _load_module("bonsai_request_cache_switch", BENCHMARK_DIR / "bonsai_request_cache_switch.py")
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            with mock.patch.object(mod, "RUN", run_dir), mock.patch.object(mod, "STATE_NAME", "switch.json"):
                mod.save({"status": "ready"})
                out = run_dir / "switch.json"
                self.assertTrue(out.exists())
                self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["status"], "ready")

            fake_collect = mock.MagicMock(parse_log=mock.MagicMock(return_value=([], {})), collect=mock.MagicMock())
            with mock.patch.object(mod, "RUN", run_dir), \
                 mock.patch("sys.argv", ["bonsai_request_cache_switch.py", "--run-id", "../escape"]), \
                 mock.patch.dict(sys.modules, {"collect_agent_speed": fake_collect}), \
                 self.assertRaises(SystemExit):
                mod.main()

            with mock.patch.object(mod, "RUN", run_dir), \
                 mock.patch("sys.argv", ["bonsai_request_cache_switch.py", "--run-id", "run"]), \
                 mock.patch("subprocess.check_output", return_value="other-session"), \
                 mock.patch.dict(sys.modules, {"collect_agent_speed": fake_collect}), \
                 self.assertRaises(RuntimeError):
                mod.main()


if __name__ == "__main__":
    unittest.main()
