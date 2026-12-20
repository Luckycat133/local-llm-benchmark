import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from scripts import dspark_benchmark


class DsparkBenchmarkTests(unittest.TestCase):
    def test_build_command_off_and_on_modes(self):
        args = dspark_benchmark.parse_args_from_list([]) if hasattr(dspark_benchmark, "parse_args_from_list") else type(
            "Args",
            (),
            {
                "llama_server": "llama-server",
                "model": Path("/tmp/model.gguf"),
                "drafter": Path("/tmp/drafter.gguf"),
                "context": 8192,
                "output_tokens": 512,
                "draft_n": 3,
                "draft_cpu_moe_layers": 3,
            },
        )()
        cmd_off = dspark_benchmark.build_command(args, "off", 18080)
        self.assertIn("--spec-type", cmd_off)
        self.assertEqual(cmd_off[cmd_off.index("--spec-type") + 1], "none")

        cmd_on = dspark_benchmark.build_command(args, "on", 18081)
        self.assertEqual(cmd_on[cmd_on.index("--spec-type") + 1], "draft-dspark")
        self.assertIn("--spec-draft-n-cpu-moe", cmd_on)
        self.assertEqual(cmd_on[cmd_on.index("--spec-draft-n-cpu-moe") + 1], "3")

    def test_read_swap_mb_parsing(self):
        with patch("scripts.dspark_benchmark.subprocess.check_output", return_value="total = 2048.00M  used = 512.50M  free = 1535.50M"):
            self.assertAlmostEqual(dspark_benchmark.read_swap_mb(), 512.5)
        with patch("scripts.dspark_benchmark.subprocess.check_output", return_value="total = 4.00G  used = 1.50G  free = 2.50G"):
            self.assertAlmostEqual(dspark_benchmark.read_swap_mb(), 1536.0)
        with patch("scripts.dspark_benchmark.subprocess.check_output", return_value="unexpected"):
            with self.assertRaises(ValueError):
                dspark_benchmark.read_swap_mb()

    def test_run_mode_writes_summary_and_cleans_up_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            args = type(
                "Args",
                (),
                {
                    "llama_server": "llama-server",
                    "model": Path("/tmp/model.gguf"),
                    "drafter": Path("/tmp/drafter.gguf"),
                    "context": 8192,
                    "output_tokens": 16,
                    "draft_n": 3,
                    "draft_cpu_moe_layers": 0,
                },
            )()
            proc = MagicMock()
            proc.pid = 999999
            proc.poll.side_effect = [None, None]
            fake_resp = {
                "content": "ok",
                "stop_type": "stop",
                "timings": {"prompt_n": 10, "predicted_n": 5, "prompt_per_second": 100.0, "predicted_per_second": 40.0},
            }
            with patch("scripts.dspark_benchmark.subprocess.Popen", return_value=proc), \
                 patch("scripts.dspark_benchmark.is_ready", return_value=True), \
                 patch("scripts.dspark_benchmark.post_json", return_value=fake_resp), \
                 patch("scripts.dspark_benchmark.os.getpgid", side_effect=ProcessLookupError), \
                 patch("scripts.dspark_benchmark.read_memory", return_value={"time": 1.0, "swap_used_mb": 12.0, "memory_pressure": "normal"}):
                res = dspark_benchmark.run_mode(args, "off", run_dir, 18080)
            self.assertEqual(res["predicted_tokens"], 5)
            self.assertTrue((run_dir / "off" / "summary.json").is_file())
            self.assertTrue((run_dir / "off" / "memory.jsonl").is_file())
            proc.send_signal.assert_called_once()
            proc.wait.assert_called()

    def test_run_mode_early_exit_writes_failure_summary_and_closes_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            args = type(
                "Args",
                (),
                {
                    "llama_server": "llama-server",
                    "model": Path("/tmp/model.gguf"),
                    "drafter": Path("/tmp/drafter.gguf"),
                    "context": 8192,
                    "output_tokens": 16,
                    "draft_n": 3,
                    "draft_cpu_moe_layers": 0,
                },
            )()
            proc = MagicMock()
            proc.pid = 999998
            proc.poll.return_value = 1
            with patch("scripts.dspark_benchmark.subprocess.Popen", return_value=proc), \
                 patch("scripts.dspark_benchmark.is_ready", return_value=False), \
                 patch("scripts.dspark_benchmark.read_memory", return_value={"time": 1.0, "swap_used_mb": 0.0, "memory_pressure": "normal"}):
                with self.assertRaisesRegex(RuntimeError, "exited during load with code 1"):
                    dspark_benchmark.run_mode(args, "on", run_dir, 18081)
            summary_path = run_dir / "on" / "summary.json"
            self.assertTrue(summary_path.is_file())
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            self.assertEqual(summary["status"], "failed")
            self.assertIn("exited during load with code 1", summary["error"])

    def test_run_mode_signal_escalation_uses_killpg(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            args = type(
                "Args",
                (),
                {
                    "llama_server": "llama-server",
                    "model": Path("/tmp/model.gguf"),
                    "drafter": Path("/tmp/drafter.gguf"),
                    "context": 8192,
                    "output_tokens": 16,
                    "draft_n": 3,
                    "draft_cpu_moe_layers": 0,
                },
            )()
            proc = MagicMock()
            proc.pid = 999997
            proc.poll.side_effect = [None, None]
            import subprocess as sp
            proc.wait.side_effect = [sp.TimeoutExpired(cmd="llama-server", timeout=30), sp.TimeoutExpired(cmd="llama-server", timeout=10), 0]
            fake_resp = {"content": "ok", "stop_type": "stop", "timings": {"prompt_n": 1, "predicted_n": 1}}
            signals_sent = []
            with patch("scripts.dspark_benchmark.subprocess.Popen", return_value=proc), \
                 patch("scripts.dspark_benchmark.is_ready", return_value=True), \
                 patch("scripts.dspark_benchmark.post_json", return_value=fake_resp), \
                 patch("scripts.dspark_benchmark.os.getpgid", return_value=999997), \
                 patch("scripts.dspark_benchmark.os.killpg", side_effect=lambda pgid, sig: signals_sent.append(sig)), \
                 patch("scripts.dspark_benchmark.read_memory", return_value={"time": 1.0, "swap_used_mb": 0.0, "memory_pressure": "normal"}):
                dspark_benchmark.run_mode(args, "off", run_dir, 18080)
            self.assertEqual(signals_sent, [dspark_benchmark.signal.SIGINT, dspark_benchmark.signal.SIGTERM, dspark_benchmark.signal.SIGKILL])

    def test_main_precheck_and_existing_run_dir_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing_model = Path(tmp) / "missing.gguf"
            fake_args = type("Args", (), {"model": missing_model, "drafter": missing_model, "run_id": "dup-run"})()
            with patch.object(dspark_benchmark, "parse_args", return_value=fake_args):
                with self.assertRaises(SystemExit):
                    dspark_benchmark.main()

            model_file = Path(tmp) / "model.gguf"
            model_file.write_bytes(b"x")
            dup_dir = dspark_benchmark.ROOT / "runs" / "test-dup-run-guard-nonexistent"
            fake_args2 = type("Args", (), {"model": model_file, "drafter": model_file, "run_id": "dup-run"})()
            with patch.object(dspark_benchmark, "parse_args", return_value=fake_args2), \
                 patch.object(dspark_benchmark, "ROOT", Path(tmp)):
                (Path(tmp) / "runs" / "dup-run").mkdir(parents=True)
                with self.assertRaisesRegex(SystemExit, "run directory already exists"):
                    dspark_benchmark.main()
            self.assertFalse(dup_dir.exists())


if __name__ == "__main__":
    unittest.main()
