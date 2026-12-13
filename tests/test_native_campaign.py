"""Offline fixtures only. No CLI client, server, macmon or GPU is started."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.benchmark.native_campaign.audit import (
    aggregate,
    audit,
    check_budget,
    check_prompt,
    digest,
    energy,
    notification,
)
from scripts.benchmark.native_campaign.paper import grade, preflight


class CampaignTests(unittest.TestCase):
    def test_local_preflight_rejects_redirectable_or_remote_origins(self):
        for url in ("https://example.invalid", "http://127.0.0.1:1/api", "http://127.0.0.1:1@remote"):
            with self.assertRaises(ValueError):
                preflight(url, "none", "local", 1)

    def test_ambiguous_answer_sheets_not_scored(self):
        key = {"1": 0, "2": 342}
        self.assertEqual(grade("FINAL_ANSWERS [0,null]", key)["correct"], 1)
        for answer in ("[false,342]", "[0,342]\nFINAL_ANSWERS [0,342]", "[00,342]", "[0,1234]"):
            self.assertIsNone(grade("FINAL_ANSWERS " + answer, key)["correct"])

    def test_full_history_and_last_user_turn(self):
        messages = [
            {"role": "user", "content": "original"},
            {"role": "assistant", "content": "result"},
            {"role": "user", "content": [{"type": "text", "text": "edit"}]},
        ]
        check_prompt(messages, "edit", "original")
        for bad in (messages[-1:], messages[:2], messages + [{"role": "user", "content": "other"}]):
            with self.assertRaises(ValueError):
                check_prompt(bad, "edit", "original")
        with self.assertRaises(ValueError):
            check_budget({"thinking": {"budget_tokens": 900}})
        self.assertFalse(notification({"messages": messages}))
        messages[-1]["content"] = "<system-reminder>\n[SYSTEM NOTIFICATION - NOT USER INPUT]"
        self.assertTrue(notification({"messages": messages}))

    def test_weighted_rates_use_native_counters_and_exclude_cache(self):
        first = {
            "input_tokens": 8,
            "cached_tokens": 9900,
            "output_tokens": 18,
            "thinking_tokens": 1,
            "prefill_input_tokens": 10,
            "decode_output_tokens": 18,
            "prefill_wall_ms": 2,
            "decode_wall_ms": 20,
            "counter_mismatch": True,
            "request_id": "one",
        }
        other = dict(first, prefill_wall_ms=8, decode_wall_ms=100, counter_mismatch=False)
        result = aggregate([first, other])
        self.assertEqual(result["counter_mismatches"], ["one"])
        self.assertEqual(result["prefill_tok_s"], 2000)
        self.assertEqual(result["decode_tok_s"], 300)

    def test_energy_has_no_power_fallback_or_resume_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "samples"
            raw.write_text(
                "".join(
                    json.dumps(
                        {
                            "timestamp": f"1970-01-01T00:00:0{i}Z",
                            "sys_power": 999,
                            "dc_in_power": 60 if i != 4 else 0,
                        }
                    )
                    + "\n"
                    for i in range(5)
                )
            )
            first = {"start_epoch": 0, "end_epoch": 1}
            result = energy(raw, [first, {"start_epoch": 2, "end_epoch": 3}])
            self.assertAlmostEqual(result["wh"], 120 / 3600)
            self.assertIsNone(energy(raw, [{"start_epoch": 0, "end_epoch": 4}])["wh"])
            with self.assertRaises(ValueError):
                energy(raw, [first, first])

    def test_full_paper_fixture_reconciles_terminal_and_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def save(name, value):
                (root / name).write_text(json.dumps(value) + "\n")

            save(
                "launch.json",
                {
                    "session_id": "s",
                    "argv": ["claude", "--model", "local"],
                    "prompt_sha256": digest("paper"),
                },
            )
            save(
                "claude.stream.jsonl",
                {
                    "type": "result",
                    "session_id": "s",
                    "subtype": "success",
                    "result": "answer",
                    "written_at": "2026-12-01T00:00:00Z",
                    "duration_ms": 1000,
                },
            )
            (root / "answer.txt").write_text("answer")
            usage = {"input_tokens": 2, "output_tokens": 3, "cache_read_input_tokens": 0}
            metrics = {
                "prefill_input_tokens": 2,
                "prefill_wall_ms": 1,
                "decode_output_tokens": 3,
                "decode_wall_ms": 2,
            }
            state = {
                "instance": {"model": "local", "id": 1},
                "reasoning_effort": "none",
                "capabilities": {"max_context_tokens": 8192},
            }
            save(
                "request-1.status.json",
                {
                    "before": dict(state, metrics=dict.fromkeys(metrics, 0)),
                    "after": dict(state, metrics=metrics),
                },
            )
            payload = {"model": "local", "messages": [{"role": "user", "content": "paper"}]}
            save("request-1.client-request.json", dict(payload, max_tokens=100))
            save("request-1.request.json", dict(payload, max_tokens=8192))
            delta = {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": usage}
            (root / "request-1.response.raw").write_text(
                "data: " + json.dumps(delta) + '\ndata: {"type":"message_stop"}\n'
            )
            save(
                "requests.jsonl",
                {
                    "path": "/v1/messages?beta=true",
                    "request_id": "request-1",
                    "http_status": 200,
                    "terminal": True,
                    "usage": usage,
                    "native_counter_delta": metrics,
                    "start_epoch": 1,
                    "end_epoch": 2,
                },
            )
            with (root / "requests.jsonl").open("a") as stream:
                stream.write('{"path":"/v1/messages/count_tokens"}\n')
            report = audit(root, "paper", "none", paper=True)
            self.assertEqual(report["ignored_http"], 1)
            self.assertIsNone(report["full_interval"])
            self.assertNotIn("answer", json.dumps(report))
            save("request-1.request.json", dict(payload, max_tokens=100))
            with self.assertRaisesRegex(ValueError, "output policy"):
                audit(root, "paper", "none", paper=True)


class PublicRequestTests(unittest.TestCase):
    def test_export_excludes_identifiers_and_error_payload(self):
        from scripts.benchmark.native_campaign.export_requests import public_row

        row = public_row(
            {
                "request_id": "private-id",
                "error": "private-message",
                "start_epoch": 14568324,
                "terminal": False,
                "http_status": 503,
            },
            "trial",
            "project",
            1,
            False,
        )
        self.assertEqual(row["confirmed"], 0)
        self.assertIn("input_tokens", row["missing"])
        self.assertNotIn("private", json.dumps(row))
        self.assertNotIn("14568324", json.dumps(row))
        for invalid in ("../unsafe", "=formula", "/absolute"):
            with self.assertRaises(ValueError):
                public_row({}, invalid, "project", 1, False)
        with self.assertRaises(ValueError):
            public_row({"usage": {"input_tokens": "=formula"}}, "trial", "project", 1, False)
