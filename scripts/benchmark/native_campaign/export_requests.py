"""Publish only numeric per-call measurements from reviewed native campaigns."""

import argparse
import csv
import math
import re
from datetime import datetime
from pathlib import Path

from ..benchmark_io import read_json
from .audit import notification, require, rows

DEFAULT = Path("artifacts/Qwen4本机评测/数据与复现/量化草稿与整卷复核.json")
USAGE = ("input_tokens", "cached_tokens", "output_tokens", "thinking_tokens")
COUNTERS = (
    "prefill_input_tokens",
    "prefill_wall_ms",
    "decode_output_tokens",
    "decode_wall_ms",
    "drafted_tokens",
    "accepted_draft_tokens",
)


def number(value):
    if value is not None:
        require(
            type(value) in (float, int) and math.isfinite(value) and value >= 0, "Invalid numeric field"
        )
    return value


def public_row(call, run, project, ordinal, post):
    for label in (run, project):
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", label), "Unsafe label")
    terminal = call.get("terminal") is True
    status = number(call.get("http_status"))
    usage = call.get("usage") or {}
    delta = call.get("native_counter_delta") or {}
    start, end = call.get("start_epoch"), call.get("end_epoch")
    seconds = end - start if None not in (start, end) else None
    data = {
        "run_id": run,
        "project": project,
        "ordinal": number(ordinal),
        "http_status": status,
        "terminal": int(terminal),
        "confirmed": int(terminal and status == 200 and bool(delta) and bool(usage)),
        "post_result_notification": int(post),
        "seconds": number(seconds),
        "ttft_seconds": number(call.get("ttft_seconds")),
        "input_tokens": number(usage.get("input_tokens")),
        "cached_tokens": number(usage.get("cache_read_input_tokens")),
        "output_tokens": number(usage.get("output_tokens")),
        "thinking_tokens": number((usage.get("output_tokens_details") or {}).get("thinking_tokens")),
        **{key: number(delta.get(key)) for key in COUNTERS},
    }
    data["missing"] = "|".join(k for k, v in data.items() if v is None)
    return data


def collect(case, run, project):
    first = next(
        (
            x
            for x in rows(case / "claude.stream.jsonl")
            if x.get("type") == "result" and x.get("subtype") == "success" and not x.get("is_error")
        ),
        None,
    )
    cutoff = (
        datetime.fromisoformat(first["written_at"].replace("Z", "+00:00")).timestamp()  # noqa: FURB162 - Python 3.10
        if first
        else math.inf
    )
    seen = set()
    for call in rows(case / "requests.jsonl"):
        path = call.get("path", "").split("?")[0]
        if path == "/v1/messages/count_tokens":
            continue
        rid = call["request_id"]
        require(re.fullmatch(r"request-\d+", rid) and rid not in seen, "Invalid or duplicate call")
        require(path == "/v1/messages" or (not path and call.get("error")), "Unknown HTTP record")
        seen.add(rid)
        post = call.get("start_epoch", 0) > cutoff
        if post:
            require(notification(read_json(case / (rid + ".request.json"))), "Unreviewed follow-up")
        yield public_row(call, run, project, len(seen), post)
    require(seen == {p.name.split(".")[0] for p in case.glob("request-*.request.json")}, "Incomplete log")


def reconcile(items, ref):
    good = [x for x in items if x["confirmed"]]
    require(len(items) - len(good) == ref.get("unverified", 0), "Unverified count changed")
    require(len(items) == ref.get("calls", len(items)), "Request count changed")
    for field in USAGE:
        require(sum(x[field] for x in good if x[field] is not None) == ref[field], "Mismatch: " + field)
    for stage, field in (("prefill", "prefill_input_tokens"), ("decode", "decode_output_tokens")):
        rate = sum(x[field] for x in good) * 1000 / sum(x[stage + "_wall_ms"] for x in good)
        require(math.isclose(rate, ref[stage + "_tok_s"], abs_tol=1e-6), "Mismatch: " + stage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, default=DEFAULT)
    parser.add_argument("--runs", type=Path, default=Path("runs"))
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    data = read_json(args.summary)
    records, visited = [], set()
    for ref in [*data["frontends"], data["game"], data["game_followup"]]:
        project = ref["project"]
        items = []
        for run in ref.get("source") or [ref["run_id"]]:
            require((run, project) not in visited, "Duplicate source")
            require(
                all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", x) for x in (run, project)), "Unsafe path"
            )
            visited.add((run, project))
            items.extend(collect(args.runs / run / "cases" / project, run, project))
        reconcile(items, ref)
        records.extend(items)
    with args.output.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    print(
        "rows",
        len(records),
        "confirmed",
        sum(x["confirmed"] for x in records),
        "notifications",
        sum(x["post_result_notification"] for x in records),
    )


if __name__ == "__main__":
    main()
