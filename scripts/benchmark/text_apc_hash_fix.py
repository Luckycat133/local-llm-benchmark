"""Limit a MLX-VLM 0.6.8 APC workaround to internal, unmasked text embeds."""
import logging
MARKER = '_apc_internal_text_embeddings'
MEDIA_KEYS = ('pixel_values', 'pixel_values_videos', 'input_features', 'audio_features',
              'image_grid_thw', 'video_grid_thw', 'inputs_embeds')


def ordinary_mask(mask):
    if mask is None:
        return True
    values = mask.tolist() if hasattr(mask, 'tolist') else mask
    def ones(value):
        return all(ones(item) for item in value) if isinstance(value, (list, tuple)) else value == 1
    return isinstance(values, (list, tuple)) and ones(values)


def internal_unmasked_text(raw_inputs, images):
    return (images is None and raw_inputs.get('input_ids') is not None
            and ordinary_mask(raw_inputs.get('attention_mask'))
            and all(raw_inputs.get(key) is None for key in MEDIA_KEYS))


def hash_arguments(prompt_kwargs):
    copied = dict(prompt_kwargs or {})
    internal = copied.pop(MARKER, False)
    if internal:
        copied.pop('inputs_embeds', None)
        if ordinary_mask(copied.get('attention_mask')):
            copied.pop('attention_mask', None)
    return copied


def install(generation, ar):
    embed = generation.ResponseGenerator._gpu_embed
    salt = ar.BatchGenerator._apc_extra_hash
    ar.APC_PRIVATE_PROMPT_KEYS = (*ar.APC_PRIVATE_PROMPT_KEYS, MARKER)
    ar.BatchGenerator._APC_PRIVATE_KEYS = ar.APC_PRIVATE_PROMPT_KEYS

    def gpu_embed(self, raw_inputs, images=None):
        ids, kwargs = embed(self, raw_inputs, images=images)
        # Only server-generated embeddings with no mask or media are token-
        # determined. External embeddings and all multimodal paths retain salt.
        config = getattr(self.model, 'config', None)
        model_type = config.get('model_type') if isinstance(config, dict) else getattr(config, 'model_type', None)
        if (model_type in ('qwen3_5', 'prism_hadamard_qwen35')
                and internal_unmasked_text(raw_inputs, images) and ordinary_mask(kwargs.get('attention_mask'))):
            kwargs[MARKER] = True
            logging.info('APC hash fix: internal pure-text embedding salt omitted; token prefix and model/tenant identity retained')
        return ids, kwargs

    def extra_hash(self, kwargs):
        return salt(self, hash_arguments(kwargs))

    generation.ResponseGenerator._gpu_embed = gpu_embed
    ar.BatchGenerator._apc_extra_hash = extra_hash
