#!/usr/bin/env python3
"""One-shot, evidence-preserving native frontend performance export.

Run only after all seven project_end records exist. This script reads files,
never loads a model or browser, and exports no prompts, credentials or host paths.
Quality/visual acceptance is deliberately left to the separate acceptance pass.

The Splash 1.7.8 Anthropic dialect sends compatibility timings, not metrics.
Its server/metrics.py::timings_dict copies metrics.request_latency's corrected
stream_tokens_per_second into timings.predicted_per_second. That rate excludes
the first emission batch. predicted_n is TOTAL output and must not divide the
first-emission-to-Done span. A reconstructed numerator is explicitly DERIVED.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import statistics
import sys
from pathlib import Path
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parents[2]
PROJECTS = {
    "01-threejs-ocean": "海洋风景",
    "02-product-landing": "耳机落地页",
    "04-one-take-worlds": "一镜五世界",
    "05-mechanical-life-museum": "机械生命博物馆",
    "06-digital-life-lab": "数字生命实验室",
    "07-droplet-city": "水滴未来城市",
    "08-dreaming-planet": "梦境星球",
}
TOOLS = {"Bash", "Read", "Write", "Edit", "Glob", "Grep"}
PARAMETERS = (
    "temperature", "top_p", "top_k", "min_p", "seed", "repeat_penalty",
    "repetition_penalty", "presence_penalty", "frequency_penalty",
)


class DataError(ValueError):
    pass


def read_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise DataError(f"Cannot read required evidence {path.name}: {type(exc).__name__}") from exc


def read_rows(path):
    if not path.exists():
        raise DataError(f"Missing required evidence {path.name}")
    with path.open() as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError as exc:
                raise DataError(f"Invalid JSON in {path.name}, line {line_number}") from exc
            if not isinstance(row, dict):
                raise DataError(f"Non-object in {path.name}, line {line_number}")
            yield line_number, row


def relative(path):
    try:
        return path.absolute().relative_to(REPO).as_posix()
    except ValueError as exc:
        raise DataError("Evidence must remain inside this repository; host paths are not exported") from exc


def finite(value):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def count(value):
    return finite(value) and value >= 0 and float(value).is_integer()


def nullable_sum(values):
    values = list(values)
    return sum(values) if values and all(finite(x) for x in values) else None


def same_count(a, b):
    return count(a) and count(b) and int(a) == int(b)


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def distribution(values):
    values = list(values)
    known = [x for x in values if finite(x)]
    return {
        "observed_requests": len(known),
        "missing_requests": len(values) - len(known),
        "median_seconds": statistics.median(known) if known else None,
        "min_seconds": min(known) if known else None,
        "max_seconds": max(known) if known else None,
    }


def response_tail(path):
    """Stream only structural SSE fields; never retain generated text/prompts."""
    if not path.exists():
        raise DataError(f"Missing response evidence {path.name}")
    result = {"message_id": None, "served_model": None, "usage": {},
              "timings": {}, "metrics": {}, "stop_reason": None,
              "message_stop": False, "sse_error": False}
    with path.open() as stream:
        for line in stream:
            if not line.startswith("data:"):
                continue
            try:
                event = json.loads(line[5:])
            except ValueError:
                continue
            kind = event.get("type")
            if kind == "message_start":
                message = event.get("message") or {}
                result["message_id"] = message.get("id")
                result["served_model"] = message.get("model")
                result["usage"].update(message.get("usage") or {})
            elif kind == "message_delta":
                result["stop_reason"] = (event.get("delta") or {}).get("stop_reason")
                result["usage"].update(event.get("usage") or {})
            elif kind == "message_stop":
                result["message_stop"] = True
            elif kind == "error":
                result["sse_error"] = True
            if kind in ("message_start", "message_delta", "message_stop"):
                result["metrics"].update(event.get("metrics") or {})
                result["timings"].update(event.get("timings") or {})
    return result


def request_rate(metrics, timings, output_tokens):
    latency = metrics.get("request_latency") or {}
    actual = (metrics.get("decode") or {}).get("tokens")
    span_ms = latency.get("first_token_to_done_ms")
    issues = []
    if count(actual) and finite(span_ms) and span_ms > 0:
        rate = actual * 1000.0 / span_ms
        numerator = actual
        source = "splash_metrics_decode_tokens_over_first_token_to_done_ms"
        numerator_source = "actual_metrics_decode_tokens"
    else:
        span_ms = timings.get("predicted_ms")
        rate = timings.get("predicted_per_second")
        source = "splash_timings_compat_stream_tokens_per_second"
        numerator_source = "derived_compat_rate_times_span_not_actual_token_count"
        if not finite(rate) or rate < 0 or not finite(span_ms) or span_ms <= 0:
            return None, None, None, source, numerator_source, ["request_decode_interval_missing"]
        numerator = rate * span_ms / 1000.0
        tolerance = max(1e-5, 1e-9 * (max(output_tokens, 1) if count(output_tokens) else 1))
        if abs(numerator - round(numerator)) > tolerance:
            issues.append("compat_decode_numerator_not_near_integer")
    if not count(output_tokens) or numerator < 0 or numerator > output_tokens:
        issues.append("request_decode_numerator_outside_actual_output")
    elif output_tokens > 0 and output_tokens - numerator < 1 - 1e-5:
        issues.append("request_decode_failed_to_exclude_first_emission")
    return rate if not issues else None, span_ms, numerator, source, numerator_source, issues


def export_request(case, project, line_number, record):
    request_id = record.get("request_id")
    if not isinstance(request_id, str) or not request_id.startswith("request-") or not request_id[8:].isdigit():
        raise DataError(f"{project}: unsafe or missing request ID")
    request_path = case / f"{request_id}.request.json"
    response_path = case / f"{request_id}.response.raw"
    payload = read_json(request_path)
    response = response_tail(response_path)
    timings = record.get("timings") or response["timings"]
    metrics = record.get("metrics") or response["metrics"]
    usage = record.get("usage") or {}
    native = record.get("native_counter_delta") or {}
    raw_usage = response["usage"]
    output = usage.get("output_tokens")
    thinking = (usage.get("output_tokens_details") or {}).get("thinking_tokens")
    input_total = timings.get("prompt_n")
    cached = usage.get("cache_read_input_tokens")
    processed = usage.get("input_tokens")
    issues = []
    for name, value in (("prompt_total", input_total), ("cache_read", cached),
                        ("usage_input", processed), ("usage_output", output), ("thinking", thinking)):
        if not count(value):
            issues.append(f"missing_or_invalid_{name}_count")
    proxy_raw_aligned = all(same_count(usage.get(k), raw_usage.get(k))
                            for k in ("input_tokens", "cache_read_input_tokens", "output_tokens"))
    proxy_raw_aligned = proxy_raw_aligned and same_count(
        thinking, (raw_usage.get("output_tokens_details") or {}).get("thinking_tokens"))
    input_aligned = (count(input_total) and count(processed) and count(cached)
                     and input_total == processed + cached and same_count(timings.get("cache_n"), cached))
    native_input_aligned = same_count(native.get("prefill_input_tokens"), processed)
    native_output_aligned = same_count(native.get("decode_output_tokens"), output)
    total_output_aligned = same_count(timings.get("predicted_n"), output)
    checks = {"proxy_usage_matches_raw_sse": proxy_raw_aligned,
              "input_cache_counts_aligned": input_aligned,
              "native_prefill_count_aligned": native_input_aligned,
              "native_output_count_aligned": native_output_aligned,
              "timings_total_output_count_aligned": total_output_aligned,
              "thinking_count_within_output": count(thinking) and count(output) and thinking <= output,
              "model_aligned": payload.get("model") == response["served_model"],
              "terminal_complete": record.get("terminal") is True and response["message_stop"]
                                    and not response["sse_error"] and record.get("http_status") == 200}
    issues.extend(k for k, passed in checks.items() if not passed)
    api_counts_valid = (
        all(count(x) for x in (input_total, cached, processed, output, thinking))
        and proxy_raw_aligned and input_aligned and total_output_aligned
        and checks["thinking_count_within_output"]
    )
    for key in ("prefill_wall_ms", "decode_wall_ms"):
        if not finite(native.get(key)) or native[key] <= 0:
            issues.append(f"missing_or_invalid_native_{key}")
    latency = metrics.get("request_latency") or {}
    backend_first_ms = latency.get("start_to_first_token_ms", timings.get("prompt_ms"))
    backend_queue_ttft_ms = latency.get("ttft_ms")
    rate, span_ms, numerator, rate_source, numerator_source, rate_issues = request_rate(metrics, timings, output)
    native_valid = not issues
    native_prefill = (native["prefill_input_tokens"] * 1000 / native["prefill_wall_ms"]) if native_valid else None
    native_decode = (native["decode_output_tokens"] * 1000 / native["decode_wall_ms"]) if native_valid else None
    refs = {
        "proxy_record": f"{relative(case / 'requests.jsonl')}#L{line_number}",
        "request_parameters": relative(request_path), "raw_sse": relative(response_path),
        "counter_snapshots": relative(case / f"{request_id}.status.json"),
        "tool_gate": relative(case / f"{request_id}.tool-gate.json"),
    }
    gate = read_json(case / f"{request_id}.tool-gate.json")
    tools_passed = gate.get("passed") is True and TOOLS.issubset(set(gate.get("observed_tools") or []))
    all_thinking_cap = response["stop_reason"] == "max_tokens" and count(output) and output > 0 and thinking == output
    effort = {k: payload.get(k) for k in ("reasoning_effort", "thinking", "output_config")}
    row = {
        "project": project, "label": PROJECTS[project], "request_id": request_id,
        "message_id": response["message_id"], "requested_model": payload.get("model"),
        "served_model": response["served_model"], "http_status": record.get("http_status"),
        "terminal": checks["terminal_complete"], "stop_reason": response["stop_reason"],
        "max_tokens": payload.get("max_tokens"), "effort_requested_json": compact(effort),
        "sampling_requested_json": compact({k: payload.get(k) for k in PARAMETERS}),
        "input_tokens": processed, "total_input_tokens": input_total, "cached_tokens": cached,
        "processed_input_tokens": native.get("prefill_input_tokens"),
        "usage_uncached_input_tokens": processed, "output_tokens": output, "thinking_tokens": thinking,
        "pure_thinking_cap_exhausted": all_thinking_cap,
        "native_prefill_wall_ms": native.get("prefill_wall_ms"),
        "native_decode_wall_ms": native.get("decode_wall_ms"),
        "native_decode_output_tokens": native.get("decode_output_tokens"),
        "native_prefill_tok_s": native_prefill, "native_decode_tok_s": native_decode,
        "native_counters_valid": native_valid,
        "api_counts_valid": api_counts_valid,
        "native_counter_alignment_json": compact(checks), "native_counter_issues_json": compact(issues),
        "request_decode_tok_s": rate, "request_decode_span_ms": span_ms,
        "request_decode_measured_tokens_derived": numerator if numerator_source.startswith("derived") else None,
        "request_decode_measured_tokens_actual_metrics": numerator if not numerator_source.startswith("derived") else None,
        "request_decode_first_emission_excluded_tokens_derived": output - numerator if count(output) and finite(numerator) else None,
        "request_decode_rate_source": rate_source, "request_decode_numerator_source": numerator_source,
        "request_decode_valid": not rate_issues and finite(rate),
        "request_decode_issues_json": compact(rate_issues),
        "backend_start_to_first_token_seconds": backend_first_ms / 1000 if finite(backend_first_ms) else None,
        "backend_first_token_source": "splash_metrics_start_to_first_token_ms" if "start_to_first_token_ms" in latency
                                      else "splash_timings_prompt_ms_start_to_first_token_excludes_queue",
        "backend_queue_inclusive_ttft_seconds": backend_queue_ttft_ms / 1000 if finite(backend_queue_ttft_ms) else None,
        "client_nonempty_delta_ttft_seconds": record.get("ttft_seconds"),
        "request_wall_seconds": record.get("end_epoch") - record.get("start_epoch")
                                if finite(record.get("end_epoch")) and finite(record.get("start_epoch")) else None,
        "tools_gate_passed": tools_passed, "tools_gate_enforced": gate.get("enforced", True), "metrics_explicitly_present": bool(metrics),
        "usage_json": compact({k: usage.get(k) for k in ("input_tokens", "cache_read_input_tokens", "output_tokens", "output_tokens_details")}),
        "metrics_json": compact(metrics), "native_counter_delta_json": compact(native),
        "source_refs_json": compact(refs),
    }
    return row, numerator


def export_project(run, project):
    case = run / "cases" / project
    summary = read_json(case / "summary.json")
    if summary.get("event") != "project_end" or summary.get("project") != project:
        raise DataError(f"{project}: summary is not this project's terminal record")
    exported, numerators, request_ids = [], [], set()
    for line_number, record in read_rows(case / "requests.jsonl"):
        path = urlsplit(record.get("path", "")).path
        if path and path != "/v1/messages":
            continue
        row, numerator = export_request(case, project, line_number, record)
        if row["request_id"] in request_ids:
            raise DataError(f"{project}: duplicate proxy request ID")
        request_ids.add(row["request_id"])
        exported.append(row)
        numerators.append(numerator)
    if not exported:
        raise DataError(f"{project}: no inference requests")
    isolation = read_json(case / "native-isolation.json")
    workspace = read_json(case / "workspace-isolation.json")
    prompt_audit = read_json(case / "native-prompt-audit.json")
    native_valid = all(r["native_counters_valid"] for r in exported)
    api_valid = all(r["api_counts_valid"] for r in exported)
    request_valid = all(r["request_decode_valid"] for r in exported)
    raw_totals = {key: nullable_sum(r[key] for r in exported) for key in (
        "processed_input_tokens", "native_decode_output_tokens", "native_prefill_wall_ms", "native_decode_wall_ms")}
    resources = [row for _, row in read_rows(case / "resources.jsonl")]
    gpu_values = [r.get("gpu_in_use_gib") for r in resources if finite(r.get("gpu_in_use_gib"))]
    power = summary.get("power") or {}
    agent_intervals = summary.get("agent_intervals") or []
    active_wall = nullable_sum(x.get("wall_seconds") for x in agent_intervals)
    agent_wall = summary.get("wall_seconds")
    if active_wall is not None and (not finite(agent_wall) or not math.isclose(active_wall, agent_wall, abs_tol=1e-6)):
        raise DataError(f"{project}: agent interval ledger disagrees with summary wall time")
    request_span = nullable_sum(r["request_decode_span_ms"] for r in exported)
    request_numerator = nullable_sum(numerators)
    energy = power.get("system_energy_j")
    peak = max(gpu_values, default=None)
    source_refs = {key: relative(case / filename) for key, filename in (
        ("summary", "summary.json"), ("requests", "requests.jsonl"),
        ("resources", "resources.jsonl"), ("native_isolation", "native-isolation.json"),
        ("workspace_isolation", "workspace-isolation.json"), ("prompt_audit", "native-prompt-audit.json"))}
    passed_isolation = (summary.get("native_isolation_passed") is True and isolation.get("passed") is True
                        and workspace.get("outside_git") is True
                        and prompt_audit.get("native_prompt_preserved") is True
                        and prompt_audit.get("request_contains_parent_git_status") is False
                        and bool(prompt_audit.get("user_rule_markers"))
                        and all(value is False for value in prompt_audit["user_rule_markers"].values())
                        and any(r["tools_gate_passed"] for r in exported)
                        and all(r["tools_gate_passed"] or not r["tools_gate_enforced"] for r in exported))
    item = {
        "project": project, "label": PROJECTS[project], "agent_wall_seconds": agent_wall,
        "api_requests": len(exported),
        "input_tokens": nullable_sum(r["input_tokens"] for r in exported) if api_valid else None,
        "total_input_tokens": nullable_sum(r["total_input_tokens"] for r in exported) if api_valid else None,
        "cached_tokens": nullable_sum(r["cached_tokens"] for r in exported) if api_valid else None,
        "processed_input_tokens": raw_totals["processed_input_tokens"] if native_valid else None,
        "output_tokens": nullable_sum(r["output_tokens"] for r in exported) if api_valid else None,
        "thinking_tokens": nullable_sum(r["thinking_tokens"] for r in exported) if api_valid else None,
        "api_counts_valid": api_valid,
        "api_invalid_request_ids": [r["request_id"] for r in exported if not r["api_counts_valid"]],
        "native_prefill_tok_s": raw_totals["processed_input_tokens"] * 1000 / raw_totals["native_prefill_wall_ms"] if native_valid else None,
        "native_decode_tok_s": raw_totals["native_decode_output_tokens"] * 1000 / raw_totals["native_decode_wall_ms"] if native_valid else None,
        "native_counter_totals_raw": raw_totals, "native_counters_valid": native_valid,
        "native_invalid_request_ids": [r["request_id"] for r in exported if not r["native_counters_valid"]],
        "request_decode_tok_s": request_numerator * 1000 / request_span if request_valid and request_span and request_numerator is not None else None,
        "request_decode_valid": request_valid,
        "measurement_status": "valid" if api_valid and native_valid and request_valid else "not_valid",
        "request_decode_weighting": "sum(corrected_rate * matching_span_seconds) / sum(matching_span_seconds)",
        "request_decode_source_counts": {source: sum(r["request_decode_rate_source"] == source for r in exported)
                                         for source in sorted({r["request_decode_rate_source"] for r in exported})},
        "backend_start_to_first_token": distribution(r["backend_start_to_first_token_seconds"] for r in exported),
        "backend_queue_inclusive_ttft": distribution(r["backend_queue_inclusive_ttft_seconds"] for r in exported),
        "client_nonempty_delta_ttft": distribution(r["client_nonempty_delta_ttft_seconds"] for r in exported),
        "agent_dc_average_w": power.get("average_system_power_w"),
        "agent_energy_wh": energy / 3600 if finite(energy) else None,
        "power_coverage_ratio": power.get("coverage_ratio"),
        "power_source": "Macmon dc_in_power (fallback sys_power); DC input, not a wall-outlet meter",
        "gpu_in_use_peak_gib": peak, "gpu_resource_records": len(resources),
        "gpu_memory_source": "maximum finite global GPU driver in-use sample across all cases/resources.jsonl records, including resumed segments; sampled peak, not exclusive model VRAM",
        "build_passed": summary.get("build_exit_code") == 0,
        "native_isolation_passed": passed_isolation, "agent_valid": summary.get("agent_valid") is True,
        "initial_render_failed": (case / "render-error.txt").exists(),
        "initial_render_artifacts_present": all((case / name).exists() for name in ("desktop-1440x900.png", "mobile-390x844.png")),
        "pure_thinking_cap_exhaustion_count": sum(r["pure_thinking_cap_exhausted"] for r in exported),
        "pure_thinking_cap_request_ids": [r["request_id"] for r in exported if r["pure_thinking_cap_exhausted"]],
        "quality_assessment_included": False, "source_refs": source_refs,
    }
    return item, exported


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--allow-subset", action="store_true")
    args = parser.parse_args()
    run = args.run_dir.absolute()
    relative(run)
    terminals = [row for _, row in read_rows(run / "results.jsonl") if row.get("event") == "project_end"]
    observed = [r.get("project") for r in terminals]
    if len(terminals) != len(set(observed)) or any(p not in PROJECTS for p in observed):
        raise DataError(f"Refusing export: duplicate or unknown project_end records in {observed}")
    if not args.allow_subset and (len(terminals) != 7 or set(observed) != set(PROJECTS)):
        raise DataError(f"Refusing final export: require exactly seven unique expected project_end records; observed {len(terminals)}")
    selected = [p for p in PROJECTS if p in set(observed)] if args.allow_subset else list(PROJECTS)
    if not selected:
        raise DataError("No completed project_end records found")
    # Validate and calculate everything before creating either final artifact.
    projects, requests = [], []
    for project in selected:
        item, rows = export_project(run, project)
        projects.append(item)
        requests.extend(rows)
    data = {
        "schema_version": 1, "run_id": run.name, "project_end_records": len(selected),
        "scope": "Native frontend performance only; build validity is mechanical, not visual/interaction acceptance",
        "quality_assessment_included": False,
        "all_native_counters_valid": all(p["native_counters_valid"] for p in projects),
        "all_api_counts_valid": all(p["api_counts_valid"] for p in projects),
        "all_request_decode_intervals_valid": all(p["request_decode_valid"] for p in projects),
        "semantics": {
            "input_tokens": "Sum of Anthropic usage.input_tokens per request: API uncached input; not the total prompt size",
            "total_input_tokens": "Sum of timings.prompt_n per request, INCLUDING reused cached input; not unique tokens",
            "cached_tokens": "Sum of usage.cache_read_input_tokens per request",
            "processed_input_tokens": "Sum of native prefill_input_tokens only when all per-request input/output counters align with usage",
            "output_tokens": "Sum of actual usage.output_tokens, cross-checked with raw SSE and native decode_output_tokens",
            "native_rates": "Ratio of summed native token counters to summed matching native executor milliseconds; never mean of per-call rates",
            "request_decode_rate": "Explicit metrics when present; otherwise verified Splash1.7.8 compatibility alias. Reconstructed numerator is DERIVED, not an actual token counter; never predicted_n / predicted_ms",
            "backend_first_token": "start_to_first_token from metrics or compatibility prompt_ms; excludes queue and HTTP preprocessing",
            "client_first_delta": "Proxy's first nonempty text/thinking/partial_json delta; signature-only or hidden-thinking-only requests can remain null",
            "power": "Covered-interval DC input energy, including all agent attempts and native retries; no extrapolation over unsampled gaps; render acceptance performed later is separate",
            "nulls": "Missing data remains JSON null / empty CSV cell; invalid native rates are null, with explicit request IDs and alignment flags",
            "sampling_requests": "null parameter means client did not explicitly send it, not zero or a guessed backend default",
            "quality": "No original regex score or visual success conclusion exported; initial render failures remain visible after later acceptance repair",
        },
        "projects": projects,
    }
    output = args.output_dir.absolute()
    output.mkdir(parents=True, exist_ok=True)
    csv_path = output / "原生前端逐请求数据.csv"
    json_path = output / "原生前端性能汇总.json"
    csv_tmp = csv_path.with_suffix(".csv.tmp")
    json_tmp = json_path.with_suffix(".json.tmp")
    with csv_tmp.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(requests[0]))
        writer.writeheader()
        writer.writerows(requests)
    json_tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    os.replace(csv_tmp, csv_path)
    os.replace(json_tmp, json_path)
    print(f"Exported performance evidence for {len(selected)} projects and {len(requests)} inference requests; no quality conclusion generated.")
    if not data["all_api_counts_valid"] or not data["all_native_counters_valid"] or not data["all_request_decode_intervals_valid"]:
        print("NOT_VALID: one or more request measurements failed alignment; see explicit flags and null aggregate rates.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except DataError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc
