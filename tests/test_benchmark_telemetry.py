"""Regression tests for shared power telemetry: mactop recorder and power_summary.

No model loading, no GPU access, no global environment changes here.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "benchmark"))

import benchmark_telemetry


def _iso(epoch: float) -> str:
    return dt.datetime.fromtimestamp(epoch, dt.timezone.utc).isoformat()  # noqa: UP017 - Python 3.9 CLI compatibility


def _row(
    epoch: float,
    total_power: float | None = None,
    system_power: float | None = None,
    used: float | None = None,
    thermal_state: str | None = None,
) -> dict:
    row: dict = {"timestamp": _iso(epoch)}
    soc = {}
    if total_power is not None:
        soc["total_power"] = total_power
    if system_power is not None:
        soc["system_power"] = system_power
    if soc:
        row["soc_metrics"] = soc
    if used is not None:
        row["memory"] = {"used": used}
    if thermal_state is not None:
        row["thermal_state"] = thermal_state
    return row


class _StubProcess:
    """Deterministic subprocess.Popen substitute; never spawns a real process."""

    def __init__(self, returncode: int = 0, poll_return: int | None = None):
        self._poll = returncode if poll_return is None else poll_return
        self.returncode = returncode
        self.signaled = False
        self.terminated = False
        self.killed = False
        self.wait_calls = 0

    def poll(self):
        return self._poll

    def send_signal(self, signum):
        self.signaled = True

    def terminate(self):
        self.terminated = True

    def kill(self):
        self.killed = True

    def wait(self, timeout=None):
        self.wait_calls += 1
        if self._poll is None:
            self._poll = self.returncode
        return self._poll


class MactopRecorderTests(unittest.TestCase):
    def test_resumed_energy_omits_idle_gap_and_keeps_missing_segment_coverage(self):
        base = 1700000000.0
        segments = [
            benchmark_telemetry.power_summary(
                [
                    {
                        **_row(start + i, total_power=30, system_power=50),
                        "power_collector": "macmon",
                    }
                    for i in range(11)
                ],
                start,
                start + 10,
            )
            for start in (base, base + 110)
        ]
        result = benchmark_telemetry.combine_power_intervals(segments)
        self.assertEqual(result["wall_seconds"], 20)
        self.assertAlmostEqual(result["system_energy_j"], 1000)
        self.assertAlmostEqual(result["average_system_power_w"], 50)
        segments.append({"wall_seconds": 10, "coverage_seconds": 0})
        result = benchmark_telemetry.combine_power_intervals(segments)
        self.assertAlmostEqual(result["coverage_ratio"], 2 / 3)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.run_dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _recorder(self, process) -> benchmark_telemetry.MactopRecorder:
        recorder = benchmark_telemetry.MactopRecorder(self.run_dir, interval_ms=500)
        recorder.process = process
        recorder.stdout = (self.run_dir / "mactop.out").open("ab")
        recorder.stderr = (self.run_dir / "mactop.err").open("ab")
        return recorder

    def test_recorder_unavailable_when_mactop_not_installed(self):
        with patch.object(benchmark_telemetry.shutil, "which", return_value=None):
            recorder = benchmark_telemetry.MactopRecorder(self.run_dir)
            recorder.start()
            summary = recorder.stop()
        self.assertFalse(summary["available"])
        self.assertEqual(summary["error"], "mactop is not installed")
        self.assertEqual(summary["sample_count"], 0)
        self.assertIsNone(summary["returncode"])

    def test_recorder_uses_run_internal_xdg_dirs_not_system_config(self):
        captured: dict = {}

        def fake_popen(cmd, **kwargs):
            captured["env"] = kwargs.get("env")
            return _StubProcess()

        with (
            patch.object(
                benchmark_telemetry.shutil,
                "which",
                return_value="/opt/homebrew/bin/mactop",
            ),
            patch.object(
                benchmark_telemetry.subprocess, "Popen", side_effect=fake_popen
            ),
        ):
            recorder = benchmark_telemetry.MactopRecorder(self.run_dir)
            recorder.start()
            recorder.stop()
        env = captured["env"]
        state_home = str(self.run_dir / "raw" / "mactop-state")
        self.assertEqual(env["XDG_STATE_HOME"], state_home)
        self.assertEqual(env["XDG_CONFIG_HOME"], state_home + "/config")
        self.assertTrue((self.run_dir / "raw" / "mactop-state" / "config").is_dir())
        home_config = str(Path.home() / ".mactop")
        self.assertNotEqual(env["XDG_CONFIG_HOME"], home_config)
        self.assertNotEqual(env["XDG_STATE_HOME"], home_config)

    def test_recorder_zero_samples_is_not_available(self):
        recorder = self._recorder(_StubProcess())
        summary = recorder.stop()
        self.assertFalse(summary["available"])
        self.assertIn("exited before stop", summary["error"])
        self.assertEqual(summary["sample_count"], 0)
        self.assertEqual(summary["returncode"], 0)
        self.assertTrue(recorder.stdout is None or recorder.stdout.closed)
        self.assertTrue(recorder.stderr is None or recorder.stderr.closed)

    def test_recorder_available_requires_valid_samples(self):
        samples = [
            {
                "timestamp": "2026-12-08T00:00:00+00:00",
                "soc_metrics": {"total_power": 10.0},
            },
            {
                "timestamp": "2026-12-08T00:00:01+00:00",
                "soc_metrics": {"total_power": 12.0},
            },
        ]
        process = _StubProcess()
        process._poll = None
        recorder = self._recorder(process)
        recorder.raw_path.parent.mkdir(parents=True, exist_ok=True)
        recorder.raw_path.write_text(json.dumps(samples), encoding="utf-8")
        summary = recorder.stop()
        self.assertTrue(summary["available"])
        self.assertIsNone(summary["error"])
        self.assertEqual(summary["sample_count"], 2)
        self.assertTrue(summary["path"].endswith("raw/mactop.json"))
        self.assertEqual(summary["returncode"], 0)

    def test_recorder_early_exit_is_not_available_and_keeps_stderr_reason(self):
        stub = _StubProcess(returncode=1, poll_return=1)
        with (
            patch.object(
                benchmark_telemetry.shutil,
                "which",
                return_value="/opt/homebrew/bin/mactop",
            ),
            patch.object(benchmark_telemetry.subprocess, "Popen", return_value=stub),
        ):
            recorder = benchmark_telemetry.MactopRecorder(self.run_dir)
            recorder.start()
            recorder.error_path.parent.mkdir(parents=True, exist_ok=True)
            recorder.error_path.write_text(
                "mactop: invalid option -- x\ncannot open display\n", encoding="utf-8"
            )
            summary = recorder.stop()
        self.assertFalse(summary["available"])
        self.assertEqual(summary["sample_count"], 0)
        self.assertEqual(summary["returncode"], 1)
        self.assertFalse(stub.signaled)
        self.assertIn("rc=1", summary["error"])
        self.assertIn("invalid option", summary["error"])


class PowerSummaryTests(unittest.TestCase):
    def test_bracketed_edges_are_interpolated_without_extrapolating_missing_data(self):
        base = 1700000000.0
        rows = [_row(base + i, total_power=10.0, system_power=20.0) for i in (0, 1, 2)]
        summary = benchmark_telemetry.power_summary(rows, base + 0.5, base + 1.5)
        self.assertEqual(summary["observed_samples_inside_window"], 1)
        self.assertEqual(summary["interpolated_boundary_points"], 2)
        self.assertAlmostEqual(summary["coverage_ratio"], 1.0)
        self.assertAlmostEqual(summary["system_energy_j"], 20.0)
        self.assertIsNone(
            benchmark_telemetry.power_summary(
                [_row(base, total_power=10.0), _row(base + 20, total_power=10.0)],
                base + 5,
                base + 15,
            )
        )

    def test_macmon_dc_input_is_not_replaced_with_chip_power(self):
        row = benchmark_telemetry.normalize_power_sample(
            {
                "timestamp": "2026-12-09T00:00:00Z",
                "dc_in_power": 76.0,
                "sys_power": 79.0,
                "all_power": 54.0,
                "gpu_active_ratio": 0.99,
                "memory": {"ram_usage": 20 * 1024**3, "swap_usage": 0},
            }
        )
        self.assertEqual(row["soc_metrics"]["system_power"], 76.0)
        self.assertEqual(row["soc_metrics"]["total_power"], 54.0)
        self.assertEqual(row["soc_metrics"]["gpu_active"], 99.0)
        self.assertEqual(row["memory"]["used"], 20 * 1024**3)
        later = {**row, "timestamp": "2026-12-09T00:00:01Z"}
        start = benchmark_telemetry.parse_iso_epoch(row["timestamp"])
        summary = benchmark_telemetry.power_summary([row, later], start, start + 1)
        self.assertAlmostEqual(summary["system_energy_estimate_j"], 76.0)
        self.assertAlmostEqual(summary["total_power_energy_j"], 54.0)

    def test_power_summary_integrates_energy_over_covered_intervals(self):
        base = 1700000000.0
        samples = [
            _row(base + 0.0, total_power=10.0, system_power=5.0),
            _row(base + 0.5, total_power=20.0, system_power=15.0),
            _row(base + 2.0, total_power=10.0, system_power=5.0),
        ]
        summary = benchmark_telemetry.power_summary(samples, base - 5.0, base + 10.0)
        self.assertIsNotNone(summary)
        self.assertEqual(summary["sample_count"], 3)
        self.assertAlmostEqual(summary["average_total_power_w"], 15.0)
        self.assertAlmostEqual(summary["average_system_power_w"], 10.0)
        self.assertAlmostEqual(summary["peak_total_power_w"], 20.0)
        self.assertAlmostEqual(summary["peak_system_power_w"], 15.0)
        # trapezoidal: 0.5*(10+20)*0.5 + 0.5*(20+10)*1.5 = 30.0
        self.assertAlmostEqual(summary["total_power_energy_j"], 30.0)
        # trapezoidal: 0.5*(5+15)*0.5 + 0.5*(15+5)*1.5 = 20.0
        self.assertAlmostEqual(summary["system_energy_j"], 20.0)
        # only 2.0 s of the 15 s window is covered: energy must not be mean * wall
        self.assertAlmostEqual(summary["coverage_seconds"], 2.0)
        self.assertAlmostEqual(summary["coverage_ratio"], 2.0 / 15.0)
        self.assertEqual(
            summary["missing_intervals"],
            [[base - 5.0, base], [base + 2.0, base + 10.0]],
        )
        self.assertAlmostEqual(summary["system_energy_estimate_j"], 30.0)
        self.assertNotAlmostEqual(
            summary["system_energy_estimate_j"], (40.0 / 3.0) * 15.0
        )

    def test_power_summary_respects_window_boundaries(self):
        samples = [
            _row(epoch, total_power=float(epoch)) for epoch in (99, 100, 105, 110, 111)
        ]
        summary = benchmark_telemetry.power_summary(samples, 100.0, 110.0)
        self.assertEqual(summary["sample_count"], 3)
        self.assertAlmostEqual(summary["average_total_power_w"], 105.0)
        self.assertAlmostEqual(summary["peak_total_power_w"], 110.0)
        self.assertEqual(summary["missing_intervals"], [])
        self.assertAlmostEqual(summary["coverage_seconds"], 10.0)

    def test_power_summary_parses_z_and_offset_timestamps(self):
        epoch = 1700000000.0
        samples = [
            _row(epoch, total_power=10.0),
            {"timestamp": "2023-11-14T22:13:20Z", "soc_metrics": {"total_power": 20.0}},
        ]
        summary = benchmark_telemetry.power_summary(samples, epoch, epoch)
        self.assertEqual(summary["sample_count"], 2)
        self.assertAlmostEqual(summary["average_total_power_w"], 15.0)

    def test_power_summary_empty_and_invalid_data_returns_none(self):
        epoch = 1700000000.0
        self.assertIsNone(benchmark_telemetry.power_summary([], 0.0, 10.0))
        self.assertIsNone(
            benchmark_telemetry.power_summary([{"timestamp": "not-a-time"}], 0.0, 10.0)
        )
        self.assertIsNone(
            benchmark_telemetry.power_summary(
                [_row(epoch, total_power="boom")], 0.0, 10.0
            )
        )
        self.assertIsNone(
            benchmark_telemetry.power_summary(
                [
                    _row(epoch, total_power=float("nan")),
                    _row(epoch + 1, total_power=float("inf")),
                ],
                0.0,
                10.0,
            )
        )
        # all rows outside the window -> no valid data
        self.assertIsNone(
            benchmark_telemetry.power_summary([_row(20.0, total_power=10.0)], 0.0, 10.0)
        )

    def test_power_summary_filters_invalid_values_per_metric(self):
        epoch = 1700000000.0
        samples = [
            _row(epoch, total_power=10.0, system_power=float("nan")),
            _row(epoch + 1.0, total_power=None, system_power=30.0),
        ]
        summary = benchmark_telemetry.power_summary(samples, epoch - 1, epoch + 2)
        self.assertEqual(summary["sample_count"], 2)
        self.assertAlmostEqual(summary["average_total_power_w"], 10.0)
        self.assertAlmostEqual(summary["average_system_power_w"], 30.0)
        # one endpoint missing per interval -> no integrable interval for either metric
        self.assertIsNone(summary["total_power_energy_j"])
        self.assertIsNone(summary["system_energy_j"])
        self.assertAlmostEqual(summary["coverage_seconds"], 1.0)

    def test_power_summary_records_memory_units_and_thermal_states(self):
        epoch = 1700000000.0
        samples = [
            _row(epoch, total_power=10.0, used=8.0 * 1024**3, thermal_state="Normal"),
            _row(
                epoch + 1.0,
                total_power=12.0,
                used=16.0 * 1024**3,
                thermal_state="Normal",
            ),
        ]
        summary = benchmark_telemetry.power_summary(samples, epoch, epoch + 1)
        self.assertAlmostEqual(summary["peak_memory_used_gib"], 16.0)
        self.assertAlmostEqual(summary["total_power_energy_j"], 11.0)
        self.assertEqual(summary["thermal_states"], ["Normal"])

    def test_power_summary_system_power_is_separate_from_total_power(self):
        epoch = 1700000000.0
        samples = [
            _row(epoch, total_power=10.0, system_power=100.0),
            _row(epoch + 1.0, total_power=12.0, system_power=110.0),
        ]
        summary = benchmark_telemetry.power_summary(samples, epoch, epoch + 1)
        self.assertAlmostEqual(summary["average_total_power_w"], 11.0)
        self.assertAlmostEqual(summary["average_system_power_w"], 105.0)
        self.assertAlmostEqual(summary["system_energy_j"], 105.0)
        self.assertAlmostEqual(summary["total_power_energy_j"], 11.0)
        self.assertAlmostEqual(summary["system_energy_estimate_j"], 11.0)


if __name__ == "__main__":
    unittest.main()
