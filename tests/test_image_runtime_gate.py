import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from scripts.benchmark.runtime_guardrails import validate_image_runtime_gate


class GateTests(unittest.TestCase):
    def test_complete_evidence_and_patch_identity_required(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = {'command': ['server', '--model', '/fixture/model'], 'verify_image_cache': True,
                      'deep_image': True, 'skip_deep': False, 'verify_cold_image_append': True}
            for key, filename in [('image_patch_sha256', 'image_apc_hash_fix.py'),
                                  ('prompt_patch_sha256', 'bonsai_prompt_alias.py'),
                                  ('attention_patch_sha256', 'long_kv_vector_attention.py')]:
                (root / filename).write_text('fixture')
                config[key] = hashlib.sha256(b'fixture').hexdigest()
            names = ('image-cache-cold', 'image-cache-append', 'image-cache-changed',
                     'image-cache-changed-append', 'agent-failure-depth', 'image-cache-append-cold')
            rows = [{'case': name, 'passed': True, 'answer': 'Red', 'usage': {'prompt_tokens': 86000,
                     'prompt_tokens_details': {'cached_tokens': 8121 if name.endswith('append') else 0}}} for name in names]
            (root / 'config.snapshot.json').write_text(json.dumps(config))
            (root / 'state.json').write_text(json.dumps({'status': 'complete', 'cases': rows}))
            (root / 'server-stopped.json').write_text(json.dumps({'stopped': True}))
            for name in ('image-cache-append', 'image-cache-append-cold'):
                (root / (name + '.request.json')).write_text(json.dumps({'fixture': 'same payload'}))
            self.assertTrue(validate_image_runtime_gate(root, '/fixture/model', root)['passed'])
            rows[2]['usage']['prompt_tokens_details']['cached_tokens'] = 8121
            (root / 'state.json').write_text(json.dumps({'status': 'complete', 'cases': rows}))
            with self.assertRaisesRegex(RuntimeError, 'changed image'):
                validate_image_runtime_gate(root, '/fixture/model', root)
            rows[2]['usage']['prompt_tokens_details']['cached_tokens'] = 0
            (root / 'state.json').write_text(json.dumps({'status': 'complete', 'cases': rows}))
            (root / 'bonsai_prompt_alias.py').write_text('changed')
            with self.assertRaisesRegex(RuntimeError, 'patch changed'):
                validate_image_runtime_gate(root, '/fixture/model', root)
