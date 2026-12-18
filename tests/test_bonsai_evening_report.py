"""Regression for read-only derivation from recorded Bonsai runs."""
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import sys


def test_refresh_derives_scores_without_appending_to_raw_events(tmp_path):
    # The CLI resolves runs relative to its checkout; give it an isolated one.
    source = Path(__file__).resolve().parents[1]
    shutil.copytree(source / "scripts", tmp_path / "scripts")
    run = tmp_path / "runs" / "fixture"
    run.mkdir(parents=True)
    response = run / "reply.txt.gz"
    with gzip.open(response, "wt", encoding="utf-8") as handle:
        handle.write("<think>notes</think>ROW 01 | RETAIN")
    events = [
        {"event": "case_start", "case_id": "output-demo", "timestamp": "2026-10-01T00:00:00Z"},
        {"event": "case_end", "case_id": "output-demo", "status": "success",
         "timestamp": "2026-10-01T00:00:01Z", "response": {"path": str(response)},
         "score": {"full_pass": False}, "finish_reason": "length",
         "actual_prompt_tokens": 23, "actual_output_tokens": 34, "prefill_tok_s": 100,
         "decode_tok_s": 34, "ttft_seconds": .1, "wall_seconds": 1,
         "rolling_decode": [], "resources": {"server_rss_peak_gib": 2, "swap_peak_gib": 0}},
        {"event": "score_revision", "case_id": "output-demo",
         "score": {"full_pass": False, "note": "existing revision"}},
    ]
    log = run / "results.jsonl"
    original = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in events).encode()
    log.write_bytes(original)
    (run / "environment.json").write_text(json.dumps({"model_sha256": "c" * 64, "load_seconds": 1}))
    (run / "state.json").write_text(json.dumps({"status": "finished"}))
    cmd = [sys.executable, str(tmp_path / "scripts/report/bonsai_evening_report.py"), "--run-id", "fixture"]
    for _ in range(2):
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=tmp_path)
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)["completed"] == 1
        score = json.loads((run / "scorecard.json").read_bytes())["cases"][0]["score"]
        assert score["note"] == "existing revision"
        assert score["observed_complete_row_strings"] == 1
        assert log.read_bytes() == original
