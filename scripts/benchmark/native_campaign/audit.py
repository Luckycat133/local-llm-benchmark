"""Reconcile local Claude Code evidence. Never export prompt or response text."""

from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import datetime
from pathlib import Path

from .. import benchmark_telemetry as telemetry
from ..benchmark_io import read_json
from ..export_native_frontend_eval import response_tail

# Exact digest of Claude Code 2.1.339's native Git attribution reminder.
ATTRIBUTION = "6f46cca4983803f5f10a2f0d46f9fe7e265bc6c21216a9f70c2bda2c6da79e34"
LEVELS = ("none", "low", "high", "xhigh")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def rows(path):
    # An incomplete final line is evidence of an interrupted attempt.
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def energy(path, intervals):
    """Integrate actual DC samples only over disjoint agent intervals."""
    samples = telemetry.read_mactop_samples(path) if path.exists() else []
    dc = [
        telemetry.normalize_power_sample({"timestamp": x["timestamp"], "dc_in_power": x["dc_in_power"]})
        for x in samples
        if type(x.get("dc_in_power")) in (float, int)
        and math.isfinite(x["dc_in_power"])
        and x["dc_in_power"] > 0
    ]
    parts = []
    previous_end = -math.inf
    for interval in intervals:
        start, end = interval["start_epoch"], interval["end_epoch"]
        require(previous_end <= start < end and math.isfinite(end), "Invalid or overlapping intervals")
        previous_end = end
        part = telemetry.power_summary(dc, start, end)
        parts.append(
            part
            or {
                "wall_seconds": end - start,
                "coverage_seconds": 0,
                "coverage_ratio": 0,
                "system_energy_j": None,
            }
        )
    require(parts, "Missing intervals")
    combined = telemetry.combine_power_intervals(parts)
    wh = combined["system_energy_j"]
    wh = None if wh is None else wh / 3600
    coverage = combined["coverage_ratio"]
    return {
        "seconds": combined["wall_seconds"],
        "dc_coverage": coverage,
        "observed_wh": wh,
        "wh": wh if coverage >= 0.95 else None,
    }


def text_parts(message):
    content = message["content"]
    if isinstance(content, str):
        return [content]
    return [block["text"] for block in content if block.get("type") == "text"]


def check_prompt(messages, prompt, prior=None):
    users = [m for m in messages if m.get("role") == "user"]
    require(users, "No user message")
    original = prior or prompt
    pieces = text_parts(users[0])
    require(
        pieces == [original]
        or (len(pieces) == 2 and digest(pieces[0]) == ATTRIBUTION and pieces[1] == original),
        "Original prompt changed",
    )
    if isinstance(users[0]["content"], list):
        require(len(users[0]["content"]) == len(pieces), "Extra content on first turn")
    if prior:
        require(
            len(users) >= 2
            and any(m.get("role") == "assistant" for m in messages)
            and text_parts(users[-1]) == [prompt],
            "Missing history or wrong follow-up",
        )


def notification(payload):
    message = payload["messages"][-1]
    pieces = text_parts(message)
    return (
        message["role"] in ("user", "system")
        and bool(pieces)
        and (isinstance(message["content"], str) or len(pieces) == len(message["content"]))
        and all(
            re.match(r"^(?:<system-reminder>\s*)?\[SYSTEM NOTIFICATION - NOT USER INPUT", t) for t in pieces
        )
    )


def check_budget(value):
    if isinstance(value, dict):
        require(
            not {"budget_tokens", "thinking_token_budget", "max_thinking_tokens"} & value.keys(),
            "Unexpected thinking budget",
        )
        for child in value.values():
            check_budget(child)
    elif isinstance(value, list):
        for child in value:
            check_budget(child)


def snapshots(case, sid):
    require(re.fullmatch(r"[a-zA-Z0-9-]+", sid), "Unsafe session ID")
    private = case / "claude-config" / "projects"
    files = list(private.rglob(sid + ".jsonl"))
    require(
        len(files) == 1 and files[0].resolve().is_relative_to(private.resolve()), "Missing private session"
    )
    pairs = set()
    for event in rows(files[0]):
        block = event.get("attachment") or {}
        if block.get("type") == "prompt_snapshot" and block.get("cliPrefix"):
            pairs.add((block["cliPrefix"], "\n\n".join(block["systemPrompt"])))
    require(pairs, "Missing native prompt snapshots")
    return pairs


def verify_call(
    case, call, effort, model, prompt=None, prior=None, paper=False, known=None, expected_instance=None
):
    rid = call["request_id"]
    require(re.fullmatch(r"request-\d+", rid), "Invalid request ID")
    require(call.get("http_status") == 200 and call.get("terminal") is True, rid + " missing terminal")
    payload = read_json(case / (rid + ".request.json"))
    client = read_json(case / (rid + ".client-request.json"))
    client["max_tokens"] = payload["max_tokens"]
    require(client == payload and payload["model"] == model, rid + " changed request or model")
    check_budget(payload)
    if known:
        blocks = [block["text"] for block in payload["system"]]
        require(
            len(blocks) == 3
            and tuple(blocks[1:]) in known
            and re.fullmatch(
                r"x-anthropic-billing-header: cc_version=[0-9.]+(?:[a-f0-9]{3})?; cc_entrypoint=sdk-cli;",
                blocks[0],
            ),
            rid + " unknown native system blocks",
        )
    if prompt:
        check_prompt(payload["messages"], prompt, prior)
    if paper:
        require(
            not payload.get("tools")
            and len(payload["messages"]) == 1
            and text_parts(payload["messages"][0]) == [prompt],
            "Paper must be a single isolated turn",
        )
    status = read_json(case / (rid + ".status.json"))
    before, after = status["before"], status["after"]
    instance = before["instance"]["id"]
    require(not expected_instance or instance == expected_instance, rid + " preflight backend changed")
    for snapshot in (before, after):
        require(
            instance
            and instance == snapshot["instance"]["id"]
            and snapshot["instance"]["model"] == model
            and snapshot["reasoning_effort"] == effort,
            rid + " backend identity or effort changed",
        )
        require(
            payload["max_tokens"] == snapshot["capabilities"]["max_context_tokens"] > 0,
            rid + " output policy mismatch",
        )
    tail = response_tail(case / (rid + ".response.raw"))
    usage = call["usage"]
    require(
        tail["message_stop"]
        and not tail["sse_error"]
        and tail["stop_reason"] in (("end_turn",) if paper else ("end_turn", "tool_use"))
        and all(
            usage.get(k) == tail["usage"].get(k)
            for k in ("input_tokens", "output_tokens", "output_tokens_details", "cache_read_input_tokens")
        ),
        rid + " SSE stop or usage mismatch",
    )
    delta = call["native_counter_delta"]
    counts = {}
    for name in ("prefill_input_tokens", "prefill_wall_ms", "decode_output_tokens", "decode_wall_ms"):
        value = after["metrics"][name] - before["metrics"][name]
        require(
            math.isfinite(value) and value >= 0 and value == delta[name], rid + " native counter mismatch"
        )
        counts[name] = value
    thought = usage.get("output_tokens_details", {}).get("thinking_tokens", 0 if effort == "none" else None)
    output = usage["output_tokens"]
    require(output > 0 and (thought is None or 0 <= thought <= output), rid + " invalid usage")
    mismatch = (
        usage["input_tokens"] != counts["prefill_input_tokens"] or output != counts["decode_output_tokens"]
    )
    cached = usage["cache_read_input_tokens"]
    if paper:
        require(
            not cached and not mismatch and thought is not None and (thought == 0) == (effort == "none"),
            "Paper not cold or inconsistent reasoning/usage",
        )
    return dict(
        request_id=rid,
        input_tokens=usage["input_tokens"],
        cached_tokens=cached,
        output_tokens=output,
        thinking_tokens=thought,
        counter_mismatch=mismatch,
        seconds=call["end_epoch"] - call["start_epoch"],
        ttft_seconds=call.get("ttft_seconds"),
        client_effort=payload.get("output_config", {}).get("effort"),
        notification=notification(payload),
        **counts,
    )


def aggregate(calls):
    require(calls, "No generation requests")
    fields = (
        "input_tokens",
        "cached_tokens",
        "output_tokens",
        "thinking_tokens",
        "prefill_input_tokens",
        "decode_output_tokens",
        "prefill_wall_ms",
        "decode_wall_ms",
    )
    out = {k: sum(c[k] for c in calls) if all(c[k] is not None for c in calls) else None for k in fields}
    for stage, key in (("prefill", "prefill_input_tokens"), ("decode", "decode_output_tokens")):
        ms = out[stage + "_wall_ms"]
        out[stage + "_tok_s"] = 1000 * out[key] / ms if ms else None
    out["counter_mismatches"] = [c["request_id"] for c in calls if c["counter_mismatch"]]
    return dict(generations=len(calls), **out)


def audit(case: Path, prompt, effort, *, prior=None, paper=False, expected_session=None):
    launch = read_json(case / "launch.json")
    sid = launch["session_id"]
    require(sid and (not expected_session or expected_session == sid), "Unexpected session")
    argv = launch["argv"]
    model = argv[argv.index("--model") + 1]
    if paper:
        require(launch["prompt_sha256"] == digest(prompt), "Wrong paper")
    else:
        require(
            (case / "prompt.txt").read_text().strip() == prompt == argv[argv.index("-p") + 1],
            "Launch prompt mismatch",
        )
        require(("--resume" in argv) == bool(prior), "Supply the prior project for resumed sessions")
        if prior:
            require(argv[argv.index("--resume") + 1] == sid, "Resume ID mismatch")
            for name in ("lineage.json", "resumed.json"):
                require(read_json(case / name)["sid"] == sid, "Resume evidence mismatch")
    known = None if paper else snapshots(case, sid)
    results = [x for x in rows(case / "claude.stream.jsonl") if x["type"] == "result"]
    require(
        results
        and all(
            r["session_id"] == sid and not r.get("is_error") and r.get("subtype") == "success"
            for r in results
        ),
        "Missing or failed client terminal",
    )
    first = results[0]
    require(first.get("result", "").strip(), "Empty client answer")
    cutoff = datetime.fromisoformat(first["written_at"].replace("Z", "+00:00")).timestamp()  # noqa: FURB162 - Python 3.10 accepts offsets, not Z
    calls, ignored = [], 0
    seen = set()
    for call in rows(case / "requests.jsonl"):
        require(not call.get("error"), "Unresolved request error")
        if call["path"].split("?")[0] != "/v1/messages":
            ignored += 1
            continue
        require(call["request_id"] not in seen, "Duplicate request")
        seen.add(call["request_id"])
        item = verify_call(
            case,
            call,
            effort,
            model,
            None if calls else prompt,
            prior,
            paper,
            known,
            launch.get("instance"),
        )
        item["post_result"] = call["start_epoch"] > cutoff
        if item["post_result"]:
            require(item["notification"], "Unexpected follow-up after first result")
        calls.append(item)
    require(
        seen == {p.name.split(".")[0] for p in case.glob("request-*.request.json")},
        "Unmatched captured request",
    )
    if paper:
        require(len(calls) == len(results) == 1, "Expected one paper submission")
        require((case / "answer.txt").read_text() == first["result"], "Paper answer changed")
        intervals = [read_json(case / "interval.json")] if (case / "interval.json").exists() else []
    else:
        intervals = list(rows(case / "agent-intervals.jsonl"))
        require(intervals and intervals[-1]["exit_code"] == 0, "Missing successful client exit")
    require(not intervals or intervals[-1].get("exit_code", 0) == 0, "Failed client exit")
    main = [c for c in calls if not c["post_result"]]
    power = energy(case / "raw/macmon.jsonl", intervals) if intervals else None
    return {
        "prompt_sha256": digest(prompt),
        "effort": effort,
        "ignored_http": ignored,
        "post_result_notifications": len(calls) - len(main),
        "first_result_seconds": first["duration_ms"] / 1000,
        "through_first_result": aggregate(main),
        "full_session": aggregate(calls),
        "full_interval": power,
        "calls": calls,
        "review_required": True,
    }
