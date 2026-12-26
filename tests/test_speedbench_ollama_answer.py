"""Ollama SPEED-Bench must not score an empty/tool-only turn as an answer."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.benchmark import speedbench


def wire(*chunks):
    return io.BytesIO(b"".join(json.dumps(c).encode() + b"\n" for c in chunks))


def terminal(answer="answer", tokens=3, **overrides):
    return {"message": {"content": answer}, "done": True, "eval_count": tokens,
            "done_reason": "stop", **overrides}


class OllamaAnswerTests(unittest.TestCase):
    def turn(self, *chunks):
        return speedbench.stream_ollama_chat_turn(
            "http://offline.invalid", "fixture", [{"role": "user", "content": "test"}],
            max_tokens=8, urlopen_fn=lambda *a, **k: wire(*chunks), log_wait_seconds=0,
        )

    def test_done_requires_visible_text_and_integer_generation_count(self):
        for text in ("", " \t\n"):
            with self.subTest(text=text), self.assertRaisesRegex(RuntimeError, "generated text"):
                self.turn({"message": {"thinking": "reasoning"}, "done": False}, terminal(text))
        for count in (None, 0, -1, True, 2.5, "3"):
            with self.subTest(count=count), self.assertRaisesRegex(RuntimeError, "eval_count"):
                self.turn(terminal(tokens=count))
        chunk = terminal()
        del chunk["eval_count"]
        with self.assertRaisesRegex(RuntimeError, "eval_count"):
            self.turn(chunk)

    def test_keeps_original_text_and_legacy_terminal_without_reason(self):
        fragment = {"message": {"content": " 中文 ", "thinking": "reasoning"}, "done": False}
        for reason in ("stop", "length", None):
            last = terminal("")
            if reason is None:
                del last["done_reason"]
            else:
                last["done_reason"] = reason
            result = self.turn(fragment, last)
            self.assertEqual((result["finish_reason"], result["content"], result["thinking"]),
                             (reason or "stop", " 中文 ", "reasoning"))

    def test_non_text_outputs_not_accepted_as_text(self):
        for reason in ("load", "unload", "error"):
            with self.subTest(reason=reason), self.assertRaisesRegex(RuntimeError, "done_reason"):
                self.turn(terminal(done_reason=reason))
        for at_end in (True, False):
            frame = {"message": {"content": "partial", "tool_calls": [{"function": {"name": "noop"}}]}}
            chunks = [terminal(**frame)] if at_end else [dict(frame, done=False), terminal()]
            with self.subTest(at_end=at_end), self.assertRaisesRegex(RuntimeError, "tool calls"):
                self.turn(*chunks)

    def test_cli_interrupts_failed_multiturn_then_resumes_only_real_answers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "input.jsonl"
            data.write_text(json.dumps({"question_id": "q", "category": "chat", "turns": ["A", "B"]}) + "\n")
            run = root / "runs" / "fixture"
            args = ["--run-id", "fixture", "--backend", "ollama", "--dataset-path", str(data)]
            with (
                patch.object(speedbench, "ROOT", root),
                patch.object(speedbench, "check_backend_ready", return_value={}),
                patch.object(speedbench, "resource_snapshot", return_value={}),
                patch.object(speedbench.urllib.request, "urlopen") as send,
                redirect_stdout(io.StringIO()),
            ):
                send.side_effect = [wire(terminal("first")), wire(terminal("", done_reason="length"))]
                with self.assertRaisesRegex(RuntimeError, "generated text"):
                    speedbench.main(args)
                self.assertEqual(send.call_count, 2)
                state = json.loads((run / "state.json").read_bytes())
                self.assertEqual((state["status"], state["completed_count"]), ("failed", 0))
                self.assertFalse((run / "specbench_responses.jsonl").exists())
                self.assertFalse((run / "scorecard.json").exists())
                self.assertEqual(json.loads((run / "results.jsonl").read_bytes())["event"], "request_start")
                send.side_effect = [wire(terminal("first")), wire(terminal("final", done_reason="length"))]
                self.assertEqual(speedbench.main(args + ["--resume"]), 0)
                self.assertEqual(json.loads((run / "specbench_responses.jsonl").read_bytes())["choices"][0]["turns"],
                                 ["first", "final"])
                self.assertEqual(json.loads((run / "specbench.json").read_bytes())["completed_requests"], 1)
                self.assertEqual(speedbench.main(args + ["--resume"]), 0)
                self.assertEqual(send.call_count, 4)
