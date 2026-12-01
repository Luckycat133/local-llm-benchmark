import importlib.util
import datetime as dt
import json
import signal
from unittest.mock import patch
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, relative_path: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class SilentSSEHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(b": keepalive 128/1000\n\n")
        self.wfile.flush()
        time.sleep(20)

    def log_message(self, *_args):
        return


class DummySampler:
    safety_event = threading.Event()
    reason = None


class MLXLongContextScriptTests(unittest.TestCase):
    def setUp(self):
        self.runner = load_module(
            f"mlx_eval_{id(self)}", "scripts/benchmark/mlx_four_point_eval.py"
        )

    def start_silent_server(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), SilentSSEHandler)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server

    def test_abort_unblocks_blocked_stream(self):
        server = self.start_silent_server()
        client = self.runner.MLXClient("127.0.0.1", server.server_port, 60)
        result = {}

        def request():
            started = time.monotonic()
            with self.assertRaises(self.runner.SuiteError):
                client.stream({"test": True}, DummySampler(), stall_timeout_seconds=60)
            result["elapsed"] = time.monotonic() - started

        worker = threading.Thread(target=request)
        worker.start()
        time.sleep(0.5)
        client.abort()
        worker.join(timeout=3)
        self.assertFalse(worker.is_alive())
        self.assertLess(result["elapsed"], 3)

    def test_watchdog_classifies_silent_prefill(self):
        server = self.start_silent_server()
        client = self.runner.MLXClient("127.0.0.1", server.server_port, 60)
        started = time.monotonic()
        with self.assertRaisesRegex(
            self.runner.SuiteError, "prefill progress stalled at 128/1000"
        ):
            client.stream({"test": True}, DummySampler(), stall_timeout_seconds=1)
        self.assertLess(time.monotonic() - started, 7)

    def test_stop_refuses_unrelated_pid(self):
        with tempfile.TemporaryDirectory() as raw:
            self.runner.CONTROL_DIR = Path(raw)
            sleeper = subprocess.Popen(["/bin/sleep", "20"])
            def stop_sleeper():
                if sleeper.poll() is None:
                    sleeper.terminate()
                    sleeper.wait(timeout=3)

            self.addCleanup(stop_sleeper)
            run_id = "exact-pid-test"
            (self.runner.CONTROL_DIR / f"{run_id}.pid").write_text(f"{sleeper.pid}\n")
            with self.assertRaisesRegex(self.runner.SuiteError, "unexpected PID"):
                self.runner.stop(run_id)
            self.assertIsNone(sleeper.poll())

    def test_planned_matrices(self):
        expected = {
            "configs/qwen38_mlx_8bit_four_point.json": [
                1024,
                1024,
                1024,
                32768,
                131072,
                253952,
            ],
            "configs/qwen38_mlx_yarn2_decay.json": [1024, 131072, 253952, 507904],
            "configs/qwen38_mlx_yarn4_1m.json": [983040],
        }
        for relative, targets in expected.items():
            config = json.loads((ROOT / relative).read_text())
            rows = self.runner.expanded_cases(config)
            self.assertEqual([row["target_prompt_tokens"] for row in rows], targets)

    def test_builds_yarn_profiles_from_existing_shards(self):
        builder = load_module("yarn_profiles", "scripts/benchmark/prepare_mlx_yarn_profiles.py")
        with tempfile.TemporaryDirectory() as raw:
            source = Path(raw) / "model"
            source.mkdir()
            builder.SOURCE = source
            builder.PROFILE_ROOT = Path(raw) / "profiles"
            base = {"text_config": {"max_position_embeddings": 262144, "rope_parameters": {"rope_theta": 12345}}}
            tokenizer = {"model_max_length": 262144}
            (source / "config.json").write_text(json.dumps(base))
            (source / "tokenizer_config.json").write_text(json.dumps(tokenizer))
            shards = {"layer.a": "part-1.safetensors", "layer.b": "part-2.safetensors"}
            index_name = "model.safetensors.index.json"
            (source / index_name).write_text(json.dumps({"weight_map": shards}))
            for name in shards.values():
                (source / name).write_bytes(b"synthetic shard")

            for name, maximum, factor in (("yarn2", 524288, 2.0), ("yarn4", 1048576, 4.0)):
                with self.subTest(profile=name):
                    profile = builder.build(name, factor, maximum)
                    text = json.loads((profile / "config.json").read_text())["text_config"]
                    self.assertEqual(text["max_position_embeddings"], maximum)
                    self.assertEqual(text["rope_parameters"]["type"], "yarn")
                    self.assertEqual(text["rope_parameters"]["factor"], factor)
                    self.assertEqual(text["rope_parameters"]["rope_theta"], 12345)
                    self.assertEqual(json.loads((profile / "tokenizer_config.json").read_text())["model_max_length"], maximum)
                    for filename in (index_name, *shards.values()):
                        link = profile / filename
                        self.assertTrue(link.is_symlink(), filename)
                        self.assertTrue(link.samefile(source / filename), filename)
            self.assertEqual(json.loads((source / "config.json").read_text()), base)
            self.assertEqual(json.loads((source / "tokenizer_config.json").read_text()), tokenizer)

    def test_queue_completes_stages_and_fails_closed(self):
        queue = load_module(
            f"mlx_queue_{id(self)}", "scripts/benchmark/mlx_yarn_queue.py"
        )
        class Daytime(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 9, 7, 9, tzinfo=queue.LOCAL_TIMEZONE).astimezone(tz)

        for sig in (signal.SIGINT, signal.SIGTERM):
            self.addCleanup(signal.signal, sig, signal.getsignal(sig))
        with tempfile.TemporaryDirectory() as raw, patch.object(queue.dt, "datetime", Daytime):
            temp = Path(raw)
            queue.ROOT = temp
            queue.CONTROL = temp / "control"
            queue.STATE = queue.CONTROL / "queue-state.json"
            queue.PID_PATH = queue.CONTROL / "queue.pid"
            queue.NATIVE_STATE = temp / "native.json"
            queue.NATIVE_STATE.write_text(json.dumps({"status": "complete"}))
            queue.PYTHON = Path("/usr/bin/true")
            queue.RUNNER = temp / "runner.py"
            queue.STAGES = [
                ("yarn2", temp / "yarn2.json", "run-yarn2", 1),
                ("yarn4", temp / "yarn4.json", "run-yarn4", 1),
            ]
            queue.Queue().run()
            state = json.loads(queue.STATE.read_text())
            self.assertEqual(state["status"], "complete")
            self.assertEqual(state["completed_stages"], ["yarn2", "yarn4"])
            self.assertIsNone(state["current_stage"])
            self.assertIsNone(state["current_run_id"])
            self.assertFalse(queue.PID_PATH.exists())

            queue.STATE.unlink()
            queue.NATIVE_STATE.write_text(json.dumps({"status": "failed"}))
            with self.assertRaisesRegex(RuntimeError, "native run ended as failed"):
                queue.Queue().run()
            state = json.loads(queue.STATE.read_text())
            self.assertEqual(state["status"], "failed")
            self.assertIn("native run ended as failed", state["error"])
            self.assertFalse(queue.PID_PATH.exists())

    def test_daylight_gate_requires_full_stage_window(self):
        queue = load_module(
            f"mlx_queue_window_{id(self)}", "scripts/benchmark/mlx_yarn_queue.py"
        )
        tz = queue.LOCAL_TIMEZONE
        self.assertTrue(
            queue.daylight_window(dt.datetime(2026, 9, 7, 13, 59, tzinfo=tz), 8 * 3600)[
                "eligible"
            ]
        )
        self.assertFalse(
            queue.daylight_window(dt.datetime(2026, 9, 7, 14, 1, tzinfo=tz), 8 * 3600)[
                "eligible"
            ]
        )
        self.assertFalse(
            queue.daylight_window(dt.datetime(2026, 9, 7, 17, 31, tzinfo=tz), 9 * 1800)[
                "eligible"
            ]
        )


if __name__ == "__main__":
    unittest.main()
