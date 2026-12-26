"""Do not use partial multi-turn decode timings as a request rate."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.benchmark import speedbench


def sse(decode_ms):
    timings = {"prompt_n": 16, "cache_n": 0, "prompt_ms": 100, "predicted_n": 8}
    if decode_ms is not None:
        timings["predicted_ms"] = decode_ms
    chunk = {"choices": [{"delta": {"content": "answer"}, "finish_reason": "stop"}],
             "timings": timings}
    return io.BytesIO(("data: " + json.dumps(chunk) + "\n\ndata: [DONE]\n\n").encode())


class PartialDecodeTests(unittest.TestCase):
    def test_multiturn_partial_and_complete_decode_remain_distinct(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds = root / "fixture.jsonl"
            ds.write_text("".join(json.dumps({"question_id": ident, "category": "chat", "turns": ["A", "B"]}) + "\n"
                                  for ident in ("partial", "complete", "missing", "reverse")))
            run = root / "runs" / "fixture"
            args = ["--run-id", "fixture", "--backend", "llama-server", "--dataset-path", str(ds)]
            wires = [sse(ms) for ms in (250, None, 250, 250, None, None, None, 250)]
            with (
                patch.object(speedbench, "ROOT", root),
                patch.object(speedbench, "check_backend_ready", return_value={}),
                patch.object(speedbench, "resource_snapshot", return_value={}),
                patch.object(speedbench.urllib.request, "urlopen", side_effect=wires) as send,
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(speedbench.main(args), 0)
                results = run / "results.jsonl"
                before = results.read_bytes()
                rows = {row["question_id"]: row for row in map(json.loads, before.splitlines())
                        if row["event"] == "request_end"}
                self.assertEqual(set(rows), {"partial", "complete", "missing", "reverse"})
                for key in ("partial", "missing", "reverse"):
                    self.assertEqual((rows[key]["output_tokens"], rows[key]["decode_seconds"],
                                      rows[key]["decode_tok_s"]), (16, 0, None))
                self.assertEqual((rows["complete"]["decode_seconds"], rows["complete"]["decode_tok_s"]), (.5, 32))
                timing = json.loads((run / "timing.json").read_bytes())
                self.assertEqual(timing["Request Generation Tokens Per Second"]["count"], 1)
                self.assertEqual(timing["Request Generation Step Time (ms)"]["count"], 1)
                self.assertEqual(timing["Request Generation Step Time (ms)"]["mean"], 31.25)
                self.assertIsNotNone(timing["Output TPS"])
                self.assertEqual(speedbench.main(args + ["--resume"]), 0)
                self.assertEqual(send.call_count, 8)
                self.assertEqual(results.read_bytes(), before)
