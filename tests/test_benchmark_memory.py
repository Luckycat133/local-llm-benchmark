"""Check macOS metric units and missing readings without sampling the host."""
from unittest import TestCase
from unittest.mock import Mock

from scripts.benchmark.benchmark_memory import free_percent, pressure_level, swap_gib


class BenchmarkMemoryTests(TestCase):
    def test_memory_probes_parse_command_results(self):
        command = Mock(return_value={"stdout": "vm.swapusage: total = 2048.00M used = 512.00M free = 1536.00M"})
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

    def test_unavailable_readings_remain_unknown(self):
        for probe in (swap_gib, free_percent, pressure_level):
            with self.subTest(probe=probe.__name__):
                self.assertIsNone(probe(Mock(return_value={"error": "command unavailable"})))
