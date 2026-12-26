"""Check macOS metric units and missing readings without sampling the host."""

from __future__ import annotations

from collections import namedtuple
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

from scripts.benchmark.benchmark_memory import (
    disk_snapshot,
    free_percent,
    pressure_level,
    process_rss_gib,
    raw_resource_snapshot,
    swap_gib,
)

_DiskUsage = namedtuple("_DiskUsage", ["total", "used", "free"])


class BenchmarkMemoryTests(TestCase):
    def test_memory_probes_parse_command_results(self) -> None:
        command = Mock(
            return_value={"stdout": "vm.swapusage: total = 2048.00M used = 512.00M free = 1536.00M"}
        )
        self.assertEqual(swap_gib(command), 0.5)
        command.assert_called_once_with(["sysctl", "vm.swapusage"])

        command.reset_mock()
        command.return_value = {"stdout": "System-wide memory free percentage: 72.5%"}
        self.assertEqual(free_percent(command), 72.5)
        command.assert_called_once_with(["memory_pressure", "-Q"], timeout=15)

        command.reset_mock()
        command.return_value = {"stdout": "2"}
        self.assertEqual(pressure_level(command), 2)
        command.assert_called_once_with(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"])

    def test_unavailable_and_nonzero_returncode_readings_remain_unknown(self) -> None:
        for probe in (swap_gib, free_percent, pressure_level):
            with self.subTest(probe=probe.__name__):
                self.assertIsNone(probe(Mock(return_value={"error": "command unavailable"})))
                self.assertIsNone(probe(Mock(return_value={"returncode": 1, "stdout": "72.5%"})))

    def test_free_percent_and_pressure_reject_malformed_or_out_of_range_values(self) -> None:
        self.assertIsNone(free_percent(Mock(return_value={"stdout": "free percentage: ...%"})))
        self.assertIsNone(free_percent(Mock(return_value={"stdout": "free percentage: 104.2%"})))
        self.assertIsNone(pressure_level(Mock(return_value={"stdout": "-1"})))

    def test_process_rss_gib_validates_pid_and_output(self) -> None:
        with self.assertRaises(TypeError):
            process_rss_gib(Mock(), True)  # type: ignore[arg-type]
        self.assertIsNone(process_rss_gib(Mock(), 0))
        self.assertIsNone(process_rss_gib(Mock(), -5))
        self.assertEqual(process_rss_gib(Mock(return_value={"stdout": "1048576\n"}), 123), 1.0)
        self.assertIsNone(process_rss_gib(Mock(return_value={"stdout": "-100"}), 123))
        self.assertIsNone(process_rss_gib(Mock(return_value={"returncode": 1, "stdout": "1024"}), 123))

    def test_disk_snapshot_handles_zero_capacity_without_division_error(self) -> None:
        with patch("scripts.benchmark.benchmark_memory.shutil.disk_usage", return_value=_DiskUsage(0, 0, 0)):
            snap = disk_snapshot(Path("."))
        self.assertEqual(snap, {"total_gib": 0.0, "used_gib": 0.0, "free_gib": 0.0, "free_fraction": 0.0})

    def test_raw_resource_snapshot_rejects_boolean_or_non_positive_pid(self) -> None:
        with self.assertRaises(TypeError):
            raw_resource_snapshot(pid=False)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            raw_resource_snapshot(pid=0)
