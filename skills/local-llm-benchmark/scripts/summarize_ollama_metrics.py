#!/usr/bin/env python3
"""Extract canonical timing metrics from Ollama JSON or streaming JSONL."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


METRIC_KEYS = {
    "prompt_eval_count",
    "prompt_eval_duration",
    "eval_count",
    "eval_duration",
    "load_duration",
    "total_duration",
}


def candidates(value: Any):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from candidates(child)
    elif isinstance(value, list):
        for child in value:
            yield from candidates(child)


def load_values(path: Path) -> list[Any]:
    text = path.read_text(encoding="utf-8")
    try:
        return [json.loads(text)]
    except json.JSONDecodeError:
        values = []
        for line_no, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                values.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSONL at line {line_no}: {exc}") from exc
        return values


def seconds(value: Any) -> float | None:
    if value is None:
        return None
    return float(value) / 1_000_000_000


def rate(count: Any, duration: Any) -> float | None:
    if count is None or duration in (None, 0):
        return None
    return float(count) / (float(duration) / 1_000_000_000)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()

    selected = None
    for value in load_values(args.input):
        for item in candidates(value):
            if METRIC_KEYS.intersection(item) and (
                item.get("done") is True or "eval_duration" in item
            ):
                selected = item

    if selected is None:
        sys.stderr.write("no terminal Ollama metrics object found\n")
        return 2

    result = {
        "prompt_tokens": selected.get("prompt_eval_count"),
        "output_tokens": selected.get("eval_count"),
        "prefill_seconds": seconds(selected.get("prompt_eval_duration")),
        "decode_seconds": seconds(selected.get("eval_duration")),
        "load_seconds": seconds(selected.get("load_duration")),
        "total_seconds": seconds(selected.get("total_duration")),
        "prefill_tokens_per_second": rate(
            selected.get("prompt_eval_count"), selected.get("prompt_eval_duration")
        ),
        "decode_tokens_per_second": rate(
            selected.get("eval_count"), selected.get("eval_duration")
        ),
        "done": selected.get("done"),
        "done_reason": selected.get("done_reason"),
    }
    sys.stdout.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
