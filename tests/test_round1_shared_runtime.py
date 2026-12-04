"""Regression tests for Round 1 shared runtime, process reaping, telemetry, and atomic I/O."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from scripts.benchmark import (
    benchmark_io,
    benchmark_memory,
    benchmark_prompts,
    benchmark_telemetry,
    mlx_profile_runner,
)

ROOT = Path(__file__).resolve().parents[1]


class Round1SharedRuntimeTests(unittest.TestCase):
    def test_multimodal_io_creates_missing_parent_dirs_and_stages_concurrently(self):
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw) / "nested" / "sub"
            json_path = base / "state.json"
            events_path = base / "events.jsonl"
            csv_path = base / "table.csv"

            def writer(idx: int) -> None:
                benchmark_io.write_multimodal_json(json_path, {"worker": idx, "items": [1, 2, 3]})
                benchmark_io.append_multimodal_event(events_path, {"worker": idx})

            with ThreadPoolExecutor(max_workers=6) as pool:
                list(pool.map(writer, range(24)))

            parsed = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertIn("worker", parsed)
            self.assertTrue(json_path.read_text(encoding="utf-8").endswith("\n"))
            lines = [json.loads(ln) for ln in events_path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(lines), 24)
            self.assertEqual(list(base.glob(".benchmark-*")), [])

            benchmark_io.atomic_csv(
                csv_path,
                ["k", "v"],
                [{"k": "a", "v": 1, "extra": 9}, {"k": "b", "v": 2}],
            )
            self.assertEqual(csv_path.read_text(encoding="utf-8"), "k,v\na,1\nb,2\n")

    def test_window_runner_import_does_not_mutate_global_path(self):
        original_path = os.environ.get("PATH", "")
        spec = importlib.util.spec_from_file_location(
            "window_runner_import_check",
            ROOT / "scripts" / "benchmark" / "run_mlx_speedbench_window.py",
        )
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(os.environ.get("PATH", ""), original_path)
        self.assertIn("/opt/homebrew/bin", mlx_profile_runner.build_runtime_path(original_path))

    def test_start_managed_server_reaps_process_group_on_readiness_timeout(self):
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            pid_marker = tmp / "child.pid"
            log_path = tmp / "logs" / "server.log"
            profile = {
                "model": "demo-mlx-model",
                "server_launch": {
                    "command": [
                        sys.executable,
                        "-u",
                        "-c",
                        (
                            "import os, time\n"
                            f"open({str(pid_marker)!r}, 'w').write(str(os.getpid()))\n"
                            "print('booting', flush=True)\n"
                            "time.sleep(60)\n"
                        ),
                    ],
                    "cwd": str(tmp),
                    "env": {"DEMO_FLAG": "1"},
                    "cold_kv_env": {"APC_ENABLED": "0"},
                },
            }
            with self.assertRaises(TimeoutError):
                mlx_profile_runner.start_managed_server(
                    profile,
                    {},
                    port=59999,
                    draft_block_size=None,
                    warm_kv=False,
                    log_path=log_path,
                    timeout_seconds=0.35,
                    poll_interval=0.1,
                )
            self.assertTrue(pid_marker.exists())
            spawned_pid = int(pid_marker.read_text(encoding="utf-8").strip())
            # Process group must have been reaped before TimeoutError propagated.
            with self.assertRaises(ProcessLookupError):
                os.kill(spawned_pid, 0)

    def test_mactop_recorder_escalates_to_sigkill_when_sigint_and_sigterm_ignored(self):
        with tempfile.TemporaryDirectory() as raw:
            run_dir = Path(raw)
            recorder = benchmark_telemetry.MactopRecorder(
                run_dir, interval_ms=500, sigint_timeout=0.2, term_timeout=0.2
            )
            stub = subprocess.Popen(
                [
                    sys.executable,
                    "-u",
                    "-c",
                    (
                        "import signal, time\n"
                        "signal.signal(signal.SIGINT, signal.SIG_IGN)\n"
                        "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
                        "print('STUB_READY', flush=True)\n"
                        "time.sleep(60)\n"
                    ),
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            assert stub.stdout is not None
            self.assertEqual(stub.stdout.readline().strip(), "STUB_READY")
            recorder.process = stub
            recorder.stdout = stub.stdout
            recorder.stderr = stub.stderr
            summary = recorder.stop()
            self.assertIsNotNone(stub.poll())
            self.assertEqual(summary["returncode"], stub.returncode)

    def test_resource_sampler_aborts_on_sustained_critical_pressure(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "resources.jsonl"
            aborted = []

            def fake_cmd(argv: list[str], **_kwargs):
                joined = " ".join(argv)
                if "vm.swapusage" in joined:
                    return {"stdout": "vm.swapusage: total = 4096.00M  used = 512.00M  free = 3584.00M"}
                if "memory_pressure" in joined:
                    return {"stdout": "System-wide memory free percentage: 8%"}
                if "pressure_level" in joined:
                    return {"stdout": "4"}
                if "rss=" in joined:
                    return {"stdout": "1048576"}
                return {"stdout": ""}

            sampler = benchmark_telemetry.ResourceSampler(
                path,
                os.getpid(),
                interval_seconds=5,
                critical_grace_seconds=0,
                abort_callback=lambda: aborted.append(True),
                command_fn=fake_cmd,
            )
            sampler._critical_since = time.monotonic() - 1.0
            sampler.start()
            deadline = time.monotonic() + 3.0
            while not sampler.safety_event.is_set() and time.monotonic() < deadline:
                time.sleep(0.05)
            summary = sampler.stop()
            self.assertTrue(aborted)
            self.assertTrue(summary["safety_stop"])
            self.assertAlmostEqual(summary["swap_peak_gib"], 0.5)
            self.assertAlmostEqual(summary["server_rss_peak_gib"], 1.0)
            self.assertEqual(summary["memory_free_min_percent"], 8.0)
            self.assertEqual(summary["free_memory_min_percent"], 8.0)

    def test_deterministic_prompt_builders_preserve_exact_seed_outputs(self):
        doc_bm = benchmark_prompts.generate_filler(256, 42)
        doc_yarn = benchmark_prompts.generate_filler(
            256, 42, line_prefix="DOC-", index_width=8, line_suffix="."
        )
        self.assertTrue(doc_bm.startswith("R000000000 "))
        self.assertTrue(doc_yarn.startswith("DOC-00000000 "))
        self.assertTrue(doc_yarn.splitlines()[0].endswith("."))
        p1, e1 = benchmark_prompts.retrieval_prompt(4096, 4.0, 380027)
        p2, e2 = benchmark_prompts.retrieval_prompt(4096, 4.0, 380027)
        self.assertEqual(p1, p2)
        self.assertEqual(e1, e2)
        self.assertIsNotNone(benchmark_memory.disk_snapshot(ROOT)["free_gib"])


if __name__ == "__main__":
    unittest.main()
