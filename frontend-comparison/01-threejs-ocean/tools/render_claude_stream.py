#!/usr/bin/env python3
"""Render Claude Code stream-json as concise live terminal activity."""

from __future__ import annotations

import json
import sys


for raw in sys.stdin:
    try:
        event = json.loads(raw)
    except json.JSONDecodeError:
        print(raw.rstrip(), flush=True)
        continue
    kind = event.get("type")
    if kind == "assistant":
        for block in event.get("message", {}).get("content", []):
            if block.get("type") == "tool_use":
                detail = block.get("input", {})
                target = detail.get("file_path") or detail.get("path") or detail.get("command") or ""
                print(f"[tool] {block.get('name', '?')} {str(target)[:180]}", flush=True)
            elif block.get("type") == "text" and block.get("text"):
                print(block["text"], flush=True)
    elif kind == "result":
        print(f"[result] subtype={event.get('subtype')} turns={event.get('num_turns')} cost={event.get('total_cost_usd')}", flush=True)
        if event.get("result"):
            print(event["result"], flush=True)
    elif kind == "system" and event.get("subtype") == "thinking_tokens":
        continue
    elif kind == "stream_event":
        continue
    elif kind in {"system", "rate_limit_event"}:
        print(f"[{kind}] {event.get('subtype', '')}", flush=True)
