import unittest
from types import SimpleNamespace
from scripts.benchmark.text_apc_hash_fix import MARKER, internal_unmasked_text, hash_arguments, install


class TextHashTests(unittest.TestCase):
    def test_only_known_internal_unmasked_text(self):
        self.assertTrue(internal_unmasked_text({'input_ids': [1, 2]}, None))
        self.assertTrue(internal_unmasked_text({'input_ids': [1, 2], 'attention_mask': [[1, 1]]}, None))
        self.assertFalse(internal_unmasked_text({'input_ids': [1, 2], 'attention_mask': [[1, 0]]}, None))
        for key in ('pixel_values', 'inputs_embeds', 'input_features', 'video_grid_thw'):
            self.assertFalse(internal_unmasked_text({'input_ids': [1], key: object()}, None))
        self.assertFalse(internal_unmasked_text({'input_ids': [1]}, ['image']))

    def test_forward_untouched_and_semantic_inputs_preserved(self):
        tensor = object()
        kwargs = {'inputs_embeds': tensor, MARKER: True, '_apc_tenant': 'tenant'}
        clean = hash_arguments(kwargs)
        self.assertNotIn('inputs_embeds', clean)
        self.assertIs(kwargs['inputs_embeds'], tensor)
        self.assertEqual(clean['_apc_tenant'], 'tenant')
        self.assertIs(hash_arguments({'inputs_embeds': tensor})['inputs_embeds'], tensor)

    def test_wrapper_marks_only_internal_text_and_strips_private_forward_key(self):
        class Generator:
            model = SimpleNamespace(config={'model_type': 'qwen3_5'})
            def _gpu_embed(self, raw_inputs, images=None):
                return raw_inputs['input_ids'], {'inputs_embeds': object()}
        class Batch:
            def _apc_extra_hash(self, kwargs):
                return kwargs
        ar = SimpleNamespace(APC_PRIVATE_PROMPT_KEYS=('_apc_tenant',), BatchGenerator=Batch)
        install(SimpleNamespace(ResponseGenerator=Generator), ar)
        _, text = Generator()._gpu_embed({'input_ids': [1], 'attention_mask': [[1]]})
        self.assertTrue(text[MARKER])
        self.assertNotIn('inputs_embeds', Batch()._apc_extra_hash(text))
        self.assertIn(MARKER, ar.APC_PRIVATE_PROMPT_KEYS)
        _, image = Generator()._gpu_embed({'input_ids': [1], 'pixel_values': object()})
        self.assertNotIn(MARKER, image)
        self.assertIn('inputs_embeds', Batch()._apc_extra_hash(image))
