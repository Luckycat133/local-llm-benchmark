"""Resume verification and journal helpers for SPEED-Bench suites."""

from __future__ import annotations

from collections.abc import Iterator
import hashlib
import json
import math
from pathlib import Path
from typing import Any

def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding='utf-8'))

_RESUME_FIELDS = (
    "schema", "backend", "base_url", "model", "config", "dataset_path", "num_samples",
    "quick", "categories", "max_turns", "sampling", "num_ctx", "cold_kv",
)


def _verify_resume_config(saved: dict[str, Any], current: dict[str, Any]) -> None:
    mismatched = [field for field in _RESUME_FIELDS if field not in saved or saved[field] != current[field]]
    # The first v1.1 producer had no num_batch option. A new explicit batch
    # cannot be proven compatible with such a run.
    if saved.get("num_batch") != current["num_batch"]:
        mismatched.append("num_batch")
    if "keep_alive" in saved and saved["keep_alive"] != current["keep_alive"]:
        mismatched.append("keep_alive")
    if mismatched:
        raise ValueError(f"Resume configuration mismatch ({', '.join(mismatched)}) against existing configuration.json")


def _index_selected_requests(
    requests: list[dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], str]:
    """Index only the effective selection using the run loop's string identity."""
    selected: dict[str, dict[str, Any]] = {}
    digest = hashlib.sha256()
    for row in requests:
        qid = str(row["question_id"])
        if not qid:
            raise ValueError("Empty selected SPEED-Bench question_id")
        if qid in selected:
            raise ValueError(f"Duplicate selected SPEED-Bench question_id: {qid!r}")
        if not isinstance(row.get("category"), str):
            raise ValueError(f"Invalid selected SPEED-Bench category for question_id={qid!r}")
        if not _is_text_list(row.get("turns")) or not row["turns"]:
            raise ValueError(f"Invalid selected SPEED-Bench turns for question_id={qid!r}")
        selected[qid] = row
        used = [qid, row["category"], row.get("sub_category", ""), row["turns"]]
        digest.update(json.dumps(used, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        digest.update(b"\n")
    return selected, digest.hexdigest()


def _is_text_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(text, str) for text in value)


def _require_record_fields(
    row: dict[str, Any], expected: dict[str, Any], *, allow_missing: bool = False,
) -> None:
    mismatched = [
        field for field, value in expected.items()
        if (not allow_missing or field in row) and row.get(field) != value
    ]
    if mismatched:
        raise ValueError(
            f"Cannot resume: recorded request differs for question_id={row['question_id']!r} "
            f"({', '.join(mismatched)})"
        )


def _verify_result(row: dict[str, Any], request: dict[str, Any]) -> None:
    """Check historical values consumed by the report before any retry writes."""
    _require_record_fields(row, {"category": request["category"]})
    if row.get("sub_category") is not None:
        _require_record_fields(row, {"sub_category": request.get("sub_category", "")})
    if "turns_count" in row and (type(row["turns_count"]) is not int or row["turns_count"] != len(request["turns"])):
        raise ValueError(f"Cannot resume: invalid turns_count for question_id={row['question_id']!r}")

    fields = ("output_tokens", "prompt_tokens", "wall_seconds", "ttft_seconds",
              "acceptance_length", "draft_acceptance_rate")
    # The aggregator treats missing decode_seconds and missing/null rates as
    # unavailable, but cannot consume None for decode_seconds itself.
    optional = tuple(f for f in ("decode_seconds", "prefill_tok_s", "decode_tok_s") if f in row)
    for field in fields + optional:
        value = row.get(field)
        if field in ("prefill_tok_s", "decode_tok_s") and value is None:
            continue
        try:
            valid = type(value) in (int, float) and value >= 0 and math.isfinite(value)
        except OverflowError:
            valid = False
        if field in ("output_tokens", "prompt_tokens") and valid:
            valid = type(value) is int
        if not valid:
            raise ValueError(f"Cannot resume: invalid {field} for question_id={row['question_id']!r}")


def _verify_response(row: dict[str, Any], request: dict[str, Any], *, legacy: bool) -> None:
    _require_record_fields(row, {"category": request["category"], "turns": request["turns"]}, allow_missing=legacy)
    choices = row.get("choices")
    if isinstance(choices, list) and len(choices) == 1 and isinstance(choices[0], dict):
        choice = choices[0]
        index = choice.get("index")
        turns = choice.get("turns")
        if type(index) is int and index == 0 and _is_text_list(turns) and len(turns) == len(request["turns"]):
            return
    raise ValueError(f"Cannot resume: invalid SpecBench choices for question_id={row['question_id']!r}")


def _journal_rows(path: Path) -> Iterator[dict[str, Any]]:
    # Binary iteration preserves physical LF delimiters (CRLF is also valid);
    # text iteration can mistake a bare CR for a safe append boundary.
    if not path.exists():
        return
    with path.open("rb") as source:
        for line in source:
            if not line.endswith(b"\n"):
                raise ValueError(f"Cannot resume: missing final LF in {path.name}; run files were not changed")
            if line.strip():
                row = json.loads(line.decode("utf-8"))
                if not isinstance(row, dict):
                    raise ValueError(f"Cannot resume: expected a JSON object in {path.name}")
                yield row


def _verify_resume_state(path: Path, completed: int) -> None:
    if not path.exists():
        return
    state = read_json(path)
    if not isinstance(state, dict):
        raise ValueError("Cannot resume: expected a JSON object in state.json")
    if "completed_count" not in state:
        return
    count = state["completed_count"]
    if type(count) is not int or count < 0:
        raise ValueError("Cannot resume: invalid state.json completed_count")
    # State is written after both journals; it can lag an interrupted write,
    # but a larger valid state count means the journals have lost progress.
    if count > completed:
        raise ValueError("Cannot resume: state.json completed_count exceeds verified journal pairs")


def _read_resume_journals(
    results_path: Path,
    responses_path: Path,
    state_path: Path,
    selected: dict[str, dict[str, Any]],
    *,
    legacy: bool,
) -> tuple[list[dict[str, Any]], set[str]]:
    rows = list(_journal_rows(results_path))
    completed: set[str] = set()
    for row in rows:
        if row.get("event") != "request_end" or row.get("status") != "ok":
            continue
        qid = row.get("question_id")
        if not isinstance(qid, str) or not qid or qid in completed:
            raise ValueError("Cannot resume: invalid or duplicate successful result question_id")
        if qid not in selected:
            raise ValueError(f"Cannot resume: completed question_id={qid!r} is no longer selected")
        _verify_result(row, selected[qid])
        completed.add(qid)

    responses: set[str] = set()
    for row in _journal_rows(responses_path):
        qid = row.get("question_id")
        if not isinstance(qid, str) or not qid or qid in responses:
            raise ValueError("Cannot resume: invalid or duplicate SpecBench response question_id")
        if qid in completed:
            _verify_response(row, selected[qid], legacy=legacy)
        responses.add(qid)
    if responses != completed:
        raise ValueError(
            "Cannot resume: successful results.jsonl rows do not match specbench_responses.jsonl "
            "(an interrupted write may need reconciliation; run files were not changed)"
        )
    _verify_resume_state(state_path, len(completed))
    return rows, completed


def _verify_prefill_basis(rows: list[dict[str, Any]]) -> None:
    """Reject provably cache-inclusive rates without guessing unknown history."""
    for row in rows:
        if row.get("event") != "request_end" or row.get("status") != "ok":
            continue
        total = row["prompt_tokens"]  # Verified by _read_resume_journals.
        cached = row.get("cached_tokens")
        seconds = row.get("prefill_seconds")
        rate = row.get("prefill_tok_s")
        if type(cached) is not int or not 0 < cached <= total:
            continue
        if type(seconds) not in (int, float) or type(rate) not in (int, float):
            continue
        try:
            if not math.isfinite(seconds) or seconds <= 0:
                continue
            old_rate = total / seconds
            processed_rate = (total - cached) / seconds
        except OverflowError:
            continue
        # The journal stores Python's raw division result. Tolerances can
        # misclassify valid near-equal rates or two rates rounded to one float.
        if math.isfinite(old_rate) and math.isfinite(processed_rate) and rate == old_rate != processed_rate:
            raise ValueError(
                f"Cannot resume: recorded prefill_tok_s includes cached tokens for question_id={row['question_id']!r}; "
                "use a new --run-id to keep prefill measurements comparable"
            )
