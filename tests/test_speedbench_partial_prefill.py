"""A partly measured multi-turn prefill cannot support a request throughput."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.benchmark import speedbench


def sse(processed, cached, ms):
    timings = {"prompt_n": processed, "cache_n": cached, "predicted_n": 2, "predicted_ms": 100}
    if ms is not None:
        timings["prompt_ms"] = ms
    chunk = {"choices": [{"delta": {"content": "ok"}, "finish_reason": "stop"}], "timings": timings}
    return io.BytesIO(("data: " + json.dumps(chunk) + "\n\ndata: [DONE]\n\n").encode())


class PartialPrefillTests(unittest.TestCase):
    def test_two_turn_inputs_require_complete_processed_timing(self):
        # Real SSE adapter and CLI, but no live model or network access.
        cases = {
            "partial": ((4, 8, 100), (6, 2, None), 0, None),
            "reverse": ((4, 8, 0), (6, 2, 100), 0, None),
            "complete": ((4, 8, 100), (6, 2, 100), .2, 50),
            "cached": ((4, 8, 100), (0, 10, None), .1, 40),
            "missing": ((4, 8, None), (6, 2, None), 0, None),
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ds = root / "split.jsonl"
            ds.write_text("".join(json.dumps({"question_id": q, "category": "chat", "turns": ["a", "b"]})
                                  + "\n" for q in cases), encoding="utf-8")
            run = root / "runs" / "fixture"
            args = ["--run-id", "fixture", "--backend", "llama-server", "--dataset-path", str(ds)]
            streams = [sse(*turn) for pair in cases.values() for turn in pair[:2]]
            with (patch.object(speedbench, "ROOT", root),
                  patch.object(speedbench, "check_backend_ready", return_value={}),
                  patch.object(speedbench, "resource_snapshot", return_value={}),
                  patch.object(speedbench.urllib.request, "urlopen", side_effect=streams) as send,
                  redirect_stdout(io.StringIO())):
                self.assertEqual(speedbench.main(args), 0)
                journal = run / "results.jsonl"
                before = journal.read_bytes()
                rows = {r["question_id"]: r for r in map(json.loads, before.splitlines())
                        if r["event"] == "request_end"}
                self.assertEqual(set(rows), set(cases))
                for q, (first, second, seconds, rate) in cases.items():
                    with self.subTest(q=q):
                        self.assertEqual(rows[q]["prompt_tokens"], sum(first[:2]) + sum(second[:2]))
                        self.assertEqual((rows[q]["prefill_seconds"], rows[q]["prefill_tok_s"]), (seconds, rate))
                        self.assertEqual(rows[q]["decode_tok_s"], 20)
                timing = json.loads((run / "timing.json").read_text())
                stats = timing["Prefill Tokens Per Second"]
                self.assertEqual((stats["count"], stats["mean"]), (2, 45))
                self.assertEqual(speedbench.main(args + ["--resume"]), 0)
                self.assertEqual(send.call_count, len(streams))
                self.assertEqual(journal.read_bytes(), before)
