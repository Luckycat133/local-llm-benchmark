"""Regression coverage for Splash's explicitly different timing/count contract."""

import io
import json
import unittest

from scripts.benchmark.speedbench_backends import stream_llama_server_chat_turn


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class SplashMetricsTests(unittest.TestCase):
    def run_stream(self, events):
        raw = b"".join(b"data: " + json.dumps(x).encode() + b"\n\n" for x in events)
        raw += b"data: [DONE]\n\n"
        return stream_llama_server_chat_turn(
            "http://localhost:8000",
            "test",
            [{"role": "user", "content": "hi"}],
            max_tokens=100,
            urlopen_fn=lambda *_a, **_k: Response(raw),
        )

    def test_cached_prompt_and_first_speculative_batch_are_not_double_counted(self):
        result = self.run_stream(
            [
                {"choices": [{"delta": {"reasoning_content": "thinking"}}]},
                {
                    "choices": [{"delta": {}, "finish_reason": "length"}],
                    "usage": {"prompt_tokens": 32768, "completion_tokens": 100},
                    "timings": {
                        "prompt_n": 32768,
                        "cache_n": 30000,
                        "prompt_ms": 2000,
                        "predicted_n": 100,
                        "predicted_ms": 1000,
                    },
                    "metrics": {
                        "prefill": {"tokens": 2768},
                        "decode": {"tokens": 93},
                        "request_latency": {
                            "start_to_first_token_ms": 2000,
                            "first_token_to_done_ms": 1000,
                        },
                        "speculation": {
                            "drafted_tokens": 180,
                            "accepted_draft_tokens": 70,
                            "cycles": 30,
                        },
                    },
                },
            ]
        )
        self.assertEqual(result["prompt_tokens"], 32768)
        self.assertEqual(result["processed_prompt_tokens"], 2768)
        self.assertEqual(result["prefill_tok_s"], 1384)
        self.assertEqual(result["decode_tok_s"], 93)
        self.assertEqual(result["decode_measured_tokens"], 93)
        self.assertEqual(result["timing_source"], "splash_request_intervals")
        self.assertTrue(result["done_received"])

    def test_usage_cannot_turn_a_truncated_stream_into_success(self):
        with self.assertRaisesRegex(RuntimeError, "terminal finish_reason"):
            self.run_stream([{"usage": {"prompt_tokens": 10, "completion_tokens": 5}}])

    def test_empty_terminal_has_no_invented_first_token(self):
        result = self.run_stream(
            [{"choices": [{"delta": {}, "finish_reason": "stop"}]}]
        )
        self.assertIsNone(result["ttft_seconds"])


if __name__ == "__main__":
    unittest.main()
