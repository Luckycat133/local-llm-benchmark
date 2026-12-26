"""Exercise the data-curation Skill's offline audit command with real JSONL."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

AUDIT = (
    Path(__file__).resolve().parents[1]
    / "skills/benchmark-data-curation/scripts/audit_event_log.py"
)


def run_audit(source: Path) -> tuple[int, dict]:
    before = source.read_bytes()
    result = subprocess.run(
        [sys.executable, "-B", str(AUDIT), str(source)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert source.read_bytes() == before
    assert result.stderr == ""
    return result.returncode, json.loads(result.stdout)


def write_rows(path: Path, rows: list[dict], sep: str = "\n") -> bytes:
    payload = (sep.join(json.dumps(row, ensure_ascii=False) for row in rows) + (sep if rows else "")).encode("utf-8")
    path.write_bytes(payload)
    return payload


def test_audit_keeps_unicode_separators_inside_a_single_json_record(tmp_path: Path) -> None:
    source = tmp_path / "results.jsonl"
    rows = [
        {"event": "case_start", "case_id": "case-1"},
        {
            "event": "case_end",
            "case_id": "case-1",
            "status": "success",
            "text": "诗句第一行\u2028第二行\u2029下一段\u0085续行",
        },
    ]
    original = write_rows(source, rows, sep="\r\n")

    status, report = run_audit(source)
    assert status == 0
    assert report["ok"] is True
    assert report["records"] == 2
    assert report["malformed"] == []
    assert report["missing_terminal_cases"] == []
    assert report["cases"] == [
        {"case_id": "case-1", "events": 2, "terminal_records": 1, "last_status": "success"},
    ]
    assert source.read_bytes() == original


def test_audit_still_reports_corruption_and_duplicates_at_physical_lines(tmp_path: Path) -> None:
    source = tmp_path / "results.jsonl"
    event = {"case_id": "case-1", "event": "case_end", "status": "success"}
    original = (
        "\n".join(
            [
                json.dumps({**event, "text": "line\u2028wrapped"}, ensure_ascii=False),
                "",
                "not JSON",
                json.dumps(event),
            ]
        )
        + "\n"
    ).encode("utf-8")
    source.write_bytes(original)

    status, report = run_audit(source)
    assert status == 2
    assert report["ok"] is False
    assert report["records"] == 2
    assert [entry["line"] for entry in report["malformed"]] == [3]
    assert report["duplicate_terminal_cases"] == [{"case_id": "case-1", "lines": [1, 4]}]
    assert source.read_bytes() == original


def test_started_case_without_terminal_fails_audit(tmp_path: Path) -> None:
    source = tmp_path / "pending.jsonl"
    write_rows(source, [{"case_id": "pending", "event": "case_start"}])

    status, report = run_audit(source)
    assert status == 2
    assert report["ok"] is False
    assert report["missing_terminal_cases"] == ["pending"]
    assert report["cases"][0]["terminal_records"] == 0
    assert report["cases"][0]["last_status"] is None


def test_completed_case_does_not_hide_a_pending_case(tmp_path: Path) -> None:
    source = tmp_path / "mixed.jsonl"
    write_rows(
        source,
        [
            {"case_id": "done", "event": "case_end", "status": "success"},
            {"case_id": "pending", "event": "first_token"},
        ],
    )

    status, report = run_audit(source)
    assert status == 2
    assert report["ok"] is False
    assert report["missing_terminal_cases"] == ["pending"]
    assert report["duplicate_terminal_cases"] == []


@pytest.mark.parametrize(
    "terminal_status",
    ["success", "failure", "error", "interrupted", "safety_stop", "skipped"],
)
def test_classified_terminal_statuses_and_integer_zero_case_id_remain_valid(
    tmp_path: Path, terminal_status: str
) -> None:
    source = tmp_path / "status.jsonl"
    write_rows(
        source,
        [
            {"case_id": 0, "event": "case_start"},
            {"case_id": 0, "status": terminal_status},
        ],
    )

    code, report = run_audit(source)
    assert code == 0
    assert report["ok"] is True
    assert report["missing_terminal_cases"] == []
    assert report["cases"] == [
        {"case_id": "0", "events": 2, "terminal_records": 1, "last_status": terminal_status}
    ]


@pytest.mark.parametrize("event_name", ["case_end", "terminal", "result"])
def test_all_existing_terminal_event_forms_remain_valid(tmp_path: Path, event_name: str) -> None:
    source = tmp_path / "event.jsonl"
    write_rows(source, [{"case_id": "case", "event": event_name}])

    code, report = run_audit(source)
    assert code == 0
    assert report["ok"] is True


@pytest.mark.parametrize("bad_case_id", [True, False, "   ", ["nested"], {"id": "x"}, 1.5])
def test_invalid_case_id_types_fail_as_malformed(tmp_path: Path, bad_case_id: object) -> None:
    source = tmp_path / "bad_case_id.jsonl"
    write_rows(source, [{"case_id": bad_case_id, "event": "case_end", "status": "success"}])

    code, report = run_audit(source)
    assert code == 2
    assert report["ok"] is False
    assert report["malformed"][0]["line"] == 1


def test_empty_and_noncase_metadata_keep_existing_behavior(tmp_path: Path) -> None:
    empty = tmp_path / "empty.jsonl"
    empty.write_bytes(b"")
    code_empty, report_empty = run_audit(empty)
    assert code_empty == 0
    assert report_empty["ok"] is True
    assert report_empty["cases"] == []

    meta = tmp_path / "meta.jsonl"
    write_rows(meta, [{"event": "run_start"}])
    code_meta, report_meta = run_audit(meta)
    assert code_meta == 0
    assert report_meta["ok"] is True
    assert report_meta["cases"] == []
