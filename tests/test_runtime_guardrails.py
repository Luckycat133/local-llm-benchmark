import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.benchmark.agent_profile_check import agent_environment, load_profile
from scripts.benchmark.runtime_guardrails import check_environment, failure_policy, IncidentMonitor


class GuardrailTests(unittest.TestCase):
    def test_all_prepared_models(self):
        for name in ('bonsai', 'q2', 'q4', 'q8'):
            common, model = load_profile(name)
            env = agent_environment(name, {})
            if model['model_path']:
                self.assertTrue(check_environment(common, env, model['model_path'])['passed'])
            else:
                with self.assertRaises(RuntimeError):
                    check_environment(common, env, model['model_path'])

    def test_stale_limits_and_budget_rejected(self):
        common, model = load_profile('bonsai')
        for key, value in [('MLX_VLM_TOKEN_QUEUE_TIMEOUT', '600'), ('MLX_TOP_K', '1'),
                           ('MLX_VLM_THINKING_BUDGET', '4096'), ('LONG_KV_VECTOR_ATTENTION', '1'),
                           ('MLX_MAX_OPS_PER_BUFFER', '1')]:
            env = agent_environment('bonsai', {})
            env[key] = value
            with self.assertRaises(RuntimeError):
                check_environment(common, env, model['model_path'])

    def test_image_workaround_requires_explicit_phase(self):
        common, model = load_profile('bonsai')
        env = agent_environment('bonsai', {})
        env['APC_IMAGE_EMBED_HASH_FIX'] = '1'
        with self.assertRaises(RuntimeError):
            check_environment(common, env, model['model_path'])
        self.assertTrue(check_environment(common, env, model['model_path'], image_apc=True)['passed'])

    def test_failure_policy(self):
        self.assertFalse(failure_policy('Impacting Interactivity')['retry'])
        self.assertEqual(failure_policy('Timed out waiting for 600s')['kind'], 'token_wait_timeout')
        self.assertEqual(failure_policy('allocation failed')['kind'], 'allocation_failure')
        self.assertTrue(failure_policy('connection reset', 0)['retry'])
        self.assertFalse(failure_policy('connection reset', 2)['retry'])

    def test_monitor_deduplicates_without_overwriting_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            text = 'Request failed: Impacting Interactivity\n'
            (run / 'server.log').write_text(text)
            with patch('scripts.benchmark.runtime_guardrails.subprocess.run'):
                self.assertEqual(len(IncidentMonitor(run).poll()), 1)
                self.assertEqual(IncidentMonitor(run).poll(), [])
            self.assertEqual((run / 'server.log').read_text(), text)

    def test_uncaught_worker_traceback_is_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            (run / 'server.log').write_text('Traceback (most recent call last):\n  worker\nRuntimeError: Impacting Interactivity\n')
            with patch('scripts.benchmark.runtime_guardrails.subprocess.run'):
                events = IncidentMonitor(run).poll()
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]['kind'], 'metal_interactivity')
