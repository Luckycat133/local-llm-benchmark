from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import unittest

from scripts.benchmark.benchmark_io import atomic_json


class BenchmarkIOTests(unittest.TestCase):
    def test_concurrent_writers_and_failed_serialization(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"

            def save(index):
                atomic_json(path, {"writer": index, "payload": [index] * 100})

            with ThreadPoolExecutor(max_workers=8) as pool:
                list(pool.map(save, range(32)))

            result = json.loads(path.read_text())
            self.assertEqual(result["payload"], [result["writer"]] * 100)
            with self.assertRaises(TypeError):
                atomic_json(path, {"invalid": object()})
            self.assertEqual(json.loads(path.read_text()), result)
            self.assertEqual(list(path.parent.iterdir()), [path])
