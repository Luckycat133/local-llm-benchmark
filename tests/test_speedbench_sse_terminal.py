"""An incomplete SSE turn cannot become a completed SPEED-Bench request."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.benchmark import speedbench


def stream(text, reason=None, *, done=False, usage=False):
    chunk = {"choices": [{"index": 0, "delta": {"content": text}, "finish_reason": reason}]}
    if usage:
        chunk["usage"] = {"prompt_tokens": 8, "completion_tokens": 1}
    else:
        chunk["timings"] = {"prompt_n": 8, "predicted_n": 1, "predicted_ms": 50}
    data = "data: " + json.dumps(chunk) + "\n\n"
    return io.BytesIO((data + ("data: [DONE]\n\n" if done else "")).encode())


class StreamTerminalTests(unittest.TestCase):
    def turn(self, wire):
        return speedbench.stream_llama_server_chat_turn(
            "http://offline.invalid", "fixture", [{"role": "user", "content": "test"}],
            max_tokens=8, urlopen_fn=lambda *args, **kwargs: wire,
        )

    def test_nonterminal_eof_cannot_turn_partial_metrics_into_stop(self):
        for usage in (False, True):
            with self.subTest(usage=usage), self.assertRaisesRegex(RuntimeError, "without terminal"):
                self.turn(stream("partial", usage=usage))

    def test_existing_terminal_variants_still_work(self):
        self.assertEqual(self.turn(stream("ok", "length"))["finish_reason"], "length")
        self.assertEqual(self.turn(stream("ok", "stop", done=True))["content"], "ok")
        for usage in (False, True):
            self.assertEqual(self.turn(stream("ok", done=True, usage=usage))["output_tokens"], 1)
        with self.assertRaises(RuntimeError):
            self.turn(io.BytesIO(b"data: [DONE]\n\n"))

    def test_terminal_empty_role_is_not_generation(self):
        for reason in (None, "stop", "tool_calls"):
            for tokens in (0, 3):
                with self.subTest(reason=reason, tokens=tokens):
                    delta = {"role": "assistant"}
                    if reason == "tool_calls":
                        delta["tool_calls"] = [{"index": 0, "function": {"name": "noop"}}]
                    chunk = {
                        "choices": [{"delta": delta, "finish_reason": reason}],
                        "usage": {"completion_tokens": tokens},
                    }
                    wire = io.BytesIO(("data: " + json.dumps(chunk) + "\n\ndata: [DONE]\n\n").encode())
                    with self.assertRaisesRegex(RuntimeError, "without generated|unsupported finish_reason"):
                        self.turn(wire)

    def test_reasoning_without_visible_text_is_not_an_answer(self):
        chunk = {
            "choices": [{"delta": {"reasoning_content": "considered alternatives"}, "finish_reason": "length"}],
            "usage": {"completion_tokens": 3},
        }
        with self.assertRaisesRegex(RuntimeError, "without generated"):
            self.turn(io.BytesIO(("data: " + json.dumps(chunk) + "\n\n").encode()))
        chunk["choices"][0]["delta"]["content"] = "answer"
        result = self.turn(io.BytesIO(("data: " + json.dumps(chunk) + "\n\n").encode()))
        self.assertEqual((result["content"], result["thinking"], result["output_tokens"]),
                         ("answer", "considered alternatives", 3))

    def test_text_without_generated_tokens_is_not_a_formal_result(self):
        chunk = {
            "choices": [{"delta": {"content": "visible"}, "finish_reason": "stop"}],
            "usage": {"completion_tokens": 0},
        }
        with self.assertRaisesRegex(RuntimeError, "without generated"):
            self.turn(io.BytesIO(("data: " + json.dumps(chunk) + "\n\n").encode()))

    def test_unsupported_reasons_or_tool_deltas_are_not_answers(self):
        for reason in ("tool_calls", "error", "cancelled", "content_filter", True, {}, "", 0):
            with self.subTest(reason=reason), self.assertRaisesRegex(RuntimeError, "unsupported finish_reason"):
                self.turn(stream("partial text", reason, done=True))
        for field in ("tool_calls", "function_call"):
            chunk = {"choices": [{"delta": {"content": "partial", field: [{"index": 0}]},
                                  "finish_reason": "stop"}], "usage": {"completion_tokens": 3}}
            with self.subTest(field=field), self.assertRaisesRegex(RuntimeError, "tool calls"):
                self.turn(io.BytesIO(("data: " + json.dumps(chunk) + "\n\n").encode()))

    def test_invalid_reported_counts_cannot_be_coerced_or_overridden(self):
        for payload, field in (("usage", "completion_tokens"), ("timings", "predicted_n")):
            for count in (True, False, -1, 1.25, "3", {}, []):
                chunk = {"choices": [{"delta": {"content": "answer"}, "finish_reason": "stop"}],
                         "usage": {"completion_tokens": 3}, "timings": {"predicted_n": 3}}
                chunk[payload][field] = count
                with self.subTest(field=field, count=count), self.assertRaisesRegex(RuntimeError, "invalid .*token count"):
                    self.turn(io.BytesIO(("data: " + json.dumps(chunk) + "\n\n").encode()))

    def test_multiturn_failure_and_explicit_resume(self):
        for cut in (0, 1):
            with self.subTest(cut=cut), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                data = root / "input.jsonl"
                data.write_text(json.dumps({"question_id": "q", "category": "chat", "turns": ["A", "B"]}) + "\n")
                run = root / "runs" / "case"
                args = ["--run-id", "case", "--backend", "llama-server", "--dataset-path", str(data)]
                wires = [stream("first", "stop"), stream("last", "stop")]
                wires[cut] = (stream("partial") if not cut else
                              io.BytesIO(b'data: {"choices":[{"delta":{"role":"assistant"},'
                                         b'"finish_reason":"stop"}],"usage":{"completion_tokens":0}}\n\n'
                                         b'data: [DONE]\n\n'))
                with (
                    patch.object(speedbench, "ROOT", root),
                    patch.object(speedbench, "check_backend_ready", return_value={}),
                    patch.object(speedbench, "resource_snapshot", return_value={}),
                    patch.object(speedbench.urllib.request, "urlopen", side_effect=wires) as send,
                    redirect_stdout(io.StringIO()),
                ):
                    with self.assertRaisesRegex(RuntimeError, "without (terminal|generated)"):
                        speedbench.main(args)
                    self.assertEqual(send.call_count, cut + 1)
                    state = json.loads((run / "state.json").read_bytes())
                    self.assertEqual((state["status"], state["completed_count"]), ("failed", 0))
                    log = run / "results.jsonl"
                    before = log.read_bytes()
                    self.assertEqual([json.loads(s)["event"] for s in before.splitlines()], ["request_start"])
                    answers = run / "specbench_responses.jsonl"
                    self.assertFalse(answers.exists())
                    self.assertFalse((run / "scorecard.json").exists())

                    send.reset_mock()
                    send.side_effect = [stream("first", "stop"), stream("last", "stop", done=True)]
                    self.assertEqual(speedbench.main(args + ["--resume"]), 0)
                    self.assertEqual(send.call_count, 2)
                    self.assertTrue(log.read_bytes().startswith(before))
                    self.assertEqual(json.loads(answers.read_bytes())["choices"][0]["turns"], ["first", "last"])
                    self.assertEqual(json.loads((run / "specbench.json").read_bytes())["completed_requests"], 1)
                    self.assertEqual(speedbench.main(args + ["--resume"]), 0)
                    self.assertEqual(send.call_count, 2)
