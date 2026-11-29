import importlib.util
import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / 'scripts/benchmark/splash_speed_metrics.py'
spec = importlib.util.spec_from_file_location('splash_speed_metrics', MODULE)
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)


class SplashMetricTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root / 'crouter'
        self.folder = self.state / 'inkling'
        self.folder.mkdir(parents=True)
        self.record = {'schema': 1, 'model': 'inkling-2-mini', 'nativeModel': 'splash/inkling-2-mini',
                       'instance': 'instance-a', 'process': {'pid': os.getpid(), 'stamp': 'localized legacy'},
                       'target': str(self.root / 'model'), 'port': 11570, 'leases': []}
        self.status = {'ready': True, 'instance': {'id': 'instance-a', 'pid': os.getpid(),
                         'model': 'splash/inkling-2-mini', 'started_at': datetime.fromisoformat('2026-11-29T04:00:00+00:00').timestamp()},
                       'maximum_context_tokens': 1010000, 'vision': True,
                       'active_requests': [], 'metrics': {'decode_tokens_per_second': 100.5,
                         'private_prompt': 'DO NOT STORE'}, 'memory_pressure': 'normal', 'thermal_state': 'fair'}
        self.log = self.folder / 'server.log'
        self.set_log('12:00:00 Loading · splash/inkling-2-mini\n')
        self.write_record()
        self.ticks = iter(range(1000))

    def write_record(self):
        (self.folder / 'server.json').write_text(json.dumps(self.record))

    def set_log(self, text):
        self.log.write_text(text)

    def add_log(self, text):
        with self.log.open('a') as stream:
            stream.write(text)

    def make(self, **kwargs):
        return collector.SplashCollector(self.state, self.root / 'run', self.root / 'output',
            fetch_status=lambda port: self.status, clock=lambda: next(self.ticks),
            command_reader=lambda pid: 'unrelated command', **kwargs)

    def standard(self):
        return ('12:00:01 Started · request 1 · input 1,000 · cached 250 · effort high · thinking on\n'
                '12:00:02 TTFT of request 1: 1500.5 ms: own prefill 1400.2, claim wait 30, decode 50, other prefill 0, unit wait 0, rest 20.3\n'
                '12:00:05 Done · request 1 · input 1,000 · cached 250 · output 120 · tools 2·PRIVATE_TOOL · TTFT 1.6s · 33.3 tok/s · 3.2 tok/cycle\n')

    def test_native_metrics_keep_duration_missing_and_privacy(self):
        self.add_log(self.standard() + '12:00:06 SECRET PROMPT DO NOT STORE\n')
        c = self.make()
        _, metadata = c.collect_once()
        row = c.instances['instance-a']['requests'][0]
        self.assertEqual(metadata['terminal_success'], 1)
        self.assertEqual(row['uncached_prompt_tokens'], 750)
        self.assertEqual(row['output_tokens'], 120)
        self.assertAlmostEqual(row['prefill_seconds'], 1.4002)
        self.assertEqual(row['decode_tok_s'], 33.3)
        self.assertEqual(row['server_ttft_seconds'], 1.6)
        self.assertIsNone(row['decode_seconds'])
        self.assertIsNone(row['prefill_tok_s'])
        self.assertIsNone(row['finish_reason'])
        self.assertFalse(row['speed_eligible'])
        self.assertTrue(row['reported_speed_eligible'])
        text = ''.join(p.read_text() for p in (self.root / 'run').rglob('*.json*'))
        self.assertNotIn('PRIVATE_TOOL', text)
        self.assertNotIn('SECRET PROMPT', text)
        self.assertNotIn('DO NOT STORE', text)
        self.assertNotIn(str(self.root), text)

    def test_repeated_polls_and_resume_do_not_duplicate_events(self):
        self.add_log(self.standard())
        c = self.make()
        c.collect_once()
        path = self.root / 'run/results.jsonl'
        before = path.read_bytes()
        c.collect_once()
        self.assertEqual(path.read_bytes(), before)
        resumed = self.make()
        resumed.collect_once()
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(len(resumed.instances['instance-a']['requests']), 1)

    def test_concurrent_requests_use_ids_not_order(self):
        self.add_log('12:00:01 Started · request 1 · input 100 · cached 0\n'
                     '12:00:02 Started · request 2 · input 200 · cached 150\n'
                     '12:00:03 Done · request 2 · input 200 · cached 150 · output 10 · 20.0 tok/s\n'
                     '12:00:04 Cancelled · request 1 · input 100 · cached 0 · output 5 · 10.0 tok/s\n')
        c = self.make(); c.collect_once()
        a, b = c.instances['instance-a']['requests']
        self.assertEqual((a['status'], a['output_tokens']), ('cancelled', 5))
        self.assertEqual((b['status'], b['output_tokens']), ('terminal_success', 10))
        self.assertFalse(a['reported_speed_eligible'])
        self.assertTrue(b['reported_speed_eligible'])

    def test_recover_journal_before_checkpoint_without_duplicate_append(self):
        self.add_log(self.standard())
        c = self.make()
        c.collect_once()
        path = self.root / 'run/results.jsonl'
        before = path.read_bytes()
        # Simulate a crash after durable journals but before checkpoint replace.
        (self.root / 'run/splash-observer-state.json').unlink()
        resumed = self.make()
        resumed.collect_once()
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(len(resumed.instances['instance-a']['requests']), 1)
        self.assertEqual(resumed.instances['instance-a']['requests'][0]['status'], 'terminal_success')

    def test_recover_missing_aggregate_journal_copy(self):
        self.add_log(self.standard())
        c = self.make()
        c.collect_once()
        path = self.root / 'run/results.jsonl'
        before = path.read_bytes()
        (self.root / 'run/splash-observer-state.json').unlink()
        path.unlink()
        resumed = self.make()
        resumed.collect_once()
        self.assertEqual(path.read_bytes(), before)

    def test_resume_does_not_bridge_unobserved_status_interval(self):
        self.status['active_requests'] = [{'id': 1, 'phase': 'decode', 'generated_tokens': 20}]
        c = self.make(); c.collect_once()
        self.status['active_requests'][0]['generated_tokens'] = 40
        resumed = self.make(); resumed.collect_once()
        self.assertEqual(resumed.instances['instance-a']['windows'], [])
        self.status['active_requests'][0]['generated_tokens'] = 50
        resumed.collect_once()
        self.assertEqual(len(resumed.instances['instance-a']['windows']), 1)

    def test_context_snapshot_rejects_untrusted_values(self):
        for value in ('PRIVATE_CONTEXT_SENTINEL', {'prompt': 'PRIVATE_CONTEXT_SENTINEL'},
                      -1, float('inf'), True):
            with self.subTest(value=value):
                self.status['maximum_context_tokens'] = value
                c = self.make(); c.collect_once()
                path = self.root / 'run/instances/instance-a/config.snapshot.json'
                text = path.read_text()
                self.assertIsNone(json.loads(text)['maximum_context_tokens'])
                self.assertNotIn('PRIVATE_CONTEXT_SENTINEL', text)
                # Force a fresh instance configuration for the next subcase.
                (self.root / 'run/splash-observer-state.json').unlink()

    def test_error_does_not_store_error_message_or_count_as_success(self):
        self.add_log('12:00:01 Started · request 1 · input 100 · cached 0\n'
                     '12:00:02 Error · request 1 · capacity_error · PRIVATE PROMPT /home/person\n')
        c = self.make(); c.collect_once()
        row = c.instances['instance-a']['requests'][0]
        self.assertEqual(row['status'], 'terminal_failure')
        self.assertEqual(row['failure_kind'], 'capacity_error')
        self.assertNotIn('PRIVATE', (self.root / 'run/results.jsonl').read_text())
        self.assertFalse(row['reported_speed_eligible'])

    def test_zero_cache_is_distinct_from_missing(self):
        self.add_log('12:00:01 Started · request 1 · input 100 · cached 0\n'
                     '12:00:02 Started · request 2 · input 100\n')
        c = self.make(); c.collect_once()
        a, b = c.instances['instance-a']['requests']
        self.assertEqual(a['uncached_prompt_tokens'], 100)
        self.assertEqual(a['prefix_cache_state'], 'no_prefix_reuse')
        self.assertIsNone(b['cached_tokens'])
        self.assertEqual(b['prefix_cache_state'], 'unknown')

    def test_midnight_uses_instance_date(self):
        self.status['instance']['started_at'] = datetime.fromisoformat('2026-11-29T15:59:58+00:00').timestamp()
        self.set_log('23:59:58 Loading · splash/inkling-2-mini\n'
                     '23:59:59 Started · request 1 · input 1 · cached 0\n'
                     '00:00:02 Done · request 1 · input 1 · cached 0 · output 2 · 1.0 tok/s\n')
        c = self.make(); c.collect_once()
        row = c.instances['instance-a']['requests'][0]
        self.assertTrue(row['started_at'].startswith('2026-11-29T23:59:59'))
        self.assertTrue(row['ended_at'].startswith('2026-11-30T00:00:02'))

    def test_restarts_with_recycled_request_ids_are_separate(self):
        self.add_log(self.standard())
        c = self.make(); c.collect_once()
        self.record['instance'] = 'instance-b'; self.write_record()
        self.status['instance']['id'] = 'instance-b'
        self.status['instance']['started_at'] += 600
        self.add_log('12:10:00 Loading · splash/inkling-2-mini\n'
                     '12:10:01 Started · request 1 · input 20 · cached 0\n'
                     '12:10:02 Done · request 1 · input 20 · cached 0 · output 2 · 2.0 tok/s\n')
        c.collect_once()
        self.assertEqual(len(c.instances), 2)
        self.assertEqual(len(c.instances['instance-b']['requests']), 1)
        self.assertEqual(c.instances['instance-b']['requests'][0]['prompt_tokens'], 20)

    def test_rotation_replay_deduplicates_and_new_lines_append(self):
        text = '12:00:00 Loading · splash/inkling-2-mini\n' + self.standard()
        self.set_log(text)
        c = self.make(); c.collect_once()
        before = (self.root / 'run/results.jsonl').read_bytes()
        self.log.rename(self.folder / 'old.log')
        self.set_log(text)
        c.collect_once()
        self.assertEqual((self.root / 'run/results.jsonl').read_bytes(), before)
        self.add_log('12:00:07 Started · request 3 · input 3 · cached 0\n')
        c.collect_once()
        self.assertEqual(len(c.instances['instance-a']['requests']), 2)

    def test_copytruncate_and_partial_utf8_line(self):
        self.add_log(self.standard())
        c = self.make(); c.collect_once()
        self.set_log('12:00:06 Started · request 2 · input 2 · cached 0')
        c.collect_once()
        self.assertEqual(len(c.instances['instance-a']['requests']), 1)
        self.add_log('\n')
        c.collect_once()
        self.assertEqual(len(c.instances['instance-a']['requests']), 2)

    def test_no_loading_marker_does_not_guess_old_instance(self):
        self.set_log(self.standard())
        c = self.make(); c.collect_once()
        self.assertEqual(c.instances['instance-a']['requests'], [])
        self.assertFalse(c.instances['instance-a']['backfill_available'])
        self.add_log('12:10:00 Done · request 9 · input 1 · cached 0 · output 2 · 1.0 tok/s\n')
        c.collect_once()
        self.assertEqual(c.instances['instance-a']['requests'][0]['status'], 'terminal_success')
        self.assertIsNone(c.instances['instance-a']['requests'][0]['started_at'])

    def test_unverified_instance_pid_or_model_never_collects(self):
        for key, value in [('id', 'other'), ('pid', os.getpid() + 1000), ('model', 'other/model')]:
            with self.subTest(key=key):
                old = self.status['instance'][key]
                self.status['instance'][key] = value
                c = self.make(); _, meta = c.collect_once()
                self.assertEqual(meta['currently_verified_instances'], 0)
                self.assertFalse(c.instances)
                self.status['instance'][key] = old

    def test_status_windows_require_two_decode_samples_after_first_output(self):
        c = self.make()
        def sample(phase, count):
            self.status['active_requests'] = [{'id': 1, 'phase': phase, 'generated_tokens': count, 'prompt_tokens': 100}]
            c.collect_once()
        sample('prefill', 0); sample('decode', 10); sample('decode', 30)
        windows = c.instances['instance-a']['windows']
        self.assertEqual(len(windows), 1)
        self.assertEqual(windows[0]['interval_decode_tok_s'], 20)
        self.assertFalse(windows[0]['complete_decode_interval'])
        self.assertEqual(windows[0]['window_scope'], 'observed_status_counter_interval')

    def test_late_ttft_does_not_reopen_terminal_request(self):
        self.add_log('12:00:01 Started · request 1 · input 10 · cached 0\n'
                     '12:00:02 Done · request 1 · input 10 · cached 0 · output 2 · 1.0 tok/s\n'
                     '12:00:02 TTFT of request 1: 1000 ms: own prefill 900, rest 100\n')
        c = self.make(); c.collect_once()
        self.assertEqual(len(c.instances['instance-a']['requests']), 1)
        self.assertEqual(c.instances['instance-a']['requests'][0]['status'], 'terminal_success')

    def test_source_manifest_is_portable_and_does_not_rehash_weights(self):
        target = self.root / 'model.gguf'; target.write_text('not actual weights')
        assembly = self.root / '.resolved' / ('a' * 64); assembly.mkdir(parents=True)
        (assembly / 'model.json').write_text(json.dumps({'model': str(target), 'target_format': 'gguf',
             'files': {'target/model.gguf': {'path': '/private/DO_NOT_STORE', 'bytes': 123, 'digest': 'b' * 64}}}))
        self.record['target'] = str(target)
        identity = collector.source_identity(self.record, lambda pid: f'python -m server.server {assembly} --model splash/inkling-2-mini')
        self.assertEqual(identity['model_sha256'], 'b' * 64)
        self.assertEqual(identity['source_files'][0]['digest_scheme'], 'sha256')
        self.assertNotIn(str(self.root), json.dumps(identity))
        self.assertNotIn('DO_NOT_STORE', json.dumps(identity))

    def test_configuration_cannot_mix_different_source_roots(self):
        self.make()
        with self.assertRaisesRegex(ValueError, 'configuration differs'):
            collector.SplashCollector(self.root / 'different', self.root / 'run', self.root / 'output')

    def test_finalize_does_not_classify_unfinished_as_model_failure(self):
        self.add_log('12:00:01 Started · request 1 · input 100 · cached 0\n')
        c = self.make(); c.collect_once(); meta = c.finalize('stopped')
        self.assertEqual(meta['terminal_failure'], 0)
        self.assertEqual(meta['queue_status'], 'stopped')
        self.assertEqual(c.instances['instance-a']['requests'][0]['status'], 'started')


if __name__ == '__main__':
    unittest.main()
