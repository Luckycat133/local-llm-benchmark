import importlib.util
import io
import json
import math
import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

PATH = Path(__file__).resolve().parents[1] / 'scripts/benchmark/splash_resources.py'
spec = importlib.util.spec_from_file_location('splash_resources_test', PATH)
resources = importlib.util.module_from_spec(spec)
spec.loader.exec_module(resources)

VM = '''Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free: 10.
Pages active: 30.
Pages inactive: 40.
Pages speculative: 5.
Pages wired down: 20.
Pages occupied by compressor: 7.
Pages stored in compressor: 14.
'''


class ResourceTests(unittest.TestCase):
    def runner(self, argv):
        values = {
            ('sysctl', '-n', 'hw.memsize'): '3276800',
            ('vm_stat',): VM,
            ('sysctl', '-n', 'vm.swapusage'): 'total = 2.00G used = 512.25M free = 1535.75M (encrypted)',
            ('ps', '-axo', 'pid=,ppid=,rss='): '10 1 100\n11 10 200\n12 11 300\n13 1 500\n',
            ('sysctl', '-n', 'machdep.cpu.brand_string'): 'Apple Test CPU',
            ('sysctl', '-n', 'hw.ncpu'): '12',
        }
        return values[tuple(argv)]

    def test_memory_scope_and_compressed_physical_are_distinct(self):
        row = resources.sample_resources(10, runner=self.runner, system='Darwin')
        self.assertEqual(row['machine_memory_used_bytes'], 3276800 - 10 * 16384)
        self.assertEqual(row['machine_memory_compressed_bytes'], 7 * 16384)
        self.assertEqual(row['machine_memory_compressor_stored_bytes'], 14 * 16384)
        self.assertIn('file_cache', row['machine_memory_scope'])
        self.assertEqual(row['swap_used_bytes'], round(512.25 * 1024 ** 2))

    def test_frontend_and_native_engine_descendants_are_both_sampled(self):
        row = resources.sample_resources(10, runner=self.runner, system='Darwin')
        self.assertEqual(row['frontend_rss_bytes'], 100 * 1024)
        self.assertEqual(row['process_tree_rss_bytes'], 600 * 1024)
        self.assertEqual(row['process_tree_process_count'], 3)
        self.assertIn('not_deduplicated', row['process_tree_rss_scope'])

    def test_missing_pid_does_not_mean_zero_rss(self):
        row = resources.sample_resources(999, runner=self.runner, system='Darwin')
        self.assertIsNone(row['process_tree_rss_gib'])
        self.assertEqual(row['availability']['process_tree_rss'], 'root_pid_not_observed')

    def test_missing_commands_leave_nulls_and_sanitized_reasons(self):
        def failure(argv):
            raise PermissionError('/private/user-name/secret is not recorded')
        row = resources.sample_resources(10, runner=failure, system='Darwin')
        self.assertIsNone(row['machine_memory_used_gib'])
        self.assertIsNone(row['swap_used_gib'])
        self.assertIsNone(row['total_power_watts'])
        self.assertNotIn('secret', str(row))
        self.assertEqual(row['availability']['swap'], 'permission_denied')

    def test_native_memory_and_states_are_allowlisted(self):
        status = {'memory_actual': {'current_bytes': 1234, 'peak_bytes': 0,
                                    'allocated_bytes': float('nan'), 'secret': 'not copied'},
                  'memory_pressure': 'normal', 'thermal_state': 'fair',
                  'prompt': 'private data', 'instance': {'model': '/private/user-name'}}
        row = resources.sample_resources(None, status, runner=self.runner, system='Darwin')
        self.assertEqual(row['native_current_bytes'], 1234)
        self.assertEqual(row['native_peak_bytes'], 0)
        self.assertIsNone(row['native_allocated_bytes'])
        self.assertEqual(row['thermal_state'], 'fair')
        self.assertNotIn('private', str(row))

    def test_measured_swap_zero_is_kept(self):
        self.assertEqual(resources.parse_swapusage('total = 0.00M used = 0.00M free = 0.00M')['swap_used_bytes'], 0)
        self.assertEqual(resources.parse_swapusage('unsupported'), {})

    def test_explicit_power_sample_needs_current_timestamp(self):
        sample = {'timestamp': 1000, 'soc_metrics': {'total_power': 0.0, 'gpu_power': 2.3,
                                                   'soc_temp': 53.2, 'secret': 'not copied'}}
        metrics, reason = resources.mactop_metrics(sample, now=1002)
        self.assertEqual(reason, 'available')
        self.assertEqual(metrics['total_power_watts'], 0.0)
        self.assertEqual(metrics['soc_temperature_celsius'], 53.2)
        self.assertNotIn('secret', str(metrics))
        self.assertEqual(resources.mactop_metrics(sample, now=1010), ({}, 'sample_not_current'))
        self.assertEqual(resources.mactop_metrics({'soc_metrics': sample['soc_metrics']}, now=1002),
                         ({}, 'sample_timestamp_unavailable'))

    def test_invalid_power_and_status_numbers_are_not_zero(self):
        data, _ = resources.mactop_metrics({'timestamp': 1000, 'soc_metrics':
                                          {'total_power': math.inf, 'gpu_power': True, 'soc_temp': -1}}, now=1000)
        self.assertEqual(data, {})
        row = resources.sample_resources(None, {}, system='Linux')
        self.assertIsNone(row['energy_wh'])
        self.assertEqual(row['availability']['machine_memory'], 'unsupported_platform')
        self.assertIsNone(resources._number(10 ** 1000))

    def test_mactop_power_does_not_launch_processes_or_imply_energy(self):
        with patch.object(resources, '_command', side_effect=AssertionError('must not launch')):
            with patch.object(resources.time, 'time', return_value=1002):
                row = resources.sample_resources(None, {}, system='Linux',
                    mactop_sample={'timestamp': 1000, 'soc_metrics': {'total_power': 10}})
        self.assertEqual(row['total_power_watts'], 10)
        self.assertIsNone(row['energy_wh'])

    def test_hardware_has_no_node_name_or_personal_configuration(self):
        with patch.object(resources.platform, 'node', side_effect=AssertionError('private hostname')):
            row = resources.hardware_snapshot(runner=self.runner, system='Darwin')
        self.assertEqual(row['cpu_model'], 'Apple Test CPU')
        self.assertEqual(row['cpu_logical_cores'], 12)
        self.assertEqual(row['memory_total_bytes'], 3276800)
        self.assertNotIn('hostname', row)

    def test_process_tree_parser_handles_cycle_without_looping(self):
        result = resources.parse_process_rss('10 11 100\n11 10 200\n', 10)
        self.assertEqual(result['process_tree_process_count'], 2)

    def test_command_uses_c_locale_without_personal_environment(self):
        completed = subprocess.CompletedProcess(['vm_stat'], 0, stdout=VM, stderr='')
        with patch.object(resources.subprocess, 'run', return_value=completed) as run:
            resources._command(['vm_stat'])
        kwargs = run.call_args.kwargs
        self.assertEqual(kwargs['env']['LC_ALL'], 'C')
        self.assertNotIn('HOME', kwargs['env'])


class MactopFeedTests(unittest.TestCase):
    def sample(self, timestamp=1000):
        return {"timestamp": timestamp, "soc_metrics": {"total_power": 12.4,
                "soc_temp": 51, "gpu_power": 0, "secret": "private"},
                "memory": {"used": 1024, "username": "private"},
                "processes": [{"command": "private"}], "network": "private"}

    def test_array_ndjson_chunked_objects_and_escaped_braces(self):
        parser = resources._MactopObjects()
        raw = json.dumps([dict(self.sample(), ignored='brace } and \"'), self.sample()])
        raw += '\n' + json.dumps(self.sample()) + '\n'
        values = []
        for offset in range(0, len(raw), 7):
            values.extend(parser.feed(raw[offset:offset + 7]))
        self.assertEqual(len(values), 3)
        self.assertEqual(values[2]['soc_metrics']['total_power'], 12.4)

    def test_parser_discards_oversized_object_without_nested_leak(self):
        parser = resources._MactopObjects(limit=128)
        oversized = json.dumps({"private": "x" * 500, "nested": self.sample()})
        values = list(parser.feed(oversized + json.dumps({"timestamp": 1000})))
        self.assertEqual(values, [{"timestamp": 1000}])
        self.assertEqual(parser.buffer, [])

    def test_feed_sanitizes_and_uses_isolated_configuration(self):
        fake = Mock()
        fake.stdout = io.BytesIO(json.dumps([self.sample()]).encode())
        fake.poll.return_value = None
        with patch.object(resources.subprocess, 'Popen', return_value=fake) as popen:
            feed = resources.MactopFeed('/test/mactop', interval=2).start()
            feed._thread.join(timeout=1)
            home = popen.call_args.kwargs['env']['HOME']
            self.assertTrue(Path(home).is_dir())
            self.assertEqual(popen.call_args.args[0], ['/test/mactop', '--headless', '--count',
                             '0', '--interval', '2000', '--format', 'json'])
            environment = popen.call_args.kwargs['env']
            self.assertEqual(environment['LC_ALL'], 'C')
            self.assertTrue(all(environment[key].startswith(home) for key in
                ('XDG_STATE_HOME', 'XDG_CONFIG_HOME', 'XDG_CACHE_HOME', 'XDG_DATA_HOME')))
            with patch.object(resources.time, 'time', return_value=1002):
                latest = feed.latest()
                self.assertNotIn('private', str(latest))
                self.assertNotIn('network', latest)
                self.assertEqual(latest['soc_metrics']['gpu_power'], 0)
                latest['soc_metrics']['total_power'] = 99
                self.assertEqual(feed.latest()['soc_metrics']['total_power'], 12.4)
            with patch.object(resources.time, 'time', return_value=1010):
                self.assertIsNone(feed.latest())
            feed.start()
            self.assertEqual(popen.call_count, 1)
            feed.stop()
            feed.stop()
            self.assertFalse(Path(home).exists())
            fake.terminate.assert_called_once_with()
            fake.kill.assert_not_called()

    def test_start_failure_is_sanitized_and_removes_temporary_home(self):
        with patch.object(resources.subprocess, 'Popen', side_effect=PermissionError('/private/path')):
            feed = resources.MactopFeed('/test/mactop').start()
        self.assertEqual(feed.availability, 'start_failed')
        self.assertIsNone(feed._temporary)
        self.assertIsNone(feed.latest())
        feed.stop()

    def test_stop_kills_only_owned_process_after_bounded_wait(self):
        owned = Mock()
        owned.poll.return_value = None
        owned.stdout = io.BytesIO()
        owned.wait.side_effect = [subprocess.TimeoutExpired('owned', 1), 0]
        feed = resources.MactopFeed('/test/mactop')
        feed.process = owned
        with patch.object(resources.os, 'kill', side_effect=AssertionError('no PID signalling')):
            feed.stop()
        owned.terminate.assert_called_once_with()
        owned.kill.assert_called_once_with()
        self.assertEqual([call.kwargs['timeout'] for call in owned.wait.call_args_list], [1, 1])

    def test_invalid_or_missing_timestamps_and_intervals(self):
        self.assertIsNone(resources._sanitized_mactop({'soc_metrics': {'total_power': 10}}))
        for interval in (0, -1, True, math.inf, 61):
            with self.assertRaises(ValueError):
                resources.MactopFeed('/test/mactop', interval=interval)


if __name__ == '__main__':
    unittest.main()
