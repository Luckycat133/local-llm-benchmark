"""Reconcile saved evidence only. This script does not judge model answers."""

from pathlib import Path
import hashlib, json, collections, math
import argparse


def read(f):
    return json.loads(f.read_text())


def rows(f):
    return [json.loads(l) for l in f.open() if l.strip()]


def sha(f):
    with f.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def audit(r, base, root, context_tokens):
    task = r["task"]
    p = base / r["attempt"]
    assert (
        sha(p / "work.tar.gz") == r["archive_sha256"]
        and sha(p / "client.jsonl") == r["client_sha256"]
    )
    d = read(p / "receipt.json")
    assert d["client_exit"] == 0 and not d["mock"] and d["case"] == task
    assert read(p / "launch.json")["prompt_sha256"] == sha(
        root.parent / task / "prompt.txt"
    )
    cli = rows(p / "client.jsonl")
    result = [x for x in cli if x.get("type") == "result"][-1]
    assert (
        result["session_id"] == r["session_id"]
        and not result.get("is_error")
        and result["subtype"] == "success"
    )
    client = next(x for x in cli if x.get("subtype") == "init")
    uses = [
        t
        for x in cli
        if x["type"] == "assistant"
        for t in x["message"]["content"]
        if t["type"] == "tool_use"
    ]
    responses = [
        t
        for x in cli
        if x["type"] == "user"
        for t in x["message"]["content"]
        if isinstance(t, dict) and t.get("type") == "tool_result"
    ]
    req = [
        x
        for x in rows(p / "requests.jsonl")
        if x["path"].split("?")[0] == "/v1/messages"
    ]
    assert len(req) == r["requests"]
    if r["unverified"]:
        raise ValueError("Unverified request counters")
    for x in req:
        assert x["terminal"] and x["http_status"] == 200
        d = x["native_counter_delta"]
        assert (
            d["prefill_input_tokens"] == x["usage"]["input_tokens"]
            and d["decode_output_tokens"] == x["usage"]["output_tokens"]
        )
        assert (
            read(p / (x["request_id"] + ".request.json"))["max_tokens"]
            == context_tokens
        )
    for k, m, t in [
        ("prefill_tok_s", "prefill_wall_ms", "prefill_input_tokens"),
        ("decode_tok_s", "decode_wall_ms", "decode_output_tokens"),
    ]:
        assert math.isclose(
            1000
            * sum(x["native_counter_delta"][t] for x in req)
            / sum(x["native_counter_delta"][m] for x in req),
            r[k],
        )
    power = read(p / "power.json")
    assert math.isclose(
        r["dc_in_wh"], power["system_energy_j"] / 3600
    ) and math.isclose(power["wall_seconds"], r["client_seconds"])
    item = {
        k: r[k]
        for k in [
            "task",
            "requests",
            "valid",
            "tool_calls",
            "prefill_tok_s",
            "decode_tok_s",
            "input_tokens",
            "output_tokens",
            "thinking_tokens",
            "cached_tokens",
            "client_seconds",
            "dc_in_wh",
            "dc_coverage",
        ]
    }
    item.update(
        avg_dc_w=power["average_system_power_w"],
        peak_system_memory_gib=power["peak_memory_used_gib"],
        peak_system_swap_gib=power["peak_swap_used_gib"],
        client_version=client.get("claude_code_version"),
        errors_in_tools=sum(bool(t.get("is_error")) for t in responses),
        replies=len(responses),
    )
    item["tools_used"] = dict(collections.Counter(t["name"] for t in uses))
    assert len(uses) == r["tool_calls"]
    return item


def collect(root, context_tokens):
    if not __debug__:
        raise RuntimeError("Run without -O for integrity checks")
    items = {}
    for base in [root, root / "desktop-session"]:
        if not (base / "results.jsonl").is_file():
            continue
        for r in rows(base / "results.jsonl"):
            if r["task"] in items:
                raise ValueError("Duplicate attempt, select the accepted journal first")
            items[r["task"]] = audit(r, base, root, context_tokens)
    if not items:
        raise ValueError("No accepted results found")
    return items


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--context-tokens", type=int, default=1048576)
    args = parser.parse_args()
    result = collect(args.root.resolve(), args.context_tokens)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False, allow_nan=False)
    print("Verified cohorts:", len(result))
