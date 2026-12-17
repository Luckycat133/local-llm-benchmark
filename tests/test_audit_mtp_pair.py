import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TestMtpAuditCli(unittest.TestCase):
    def test_gate_rejects_incomplete_run_even_with_python_optimization(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / "runs" / "fixture"
            raw = run / "raw"
            raw.mkdir(parents=True)
            snapshot = dict(points=[[8192, 0], [8192, 1]], thinking_budget=None,
                            prefill_step_size=256, mtp_commit="duplicate engine trim removed",
                            sampling_wrapper_sha256="fixture")
            (run / "config.snapshot.json").write_text(json.dumps(snapshot), encoding="utf-8")
            rows = []
            for depth in (0, 1):
                row = dict(event="case_end", mtp_depth=depth, actual_output_tokens=1,
                           actual_prompt_tokens=8192, cached_tokens=0, finish_reason="stop",
                           terminal_event=True, output_integrity=True, prefill_tok_s=8192,
                           prefill_seconds=1, decode_tok_s=1, decode_seconds=1,
                           accepted_emitted=1, drafts_attempted=1)
                rows.append(row)
                stem = f"8192-mtp{depth}"
                (raw / f"{stem}.prompt.txt").write_text("same", encoding="utf-8")
                (raw / f"{stem}.tokens.jsonl").write_text('{"done":true}\n', encoding="utf-8")
                (raw / f"{stem}.response.txt").write_text(
                    "\n".join(f"ROW {i:03d} | RETAIN" for i in range(1, 129)), encoding="utf-8")
            (run / "results.jsonl").write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
            gate = run / "independent-pair-gate.json"
            entry = ("from pathlib import Path; from scripts.benchmark import audit_mtp_pair as a; "
                     "import sys; a.ROOT = Path(sys.argv.pop(1)); a.main()")
            for optimize in ([], ["-O"]):
                for finished in (True, False):
                    with self.subTest(optimize=optimize, finished=finished):
                        (run / "state.json").write_text(
                            json.dumps(dict(worker_finished=finished, status="complete" if finished else "running")),
                            encoding="utf-8")
                        gate.unlink(missing_ok=True)
                        result = subprocess.run(
                            [sys.executable, *optimize, "-c", entry, tmp, "--run-id", "fixture", "--model", "q8"],
                            cwd=ROOT, text=True, capture_output=True, check=False)
                        if finished:
                            self.assertEqual(result.returncode, 0, result.stderr)
                            self.assertTrue(json.loads(gate.read_text(encoding="utf-8"))["passed"])
                        else:
                            self.assertNotEqual(result.returncode, 0, result.stdout)
                            self.assertFalse(gate.exists())
