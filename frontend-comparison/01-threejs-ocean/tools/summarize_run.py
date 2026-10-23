#!/usr/bin/env python3
"""Summarize Agent stream, build, browser, resource, and power artifacts."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def load_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except Exception:
        return {}


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(errors="replace").splitlines():
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            rows.append(value)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", type=Path, required=True)
    args = parser.parse_args()
    stream_path = args.artifacts / "claude.stream.jsonl"
    tool_calls = 0
    failed_tool_results = 0
    result = {}
    usage = {}
    terminal_usages = []
    if stream_path.exists():
        for line in stream_path.read_text(errors="replace").splitlines():
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("type") == "assistant":
                tool_calls += sum(
                    block.get("type") == "tool_use"
                    for block in row.get("message", {}).get("content", [])
                )
                usage = row.get("message", {}).get("usage") or usage
            if row.get("type") == "stream_event":
                event = row.get("event") or {}
                if event.get("type") == "message_delta" and isinstance(event.get("usage"), dict):
                    terminal_usages.append(event["usage"])
            if row.get("type") == "user":
                failed_tool_results += sum(
                    bool(block.get("is_error"))
                    for block in row.get("message", {}).get("content", [])
                    if block.get("type") == "tool_result"
                )
            if row.get("type") == "result":
                result = row
    power_text = (args.artifacts / "powermetrics.txt").read_text(errors="replace") if (args.artifacts / "powermetrics.txt").exists() else ""
    watts = [float(value) / 1000 for value in re.findall(r"Combined estimated Power:\s*([0-9.]+) mW", power_text)]
    if not watts:
        watts = [float(value) for value in re.findall(r"Combined estimated Power:\s*([0-9.]+) W", power_text)]
    sampler = load_json(args.artifacts / "resource-summary.json")
    wall = float(sampler.get("wall_seconds") or 0)
    mactop_rows = load_jsonl(args.artifacts / "mactop.json")
    total_watts = [
        float(row["soc_metrics"]["total_power"])
        for row in mactop_rows
        if isinstance(row.get("soc_metrics"), dict)
        and isinstance(row["soc_metrics"].get("total_power"), (int, float))
    ]
    gpu_watts = [
        float(row["soc_metrics"]["gpu_power"])
        for row in mactop_rows
        if isinstance(row.get("soc_metrics"), dict)
        and isinstance(row["soc_metrics"].get("gpu_power"), (int, float))
    ]
    gpu_active = [
        float(row["soc_metrics"]["gpu_active"])
        for row in mactop_rows
        if isinstance(row.get("soc_metrics"), dict)
        and isinstance(row["soc_metrics"].get("gpu_active"), (int, float))
    ]
    memory_used = [
        float(row["memory"]["used"])
        for row in mactop_rows
        if isinstance(row.get("memory"), dict)
        and isinstance(row["memory"].get("used"), (int, float))
    ]
    swap_used = [
        float(row["memory"]["swap_used"])
        for row in mactop_rows
        if isinstance(row.get("memory"), dict)
        and isinstance(row["memory"].get("swap_used"), (int, float))
    ]
    soc_temp = [
        float(row["soc_metrics"]["soc_temp"])
        for row in mactop_rows
        if isinstance(row.get("soc_metrics"), dict)
        and isinstance(row["soc_metrics"].get("soc_temp"), (int, float))
    ]
    stream_usage = {
        key: sum(int(item.get(key) or 0) for item in terminal_usages)
        for key in (
            "input_tokens",
            "output_tokens",
            "cache_read_input_tokens",
            "cache_creation_input_tokens",
        )
    }
    effective_usage = stream_usage if terminal_usages else (result.get("usage") or usage)
    output_tokens = effective_usage.get("output_tokens") or 0
    mactop_average_watts = sum(total_watts) / len(total_watts) if total_watts else None
    mactop_energy_wh = mactop_average_watts * wall / 3600 if mactop_average_watts and wall else None
    summary = {
        "agent_exit_code": int((args.artifacts / "agent.exit-code").read_text().strip()) if (args.artifacts / "agent.exit-code").exists() else None,
        "build_exit_code": int((args.artifacts / "build.exit-code").read_text().strip()) if (args.artifacts / "build.exit-code").exists() else None,
        "tool_calls": tool_calls,
        "failed_tool_results": failed_tool_results,
        "claude_result": {
            "subtype": result.get("subtype"),
            "num_turns": result.get("num_turns"),
            "duration_ms": result.get("duration_ms"),
            "duration_api_ms": result.get("duration_api_ms"),
            "total_cost_usd": result.get("total_cost_usd"),
            "usage": effective_usage,
            "usage_source": "stream_message_delta_sum" if terminal_usages else "result_or_assistant",
            "stream_terminal_turns": len(terminal_usages),
        },
        "resources": sampler,
        "power": {
            "samples": len(watts),
            "average_watts": sum(watts) / len(watts) if watts else None,
            "peak_watts": max(watts) if watts else None,
            "watt_hours_for_agent": (sum(watts) / len(watts)) * wall / 3600 if watts and wall else None,
        },
        "mactop": {
            "samples": len(mactop_rows),
            "average_total_watts": mactop_average_watts,
            "peak_total_watts": max(total_watts) if total_watts else None,
            "average_gpu_watts": sum(gpu_watts) / len(gpu_watts) if gpu_watts else None,
            "average_gpu_utilization_percent": sum(gpu_active) / len(gpu_active) if gpu_active else None,
            "maximum_memory_gib": max(memory_used) / (1024 ** 3) if memory_used else None,
            "maximum_swap_gib": max(swap_used) / (1024 ** 3) if swap_used else None,
            "maximum_soc_celsius": max(soc_temp) if soc_temp else None,
            "energy_wh_for_agent": mactop_energy_wh,
            "joules_per_output_token": mactop_energy_wh * 3600 / output_tokens if mactop_energy_wh and output_tokens else None,
        },
        "artifacts": sorted(path.name for path in args.artifacts.iterdir()),
    }
    (args.artifacts / "run-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
