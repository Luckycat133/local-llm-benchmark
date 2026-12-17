"""Exercise the data-curation Skill's offline audit command with real JSONL."""
import json
from pathlib import Path
import subprocess
import sys


AUDIT = (
    Path(__file__).resolve().parents[1]
    / "skills/benchmark-data-curation/scripts/audit_event_log.py"
)


def run_audit(source):
    result = subprocess.run(
        [sys.executable, "-B", str(AUDIT), str(source)],
        capture_output=True, text=True, encoding="utf-8",
    )
    return result.returncode, json.loads(result.stdout)


def test_audit_keeps_unicode_separators_inside_a_single_json_record(tmp_path):
    source = tmp_path / "results.jsonl"
    rows = [
        {"event": "case_start", "case_id": "case-1"},
        {"event": "case_end", "case_id": "case-1", "status": "success",
         "text": "诗句第一行\u2028第二行\u2029下一段\u0085续行"},
    ]
    original = ("\r\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\r\n").encode("utf-8")
    source.write_bytes(original)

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


def test_audit_still_reports_corruption_and_duplicates_at_physical_lines(tmp_path):
    source = tmp_path / "results.jsonl"
    event = {"case_id": "case-1", "event": "case_end", "status": "success"}
    original = ("\n".join([
        json.dumps({**event, "text": "line\u2028wrapped"}, ensure_ascii=False),
        "",
        "not JSON",
        json.dumps(event),
    ]) + "\n").encode("utf-8")
    source.write_bytes(original)

    status, report = run_audit(source)
    assert status == 2
    assert report["ok"] is False
    assert report["records"] == 2
    assert [entry["line"] for entry in report["malformed"]] == [3]
    assert report["duplicate_terminal_cases"] == [{"case_id": "case-1", "lines": [1, 4]}]
    assert source.read_bytes() == original
