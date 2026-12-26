import sys
import importlib.util
import json
import unittest
from types import SimpleNamespace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('profiles', ROOT / 'scripts/benchmark/agent_profile_check.py')
profiles = importlib.util.module_from_spec(spec)
spec.loader.exec_module(profiles)


class ProfileTests(unittest.TestCase):
    def test_official_sampler_and_user_constraints(self):
        profiles.validate(json.loads(profiles.PROFILES.read_text()))

    def test_disabled_cache_rejected(self):
        data = json.loads(profiles.PROFILES.read_text())
        data['common']['mlx_vlm_environment']['APC_ENABLED'] = '0'
        with self.assertRaises(AssertionError):
            profiles.validate(data)

    def test_all_model_environments_override_stale_sampling_and_budget(self):
        for name in ('bonsai', 'q2', 'q4', 'q8'):
            env = profiles.agent_environment(name, {'MLX_VLM_THINKING_BUDGET': '100',
                                                  'MLX_TOP_K': '1', 'APC_ENABLED': '0'})
            self.assertNotIn('MLX_VLM_THINKING_BUDGET', env)
            self.assertEqual(env['APC_ENABLED'], '1')
            self.assertEqual(env['MLX_VLM_TOKEN_QUEUE_TIMEOUT'], '0')
            self.assertEqual(env['MLX_TOP_K'], '20')
            self.assertEqual(env['MLX_REASONING_EFFORT'], 'xhigh')
            self.assertEqual(profiles.request_settings(name)['chat_template_kwargs']['preserve_thinking'], True)

    def test_mtp_never_silently_falls_back(self):
        self.assertIsNone(profiles.server_plan('q8')['command'])
        self.assertIn('--mtp', profiles.server_plan('q4')['command'])
        self.assertNotIn('--mtp', profiles.server_plan('q4', mtp=False)['command'])
        with self.assertRaises(ValueError):
            profiles.server_plan('q2', mtp=True)

    def test_explicit_q8_http_entry_preserves_base_identity(self):
        command = profiles.server_plan('q8', mtp=True, reference_dir=ROOT / 'runs/test/model-reference')['command']
        self.assertIn(str(ROOT / 'scripts/benchmark/q8_optiq_server.py'), command)
        self.assertIn('--mtp', command)
        self.assertEqual(command[command.index('--model') + 1], profiles.load_profile('q8')[1]['model_path'])
        other = profiles.server_plan('q8', mtp=True, reference_dir=ROOT / 'runs/test/q8-model-reference-random')['command']
        self.assertEqual(command, other)

    def test_q4_runtime_flags_are_explicit(self):
        plan = profiles.server_plan('q4', mtp=False)
        command = plan['command']
        self.assertEqual(command[command.index('--prefill-step-size') + 1], '256')
        self.assertEqual(command[command.index('--max-concurrent') + 1], '1')
        self.assertEqual(command[command.index('--max-context') + 1], 'off')
        self.assertNotIn('OPTIQ_PREFILL_STEP', plan['environment'])
        self.assertFalse(plan['launch_allowed'])

    def test_q4_engine_prefill_wrapper_forwards_256(self):
        module_spec = importlib.util.spec_from_file_location('q4server',
            ROOT / 'scripts/benchmark/q4_optiq_server.py')
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)
        class Engine:
            def _prefill_chunked(self, ids, cache, step=None):
                return step, ids, cache
        module.install_engine_prefill(Engine)
        self.assertEqual(Engine()._prefill_chunked([1, 2], 'cache'), (256, [1, 2], 'cache'))
        with self.assertRaises(ValueError):
            Engine()._prefill_chunked([1], None, step=512)

    def test_q4_prefill_materializes_cache_at_every_chunk(self):
        spec = importlib.util.spec_from_file_location('q4bounded', ROOT / 'scripts/benchmark/q4_optiq_server.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        calls = []
        class Engine:
            def _prefill_chunked(self, ids, cache, step=None):
                calls.append(('forward', len(ids), step))
                cache[0].state = len(ids)
                return 'hidden', 'logits'
        module.install_engine_prefill(Engine,
            evaluate=lambda h, l, states: calls.append(('eval', states)),
            clear_cache=lambda: calls.append(('clear',)))
        self.assertEqual(Engine()._prefill_chunked(list(range(600)), [SimpleNamespace(state=0)]), ('hidden','logits'))
        self.assertEqual(calls, [('forward',256,256),('eval',[256]),('clear',),
            ('forward',256,256),('eval',[256]),('clear',),('forward',88,256),('eval',[88]),('clear',)])

    def test_text_long_kv_installer_targets_attention_owner(self):
        spec = importlib.util.spec_from_file_location('textvector', ROOT / 'scripts/benchmark/long_kv_vector_attention.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        try:
            from mlx_lm.models import qwen3_5, qwen3_next
        except ModuleNotFoundError:
            if sys.platform == 'darwin':
                raise
            self.skipTest('mlx_lm requires Apple Silicon / macOS')
        original = qwen3_next.scaled_dot_product_attention
        try:
            module.install_text()
        except RuntimeError as exc:
            if 'reviewed MLX/LM versions' in str(exc):
                self.skipTest(str(exc))
            raise
        try:
            self.assertIsNot(qwen3_next.scaled_dot_product_attention, original)
            self.assertIs(qwen3_5.Attention.__call__.__globals__['scaled_dot_product_attention'], qwen3_next.scaled_dot_product_attention)
        finally:
            qwen3_next.scaled_dot_product_attention = original

    def test_optiq_ar_and_mtp_decode_materialize_committed_state(self):
        spec = importlib.util.spec_from_file_location('q4decode', ROOT / 'scripts/benchmark/q4_optiq_server.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        calls = []
        class Engine:
            def _ar_loop_iter(self, cache):
                cache[0].state = 'ar-state'
                yield (1, False)
            def _mtp_loop_iter(self, cache):
                cache[0].state = 'committed-mtp-state'
                yield (2, True)
        module.install_engine_decode_state(Engine, lambda states: calls.append(states), lambda: calls.append('clear'))
        cache = [SimpleNamespace(state=None)]
        self.assertEqual(list(Engine()._ar_loop_iter(cache)), [(1,False)])
        self.assertEqual(list(Engine()._mtp_loop_iter(cache)), [(2,True)])
        self.assertEqual(calls, [['ar-state'],'clear',['committed-mtp-state'],'clear'])

    def test_q4_nontrimmable_prefix_snapshot_does_not_alias_decode_cache(self):
        spec = importlib.util.spec_from_file_location('q4prefix', ROOT / 'scripts/benchmark/q4_optiq_server.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        saved = []
        class Engine:
            def _prefill_chunked(self, ids, cache, step=None):
                cache.extend(ids)
                return ids, list(cache)
        generator = SimpleNamespace(model_provider=SimpleNamespace(model_key='exact-model'),
            prompt_cache=SimpleNamespace(insert_cache=lambda *a, **k: saved.append((a, k))))
        module.install_engine_prefill(Engine)
        cache = []
        token = module.REQUEST_CACHE.set({'generator': generator, 'prompt': [1, 2, 3, 4, 5]})
        try:
            Engine()._prefill_chunked([1, 2, 3, 4, 5], cache)
        finally:
            module.REQUEST_CACHE.reset(token)
        cache.append(99)
        self.assertEqual(saved, [(('exact-model', [1, 2, 3], [1, 2, 3]), {'cache_type': 'user'})])
        self.assertEqual(cache, [1, 2, 3, 4, 5, 99])

    def test_q4_vision_thinking_default_is_enabled(self):
        spec = importlib.util.spec_from_file_location('q4thinking', ROOT / 'scripts/benchmark/q4_optiq_server.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        class Engine:
            def _vlm_prefill_inputs(self, prompt, images, *, messages=None, enable_thinking=False):
                return enable_thinking
        module.install_vision_thinking(Engine)
        self.assertTrue(Engine()._vlm_prefill_inputs('', []))
        with self.assertRaises(ValueError):
            Engine()._vlm_prefill_inputs('', [], enable_thinking=False)

    def test_q4_stream_sampler_is_scoped_and_covers_simple_tokens(self):
        module_spec = importlib.util.spec_from_file_location('q4sampling',
            ROOT / 'scripts/benchmark/q4_optiq_server.py')
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)
        calls = []
        backend = SimpleNamespace()
        def truncated(logits, temp, **limits):
            calls.append((logits, temp, limits))
            return 42, None
        class Engine:
            def generate_stream(self, prompt, top_p=0.0, top_k=0, min_p=0.0):
                for stage in ('first', 'ar', 'bonus'):
                    yield {'token': backend._logits_to_token(stage, 1.0), 'from_draft': False}
        backend.OptiqEngine = Engine
        backend._sample_with_dist = truncated
        backend._logits_to_token = lambda logits, temp: -1
        module.install_engine_sampling(backend)
        stream = Engine().generate_stream('test', top_p=.95, top_k=20)
        for stage in ('first', 'ar', 'bonus'):
            self.assertEqual(next(stream)['token'], 42)
            self.assertEqual(backend._logits_to_token('outside', 1.0), -1)
            self.assertEqual(calls[-1], (stage, 1.0,
                {'top_p': .95, 'top_k': 20, 'min_p': 0.0}))
        with self.assertRaises(StopIteration):
            next(stream)
        self.assertEqual(backend._logits_to_token('after', 1.0), -1)
        defaults = Engine().generate_stream('test')
        next(defaults)
        defaults.close()
        self.assertEqual(backend._logits_to_token('closed', 1.0), -1)
        self.assertEqual(calls[-1][2], {'top_p': 0.0, 'top_k': 0, 'min_p': 0.0})

    def test_q4_http_sampler_bridge(self):
        spec = importlib.util.spec_from_file_location('q4bridge', ROOT / 'scripts/benchmark/q4_optiq_server.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        class RG:
            def _tokenize(self, tokenizer, request, args):
                return [1, 2, 3], None, None, None
            def _serve_single(self, request):
                self._tokenize(None, None, request[2])
                return dict(module.REQUEST_SAMPLING.get())
        module.install_server_sampling(SimpleNamespace(ResponseGenerator=RG))
        args = SimpleNamespace(sampling=SimpleNamespace(temperature=1.0, top_p=.95, top_k=20, min_p=0.0))
        self.assertEqual(RG()._serve_single((None, None, args)),
                         {'temp': 1.0, 'top_p': .95, 'top_k': 20, 'min_p': 0.0})
        self.assertIsNone(module.REQUEST_SAMPLING.get())
        self.assertIsNone(module.REQUEST_CACHE.get())

    def test_q4_vision_embedding_prefill_chunks(self):
        import numpy as np
        spec = importlib.util.spec_from_file_location('q4vision', ROOT / 'scripts/benchmark/q4_optiq_server.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sizes = []
        class Engine:
            def _forward(self, ids, cache, *, input_embeddings=None, per_layer_inputs=None):
                sizes.append(ids.shape[1])
                cache.extend(input_embeddings[0, :, 0].tolist())
                return ids, input_embeddings
        module.install_vision_prefill(Engine, lambda x: None)
        cache = []
        ids = np.arange(600)[None, :]
        merged = ids[:, :, None]
        hidden, logits = Engine()._forward(ids, cache, input_embeddings=merged)
        self.assertEqual(sizes, [256, 256, 88])
        self.assertEqual(cache, list(range(600)))
        self.assertEqual(hidden.shape[1], 88)
        with self.assertRaises(ValueError):
            Engine()._forward(ids, [], input_embeddings=merged, per_layer_inputs=merged)


if __name__ == '__main__':
    unittest.main()
