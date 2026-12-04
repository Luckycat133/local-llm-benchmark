import sys
import unittest
from scripts.benchmark.bonsai_prompt_alias import normalize_config, preserve_image_message, positioned_image_messages


class PromptAliasTests(unittest.TestCase):
    def test_image_stays_in_original_message_after_append(self):
        try:
            from mlx_vlm import prompt_utils
        except ModuleNotFoundError:
            if sys.platform == 'darwin':
                raise
            self.skipTest('mlx_vlm requires Apple Silicon / macOS')
        source = [{'type': 'image_url', 'image_url': {'url': 'fixture'}}, {'type': 'text', 'text': 'Inspect'}]
        content = preserve_image_message(source, prompt_utils.extract_text_from_content)
        history = [{'role': 'user', 'content': content}, {'role': 'assistant', 'content': 'Red'},
                   {'role': 'user', 'content': 'Look again'}]
        messages = positioned_image_messages(history, {'model_type': 'qwen3_5'}, prompt_utils)
        self.assertTrue(any(p.get('type') == 'image' for p in messages[0]['content']))
        self.assertFalse(any(p.get('type') == 'image' for p in messages[-1]['content']))
        self.assertEqual(source[0]['type'], 'image_url')
    def test_runtime_config_object_and_real_image_formatter(self):
        from types import SimpleNamespace
        try:
            from mlx_vlm.prompt_utils import apply_chat_template
        except ModuleNotFoundError:
            if sys.platform == 'darwin':
                raise
            self.skipTest('mlx_vlm requires Apple Silicon / macOS')
        config = SimpleNamespace(model_type='prism_hadamard_qwen35')
        messages = apply_chat_template(None, normalize_config(config),
            [{'role': 'user', 'content': 'Inspect image.'}], num_images=1, return_messages=True)
        self.assertTrue(any(part.get('type') == 'image' for part in messages[0]['content']))
        self.assertEqual(config.model_type, 'prism_hadamard_qwen35')
    def test_normalization_preserves_source(self):
        original = {'model_type': 'prism_hadamard_qwen35', 'base_model_type': 'qwen3_5', 'image_token_id': 248056}
        actual = normalize_config(original)
        self.assertEqual(actual['model_type'], 'qwen3_5')
        self.assertEqual(actual['image_token_id'], 248056)
        self.assertEqual(original['model_type'], 'prism_hadamard_qwen35')

    def test_other_models_unchanged(self):
        config = {'model_type': 'qwen3_5'}
        self.assertIs(normalize_config(config), config)
