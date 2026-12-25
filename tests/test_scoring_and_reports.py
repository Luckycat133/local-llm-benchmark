from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from scripts.benchmark import (
    benchmark_io,
    dflash_common,
    report,
    speedbench_metrics,
    yarn_composite,
    yarn_context_eval,
    yarn_report,
)

ROOT = Path(__file__).resolve().parents[1]


class Round2ScoringAndDashboardTests(unittest.TestCase):
    def test_dflash_common_retain_rows_and_draft_delta(self):
        raw_text = "<think>drafting</think>\nROW 001 | RETAIN<|im_end|>\nNOISE\nROW 002 | RETAIN\n"
        self.assertEqual(
            dflash_common.parse_retain_rows(raw_text),
            ["ROW 001 | RETAIN", "ROW 002 | RETAIN"],
        )
        self.assertIsNone(dflash_common.compute_draft_delta(None, (10, 5, 20), 50))
        delta = dflash_common.compute_draft_delta((2, 4.0, 10), (12, 19.0, 40), 50)
        assert delta is not None
        self.assertEqual(delta["rounds"], 10)
        self.assertAlmostEqual(float(delta["acceptance_rate"]), 0.5)
        self.assertAlmostEqual(float(delta["completion_tokens_per_round"]), 5.0)

    def test_dflash_target_pair_and_cli_scorers(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            (run_dir / "raw").mkdir()
            token_ids = [101, 102, 103, 104]
            benchmark_io.atomic_json(run_dir / "raw" / "8192-ar.tokens.json", {"token_ids": token_ids})
            benchmark_io.atomic_json(run_dir / "raw" / "8192-dflash.tokens.json", {"token_ids": token_ids})
            ar_case = {
                "target": 8192,
                "arm": "ar",
                "terminal": True,
                "actual_prompt_tokens": 8192,
                "actual_output_tokens": 4,
                "cached_tokens": 0,
                "output_integrity": True,
                "prefill_tok_s": 240.0,
                "decode_tok_s": 18.0,
                "ttft_seconds": 34.0,
                "wall_seconds": 40.0,
                "mlx_peak_memory_gb": 30.2,
                "token_ids_path": "raw/8192-ar.tokens.json",
                "draft": None,
            }
            df_case = {
                **ar_case,
                "arm": "dflash",
                "decode_tok_s": 42.0,
                "wall_seconds": 36.0,
                "mlx_peak_memory_gb": 31.1,
                "token_ids_path": "raw/8192-dflash.tokens.json",
                "draft": {"rounds": 2, "accepted": 3.0, "drafted": 4, "acceptance_rate": 0.75, "completion_tokens_per_round": 2.0},
            }
            benchmark_io.atomic_json(run_dir / "raw-results.json", {"terminal": True, "cases": [ar_case, df_case]})
            proc = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "benchmark" / "score_qwen38_dflash_quantization_pair.py"), str(run_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            scored = json.loads((run_dir / "score.json").read_text(encoding="utf-8"))
            self.assertTrue(scored["passed"])
            self.assertAlmostEqual(scored["metrics"]["decode_speedup"], 42.0 / 18.0)

    def test_yarn_self_test_leaves_tests_directory_clean(self):
        tests_dir = ROOT / "tests"
        before = set(tests_dir.iterdir())
        cfg = benchmark_io.read_json(yarn_context_eval.DEFAULT_CONFIG)
        yarn_context_eval.self_test(cfg)
        after = set(tests_dir.iterdir())
        self.assertEqual(before, after)
        fixture = yarn_composite.expected_fixture(131072)
        self.assertEqual(
            yarn_composite.score_composite(yarn_composite.synthetic_response(fixture), fixture)["overall_score"],
            100.0,
        )

    def test_yarn_and_benchmark_report_atomic_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            csv_path = base / "cases.csv"
            yarn_report.write_csv(csv_path, [{"case_id": "c1", "score": 100, "unused": 1}], ["case_id", "score"])
            self.assertEqual(csv_path.read_text(encoding="utf-8"), "case_id,score\nc1,100\n")
            run_dir = base / "sample-run"
            run_dir.mkdir()
            benchmark_io.atomic_json(run_dir / "environment.json", {"config": {"model": "test-qwen"}, "model_digest": "sha256:123"})
            benchmark_io.atomic_json(run_dir / "state.json", {"run_mode": "smoke"})
            sample_rows = [
                {"event": "case_end", "phase": "allocation", "status": "success", "observed_num_ctx": 32768},
                {"event": "case_end", "phase": "context", "case_id": "ctx-4k", "status": "success", "actual_prompt_tokens": 4096, "prefill_tokens_per_second": 200.0, "retrieval": {"retrieval_accuracy": 1.0, "full_pass": True}},
                {"event": "case_end", "phase": "reasoning", "case_id": "r1", "status": "success", "quality_score": {"correct": True}},
            ]
            try:
                charts = report.generate_charts(run_dir, sample_rows)
            except SystemExit as exc:
                if 'matplotlib' in str(exc):
                    self.skipTest(str(exc))
                raise
            self.assertEqual(len(charts), 8)
            report.write_report(run_dir, sample_rows, charts)
            self.assertTrue((run_dir / "REPORT.md").exists())
            self.assertTrue((run_dir / "VIDEO_NOTES.md").exists())
            self.assertIn("throughput_100k", speedbench_metrics.SPEEDBENCH_CONFIGS)

    def test_dashboard_registers_all_20_charts_and_sorts_q8_speed_ascending(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("node runtime unavailable")
        html = (ROOT / "artifacts" / "qwen38-dashboard" / "index.html").read_text(encoding="utf-8")
        expected_ids = re.findall(r'id="(chart-[^"]+)"', html)
        self.assertEqual(len(expected_ids), 20)

        harness = r"""
const fs = require('fs');
const path = require('path');
const dashDir = path.resolve(process.argv[1]);
const expectedIds = JSON.parse(process.argv[2]);

let domReadyHandler = null;
const registered = new Map();
const elements = new Map();
for (const id of expectedIds) {
  elements.set(id, { id, offsetParent: {}, style: {} });
}

global.window = {
  addEventListener: () => {},
};
global.document = {
  addEventListener: (ev, fn) => { if (ev === 'DOMContentLoaded') domReadyHandler = fn; },
  getElementById: (id) => elements.get(id) || null,
  querySelectorAll: () => [],
};
global.requestAnimationFrame = (fn) => fn();
global.echarts = {
  graphic: { LinearGradient: function(...args) { this.args = args; } },
  init: (el) => ({
    setOption: (opt) => { registered.set(el.id, opt); },
    resize: () => {},
  }),
};

eval(fs.readFileSync(path.join(dashDir, 'data.js'), 'utf8'));
eval(fs.readFileSync(path.join(dashDir, 'chart-theme.js'), 'utf8'));
eval(fs.readFileSync(path.join(dashDir, 'app.js'), 'utf8'));
domReadyHandler();

const q8SpeedOpt = registered.get('chart-q8-speed');
const ttftData = q8SpeedOpt.series[2].data;
const dflashMemExtra = registered.get('chart-q8-dflash-mem').series[2].data;
const agentMinutes = registered.get('chart-q8-agent').series[1].data;

console.log(JSON.stringify({
  count: registered.size,
  missing: expectedIds.filter(id => !registered.has(id)),
  q8SpeedLabels: q8SpeedOpt.xAxis.data,
  q8SpeedTtft: ttftData,
  dflashMemTypes: dflashMemExtra.map(v => typeof v),
  agentMinuteTypes: agentMinutes.map(v => typeof v),
  mtpStatusValues: registered.get('chart-mtp-status').series[0].data.map(d => d.value),
}));
"""
        proc = subprocess.run(
            [
                node,
                "-e",
                harness,
                str(ROOT / "artifacts" / "qwen38-dashboard"),
                json.dumps(expected_ids),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        out = json.loads(proc.stdout)
        self.assertEqual(out["count"], 20)
        self.assertEqual(out["missing"], [])
        self.assertEqual(out["q8SpeedLabels"], ["8K", "16K", "32K", "64K"])
        # Verify strictly monotonic ascending TTFT after sorting q8_speed [8K, 16K, 32K, 64K]!
        ttft = out["q8SpeedTtft"]
        self.assertEqual(len(ttft), 4)
        self.assertLess(ttft[0], ttft[1])
        self.assertLess(ttft[1], ttft[2])
        self.assertLess(ttft[2], ttft[3])
        self.assertAlmostEqual(ttft[1], 69.70493, places=3)
        self.assertTrue(all(t == "number" for t in out["dflashMemTypes"]))
        self.assertTrue(all(t == "number" for t in out["agentMinuteTypes"]))
        self.assertEqual(out["mtpStatusValues"], [46.9, 49.8])


if __name__ == "__main__":
    unittest.main()
