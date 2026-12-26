"""Regression for the actual offline compact-speed evidence CLI."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts/benchmark"


@pytest.mark.parametrize(("defect", "expected_check"), [
    (None, None),
    ("count", "token_count_matches"),
    ("throughput", "decode_formula_matches"),
    ("declaration", "declared_integrity_matches_raw"),
])
def test_compact_audit_never_exports_failed_case_as_valid(tmp_path, defect, expected_check):
    scripts = tmp_path / "scripts/benchmark"
    scripts.mkdir(parents=True)
    for name in ["audit_compact_speed.py", "benchmark_io.py", "dflash_common.py"]:
        shutil.copyfile(SCRIPTS / name, scripts / name)

    run = tmp_path / "runs/sample"
    raw = run / "raw"
    raw.mkdir(parents=True)
    row = {
        "target": 1024, "actual_prompt_tokens": 1024, "actual_output_tokens": 2,
        "prefill_seconds": 2, "prefill_tok_s": 512,
        "decode_seconds": 1, "decode_tok_s": 3 if defect == "throughput" else 2,
        "wall_seconds": 3, "finish_reason": "stop",
        "output_integrity": defect != "declaration",
    }
    tokens = [{"token": 1, "done": False}, {"token": 2, "done": True}]
    if defect == "count":
        tokens = tokens[-1:]
    evidence = {
        run / "state.json": json.dumps({"status": "complete"}),
        run / "scorecard.json": json.dumps({"cases": [row]}),
        raw / "1024.response.txt": "".join(f"ROW {i:03d} | RETAIN\n" for i in range(1, 129)),
        raw / "1024.tokens.jsonl": "".join(json.dumps(token) + "\n" for token in tokens),
    }
    for path, content in evidence.items():
        path.write_bytes(content.encode("utf-8"))

    audit = tmp_path / "audit.json"
    result = subprocess.run(
        [sys.executable, "-S", "-B", str(scripts / "audit_compact_speed.py"),
         "sample", "--output", str(audit)],
        cwd=tmp_path, capture_output=True, text=True,
    )
    assert result.returncode == (0 if defect is None else 1), result.stderr
    exported = json.loads(audit.read_text(encoding="utf-8"))["runs"][0]["cases"][0]
    expected = "valid_fixed_output_speed" if defect is None else "terminal_output_invalid_speed_observation"
    assert exported["classification"] == expected
    assert expected in result.stdout
    if expected_check:
        assert exported["checks"][expected_check] is False
    for path, content in evidence.items():
        assert path.read_bytes() == content.encode("utf-8")
