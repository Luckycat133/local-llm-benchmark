"""Prepared opt-in image APC salt fix; requires model runtime validation.

Keep image-content/model/tenant hashes. Only discard full internal embedding
salt when original Qwen preprocessing has supplied a separate image identity.
Not enabled in the running Agent, and not applicable to video/audio/external embeds.
"""
from text_apc_hash_fix import ordinary_mask
import logging
import hashlib

MARKER = '_apc_internal_image_embeddings'


def image_tensor_identity(raw):
    """Hash all transformed pixels and grid geometry, not PIL repr/URL identity."""
    import numpy as np
    digest = hashlib.sha256()
    for key in ('pixel_values', 'image_grid_thw'):
        value = raw.get(key)
        if value is None:
            raise ValueError('image tensor identity requires pixels and grid')
        array = np.asarray(value)
        digest.update(key.encode())
        digest.update(str(array.dtype).encode())
        digest.update(str(array.shape).encode())
        digest.update(array.tobytes())
    return int.from_bytes(digest.digest()[:8], 'little', signed=True)


def eligible(raw, kwargs, images):
    return (images is not None and raw.get('input_ids') is not None
            and raw.get('pixel_values') is not None and raw.get('image_grid_thw') is not None
            and raw.get('inputs_embeds') is None
            and all(raw.get(key) is None for key in ('pixel_values_videos', 'video_grid_thw', 'input_features', 'audio_features'))
            and bool(kwargs.get('_apc_image_hash'))
            and ordinary_mask(raw.get('attention_mask')) and ordinary_mask(kwargs.get('attention_mask')))


def hash_arguments(kwargs):
    result = dict(kwargs or {})
    internal = result.pop(MARKER, False)
    if internal and result.get('_apc_image_hash'):
        result.pop('inputs_embeds', None)
        if ordinary_mask(result.get('attention_mask')):
            result.pop('attention_mask', None)
    return result


def install(generation, ar):
    from importlib.metadata import version
    if version('mlx-vlm') != '0.6.8':
        raise RuntimeError('image APC workaround requires reviewed runtime version')
    embed, salt = generation.ResponseGenerator._gpu_embed, ar.BatchGenerator._apc_extra_hash
    ar.APC_PRIVATE_PROMPT_KEYS = (*ar.APC_PRIVATE_PROMPT_KEYS, MARKER)
    ar.BatchGenerator._APC_PRIVATE_KEYS = ar.APC_PRIVATE_PROMPT_KEYS
    def gpu_embed(self, raw_inputs, images=None):
        ids, kwargs = embed(self, raw_inputs, images=images)
        config = self.model.config
        model_type = config.get('model_type') if isinstance(config, dict) else getattr(config, 'model_type', None)
        if model_type in ('qwen3_5', 'prism_hadamard_qwen35') and eligible(raw_inputs, kwargs, images):
            kwargs['_apc_image_hash'] = image_tensor_identity(raw_inputs)
            kwargs[MARKER] = True
            logging.info('APC image hash fix: internal embedding salt omitted; independent image identity retained')
        return ids, kwargs
    def extra_hash(self, kwargs):
        result = salt(self, hash_arguments(kwargs))
        if kwargs and kwargs.get(MARKER):
            logging.info('APC image identity: image_hash=%s semantic_hash=%s', kwargs.get('_apc_image_hash'), result)
        return result
    generation.ResponseGenerator._gpu_embed = gpu_embed
    ar.BatchGenerator._apc_extra_hash = extra_hash
