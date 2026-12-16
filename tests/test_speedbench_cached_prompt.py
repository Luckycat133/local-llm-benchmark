"""Llama-server cached prompt evidence and offline multi-turn aggregation."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.benchmark import speedbench


def stream(timing, total, *, prompt_ms=10):
    timings = {"predicted_n": 3, "predicted_ms": 30, "prompt_ms": prompt_ms, **timing}
    usage = {"completion_tokens": 3}
    if total is not None:
        usage["prompt_tokens"] = total
    rows = [
        {"choices": [{"delta": {"content": "回答"}, "finish_reason": "stop"}]},
        {"choices": [], "timings": timings, "usage": usage},
    ]
    return io.BytesIO(("".join("data: " + json.dumps(row) + "\n\n" for row in rows)
                       + "data: [DONE]\n\n").encode())


class CachedPromptTests(unittest.TestCase):
    def turn(self, timing, total, **options):
        return speedbench.stream_llama_server_chat_turn(
            "http://offline.invalid", "fixture", [{"role": "user", "content": "test"}],
            max_tokens=8, urlopen_fn=lambda *args, **kwargs: stream(timing, total, **options),
        )

    def test_processed_and_total_are_distinct(self):
        cases = [
            ({"prompt_n": 0, "cache_n": 8}, 8, (0, 8, 8, 0)),
            ({"prompt_n": 0}, 8, (0, 8, 8, 0)),
            ({"prompt_n": 3}, 8, (3, 8, 5, 300)),
            ({"prompt_n": 0}, 0, (0, 0, 0, 0)),
            ({"prompt_n": 0, "cache_n": 8}, None, (0, 8, 8, 0)),
            ({"prompt_n": 3, "cache_n": 5}, 8, (3, 8, 5, 300)),
            ({"cache_n": 3}, 8, (5, 8, 3, 500)),
            ({"cache_n": 8}, 8, (0, 8, 8, 0)),
            ({}, 8, (8, 8, 0, 800)),
            ({"prompt_n": 8}, None, (8, 8, 0, 800)),
        ]
        fields = ("processed_prompt_tokens", "prompt_tokens", "cached_tokens", "prefill_tok_s")
        for timing, total, expected in cases:
            with self.subTest(timing=timing, total=total):
                result = self.turn(timing, total)
                self.assertEqual(tuple(result[field] for field in fields), expected)
        self.assertIsNone(self.turn({"prompt_n": 0, "cache_n": 8}, 8, prompt_ms=0)["prefill_tok_s"])

    def test_unprovable_or_malformed_counts_are_not_guessed(self):
        for timing, total in [
            ({"cache_n": 3}, None), ({"cache_n": 8}, 7),
            ({"prompt_n": 3, "cache_n": 6}, 8),
            ({"prompt_n": 3, "cache_n": 4}, 8),
            ({"prompt_n": 9}, 8),
            ({"prompt_n": False}, 8), ({"cache_n": 2.5}, 8), ({}, "8"),
        ]:
            with self.subTest(timing=timing, total=total), self.assertRaisesRegex(RuntimeError, "prompt|cache_n"):
                self.turn(timing, total)

    def test_multiturn_journal_uses_processed_tokens_and_resume_keeps_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "input.jsonl"
            data.write_text(json.dumps({"question_id": "pair", "category": "chat", "turns": ["A", "B"]}) + "\n")
            run = root / "runs" / "case"
            args = ["--run-id", "case", "--backend", "llama-server", "--dataset-path", str(data)]
            wires = [stream({"prompt_n": 0}, 8), stream({"prompt_n": 3}, 8)]
            with (
                patch.object(speedbench, "ROOT", root),
                patch.object(speedbench, "check_backend_ready", return_value={}),
                patch.object(speedbench, "resource_snapshot", return_value={}),
                patch.object(speedbench.urllib.request, "urlopen", side_effect=wires) as send,
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(speedbench.main(args), 0)
                journal = run / "results.jsonl"
                before = journal.read_bytes()
                row = json.loads(before.splitlines()[-1])
                self.assertEqual((row["prompt_tokens"], row["cached_tokens"], row["prefill_tok_s"]), (16, 13, 150))
                score = json.loads((run / "scorecard.json").read_bytes())
                self.assertEqual(score["timing"]["Prefill Tokens Per Second"]["mean"], 150)
                self.assertEqual(speedbench.main(args + ["--resume"]), 0)
                self.assertEqual(send.call_count, 2)
                self.assertEqual(journal.read_bytes(), before)

    def test_bad_cached_counts_leave_only_pending_start_for_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "input.jsonl"
            cases = [
                {"question_id": "first", "category": "chat", "turns": ["A"]},
                {"question_id": "pending", "category": "chat", "turns": ["B", "C"]},
            ]
            data.write_text("".join(json.dumps(row) + "\n" for row in cases))
            run = root / "runs" / "case"
            args = ["--run-id", "case", "--backend", "llama-server", "--dataset-path", str(data)]
            initial = [stream({"prompt_n": 8}, 8), stream({"prompt_n": 0}, 8),
                       stream({"prompt_n": 3, "cache_n": 6}, 8)]
            with (
                patch.object(speedbench, "ROOT", root),
                patch.object(speedbench, "check_backend_ready", return_value={}),
                patch.object(speedbench, "resource_snapshot", return_value={}),
                patch.object(speedbench.urllib.request, "urlopen", side_effect=initial) as send,
                redirect_stdout(io.StringIO()),
            ):
                with self.assertRaisesRegex(RuntimeError, "contradict"):
                    speedbench.main(args)
                journal = run / "results.jsonl"
                answers = run / "specbench_responses.jsonl"
                before, before_answers = journal.read_bytes(), answers.read_bytes()
                self.assertEqual([json.loads(x)["question_id"] for x in before_answers.splitlines()], ["first"])
                self.assertEqual([json.loads(x)["event"] for x in before.splitlines()],
                                 ["request_start", "request_end", "request_start"])
                self.assertFalse((run / "scorecard.json").exists())
                send.reset_mock()
                send.side_effect = [stream({"prompt_n": 0}, 8), stream({"cache_n": 5}, 8)]
                self.assertEqual(speedbench.main(args + ["--resume"]), 0)
                self.assertEqual(send.call_count, 2)
                self.assertTrue(journal.read_bytes().startswith(before))
                self.assertTrue(answers.read_bytes().startswith(before_answers))
                self.assertEqual(json.loads(journal.read_bytes().splitlines()[-1])["prefill_tok_s"], 150)
                self.assertEqual(speedbench.main(args + ["--resume"]), 0)
                self.assertEqual(send.call_count, 2)
