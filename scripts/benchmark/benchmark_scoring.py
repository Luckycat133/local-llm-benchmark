"""Offline scoring and result summaries for the local engineering benchmark."""

from __future__ import annotations

import json
import re
from typing import Any


def parse_json_object(text: str) -> dict[str, Any] | None:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*", "", stripped)
        stripped = re.sub(r"\s*```$", "", stripped)
    try:
        value = json.loads(stripped)
        return value if isinstance(value, dict) else None
    except json.JSONDecodeError:
        pass

    # Choose the object ending furthest into the text. For a tie keep the
    # longest object, so nested evidence does not displace a complete answer.
    decoder = json.JSONDecoder()
    best_span = (0, 0)
    best = None
    for match in re.finditer(r"\{", stripped):
        start = match.start()
        try:
            value, end = decoder.raw_decode(stripped, start)
        except json.JSONDecodeError:
            continue
        span = (end, end - start)
        if isinstance(value, dict) and span > best_span:
            best_span, best = span, value
    return best


def score_aggregation(text: str, expected: dict[str, Any]) -> dict[str, Any]:
    parsed = parse_json_object(text)
    parsed_values = parsed.get("values", {}) if parsed else {}
    if not isinstance(parsed_values, dict):
        parsed_values = {}
    value_exact = {
        key: str(parsed_values.get(key, "")).strip() == str(value)
        for key, value in expected["values"].items()
    }
    sum_correct = bool(parsed) and str(parsed.get("sum", "")).strip() == str(
        expected["sum"]
    )
    missing_correct = bool(parsed) and str(parsed.get("missing", "")).upper() == str(
        expected["missing"]
    ).upper()
    evidence = parsed.get("evidence", {}) if parsed else {}
    if not isinstance(evidence, dict):
        evidence = {}
    evidence_present = {
        key: bool(str(evidence.get(key, "")).strip()) for key in expected["values"]
    }
    obsolete_rejected = not bool(
        parsed and str(parsed_values.get("B", "")).strip() == "111"
    )
    return {
        "parsed_json": parsed is not None,
        "value_exact": value_exact,
        "value_exact_count": sum(value_exact.values()),
        "value_total": len(value_exact),
        "sum_correct": sum_correct,
        "missing_correct": missing_correct,
        "evidence_present": evidence_present,
        "obsolete_rejected": obsolete_rejected,
        "full_pass": bool(parsed)
        and all(value_exact.values())
        and sum_correct
        and missing_correct
        and all(evidence_present.values())
        and obsolete_rejected,
    }


def score_retrieval(text: str, expected: dict[str, Any]) -> dict[str, Any]:
    parsed = parse_json_object(text)
    anchors = expected["anchors"]
    lower_text = text.lower()
    found_by_text = {key: value.lower() in lower_text for key, value in anchors.items()}
    parsed_anchors = parsed.get("anchors", {}) if parsed else {}
    if not isinstance(parsed_anchors, dict):
        parsed_anchors = {}
    exact = {
        key: str(parsed_anchors.get(key, "")).strip().lower() == value.lower()
        for key, value in anchors.items()
    }
    missing_ok = bool(parsed) and str(parsed.get("missing", "")).upper() == "NOT_FOUND"
    bridge_ok = bool(parsed) and str(parsed.get("bridge_secret", "")).lower() == expected["bridge_secret"].lower()
    exact_count = sum(exact.values())
    return {
        "parsed_json": parsed is not None,
        "anchor_exact": exact,
        "anchor_found_anywhere": found_by_text,
        "anchor_exact_count": exact_count,
        "anchor_total": len(anchors),
        "retrieval_accuracy": exact_count / len(anchors),
        "missing_control_correct": missing_ok,
        "bridge_correct": bridge_ok,
        "full_pass": exact_count == len(anchors) and missing_ok and bridge_ok,
    }


def output_integrity(text: str) -> dict[str, Any]:
    rows = re.findall(r"(?m)^ROW\s+(\d+)", text)
    unique_rows = len(set(rows))
    repeated_tail = False
    if len(text) >= 8192:
        repeated_tail = text[-4096:] == text[-8192:-4096]
    return {
        "numbered_rows": len(rows),
        "unique_numbered_rows": unique_rows,
        "duplicate_row_numbers": len(rows) - unique_rows,
        "exact_repeated_4k_tail": repeated_tail,
    }


def score_quality(text: str, expected: str) -> dict[str, Any]:
    parsed = parse_json_object(text)
    answer = str(parsed.get("answer", "")).strip() if parsed else ""
    normalized = lambda value: re.sub(r"\s+", "", value).replace("'", '"').lower()
    return {
        "parsed_json": parsed is not None,
        "answer": answer,
        "expected": expected,
        "correct": normalized(answer) == normalized(expected),
        "has_evidence": bool(parsed and str(parsed.get("evidence", "")).strip()),
    }


def score_repo_patch(text: str) -> dict[str, Any]:
    lowered = text.lower()
    boolean_fix = "lower()" in text and '== "true"' in text.replace("'", '"')
    parameterized = "execute(query" not in lowered and (
        "where email = ?" in lowered or "where email=?" in lowered
    )
    tuple_argument = re.search(r"execute\([^\n]+,\s*\([^\n]*email", text, re.I) is not None
    return {
        "looks_like_unified_diff": "--- " in text and "+++ " in text,
        "boolean_fix_present": boolean_fix,
        "parameterized_query_present": parameterized,
        "parameter_tuple_present": tuple_argument,
        "full_pass": boolean_fix and parameterized and tuple_argument,
    }


def summarize_resources(samples: list[dict[str, Any]]) -> dict[str, Any]:
    if not samples:
        return {}
    swaps = [sample["swap_used_gib"] for sample in samples if sample.get("swap_used_gib") is not None]
    free = [sample["memory_free_percent"] for sample in samples if sample.get("memory_free_percent") is not None]
    pressure = [sample["memory_pressure_level"] for sample in samples if sample.get("memory_pressure_level") is not None]
    disk = [sample["disk"]["free_gib"] for sample in samples]
    return {
        "samples": len(samples),
        "swap_start_gib": swaps[0] if swaps else None,
        "swap_peak_gib": max(swaps) if swaps else None,
        "swap_end_gib": swaps[-1] if swaps else None,
        "memory_free_min_percent": min(free) if free else None,
        "memory_pressure_max": max(pressure) if pressure else None,
        "disk_free_min_gib": min(disk) if disk else None,
    }


def summarize_allocation_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    successes = [
        int(row.get("observed_num_ctx") or row.get("parameters", {}).get("requested_num_ctx", 0))
        for row in rows
        if row.get("status") == "success"
    ]
    failures = [
        int(row.get("parameters", {}).get("requested_num_ctx", 0))
        for row in rows
        if row.get("status") in {"failed", "safety_stop"}
    ]
    return {
        "max_success": max(successes) if successes else None,
        "min_failure": min(failures) if failures else None,
    }


def summarize_context_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    rows = [row for row in rows if row.get("case_id") != "context-calibration"]
    processed = [row for row in rows if row.get("status") == "success"]
    successes = [
        row
        for row in processed
        if row.get("dry_run") or row.get("retrieval", {}).get("full_pass")
    ]
    failures = [row for row in rows if row.get("status") in {"failed", "safety_stop"}]
    if not successes:
        return {
            "max_success_target": None,
            "max_success_actual": None,
            "max_processed_actual": max(
                (int(row.get("actual_prompt_tokens", 0)) for row in processed),
                default=None,
            ),
            "min_failure_target": None,
        }
    best = max(
        successes,
        key=lambda row: int(
            row.get("actual_prompt_tokens")
            or row.get("parameters", {}).get("target_prompt_tokens", 0)
        ),
    )
    failure_targets = [
        int(row.get("parameters", {}).get("target_prompt_tokens", 0)) for row in failures
    ]
    return {
        "max_success_target": int(best.get("target_prompt_tokens") or best.get("parameters", {}).get("target_prompt_tokens", 0)),
        "max_success_actual": int(
            best.get("actual_prompt_tokens")
            or best.get("parameters", {}).get("target_prompt_tokens", 0)
        ),
        "max_processed_actual": max(
            (
                int(
                    row.get("actual_prompt_tokens")
                    or row.get("parameters", {}).get("target_prompt_tokens", 0)
                )
                for row in processed
            ),
            default=None,
        ),
        "min_failure_target": min(failure_targets) if failure_targets else None,
    }
