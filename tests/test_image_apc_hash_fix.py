import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/benchmark'))
from image_apc_hash_fix import eligible, hash_arguments, image_tensor_identity, MARKER


class ImageSaltTests(unittest.TestCase):
    def test_tensor_identity_is_content_and_geometry_based(self):
        import numpy as np
        raw = {'pixel_values': np.array([1., 2.]), 'image_grid_thw': np.array([[1, 2, 2]])}
        same = {key: value.copy() for key, value in raw.items()}
        self.assertEqual(image_tensor_identity(raw), image_tensor_identity(same))
        self.assertNotEqual(image_tensor_identity(raw), image_tensor_identity({**same, 'pixel_values': np.array([1., 3.])}))
        self.assertNotEqual(image_tensor_identity(raw), image_tensor_identity({**same, 'image_grid_thw': np.array([[1, 1, 4]])}))
    def test_identity_preserved_when_internal_embeddings_change(self):
        a = {MARKER: True, '_apc_image_hash': 17, '_apc_tenant': 'fixture', 'inputs_embeds': [1, 2]}
        b = {**a, 'inputs_embeds': [1, 2, 3]}
        self.assertEqual(hash_arguments(a), hash_arguments(b))
        self.assertNotEqual(hash_arguments(a), hash_arguments({**b, '_apc_image_hash': 18}))
        self.assertEqual(hash_arguments(a)['_apc_tenant'], 'fixture')
        self.assertIn('inputs_embeds', a)

    def test_missing_identity_never_discards_embeddings(self):
        kwargs = {MARKER: True, 'inputs_embeds': [1]}
        self.assertIn('inputs_embeds', hash_arguments(kwargs))

    def test_external_video_mask_and_missing_grid_rejected(self):
        raw = {'input_ids': [1], 'pixel_values': [1], 'image_grid_thw': [1]}
        self.assertTrue(eligible(raw, {'_apc_image_hash': 17}, ['fixture']))
        for update in ({'inputs_embeds': [1]}, {'pixel_values_videos': [1]},
                       {'attention_mask': [0]}, {'image_grid_thw': None}):
            self.assertFalse(eligible({**raw, **update}, {'_apc_image_hash': 17}, ['fixture']))
