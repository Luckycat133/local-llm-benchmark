from __future__ import annotations

import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from scripts.benchmark.benchmark_io import (
    atomic_json,
    has_case_event,
    read_gzip,
    run_command,
    safe_name,
    swap_used_gib,
    write_gzip,
)


class BenchmarkIOTests(unittest.TestCase):
    def test_concurrent_writers_and_failed_serialization(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"

            def save(index: int) -> None:
                atomic_json(path, {"writer": index, "payload": [index] * 100})

            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(save, range(32)))

            result = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(result["payload"], [result["writer"]] * 100)
            with self.assertRaises(TypeError):
                atomic_json(path, {"invalid": object()})
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), result)
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_atomic_write_gzip_roundtrip_under_concurrency(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            gz_path = Path(directory) / "evidence.txt.gz"

            def compress_worker(index: int) -> None:
                payload = f"worker-{index}:" + ("x" * 2048)
                meta = write_gzip(gz_path, payload)
                self.assertEqual(meta["bytes"], len(payload.encode("utf-8")))
                self.assertGreater(meta["compressed_bytes"], 0)

            with ThreadPoolExecutor(max_workers=6) as pool:
                list(pool.map(compress_worker, range(18)))

            restored = read_gzip(gz_path)
            self.assertTrue(restored.startswith("worker-"))
            self.assertEqual(len(restored.split(":", 1)[1]), 2048)
            self.assertEqual(list(gz_path.parent.iterdir()), [gz_path])

    def test_has_case_event_ignores_non_object_jsonl_rows_and_honors_strict(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "results.jsonl"
            log.write_text(
                "\n".join(
                    [
                        "[]",
                        "42",
                        "null",
                        '{"case_id":"c1","event":"case_end"}',
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            self.assertTrue(has_case_event(log, "c1", "case_end"))
            self.assertFalse(has_case_event(log, "c2", "case_end"))

            corrupt = Path(directory) / "corrupt.jsonl"
            corrupt.write_text("{bad json\n", encoding="utf-8")
            self.assertFalse(has_case_event(corrupt, "c1", "case_end", strict=False))
            with self.assertRaises(ValueError):
                has_case_event(corrupt, "c1", "case_end", strict=True)

    def test_swap_used_gib_and_safe_name_and_run_command_guards(self) -> None:
        self.assertEqual(swap_used_gib("used = 512.00M"), 0.5)
        self.assertEqual(swap_used_gib("used = 2.5G"), 2.5)
        self.assertEqual(swap_used_gib("used = 1048576K"), 1.0)
        self.assertIsNone(swap_used_gib("used = ...M"))

        self.assertEqual(safe_name(".."), "_")
        self.assertEqual(safe_name("."), "_")
        self.assertEqual(safe_name(""), "_")
        self.assertEqual(safe_name("Qwen3.8/35B:Q4"), "Qwen3.8_35B_Q4")

        bad_cmd = run_command("sysctl vm.swapusage")  # type: ignore[arg-type]
        self.assertIn("ValueError", bad_cmd["error"])
        bad_timeout = run_command(["echo", "ok"], timeout=0)
        self.assertIn("ValueError", bad_timeout["error"])


if __name__ == "__main__":
    unittest.main()
