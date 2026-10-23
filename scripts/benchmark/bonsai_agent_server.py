#!/usr/bin/env python3
"""MLX-VLM server entry: generation may consume the native remaining window.

The historical filename is preserved for existing runs. The wrapper does not
replace the runtime's model-specific loader and can serve ordinary Qwen packs.
"""
import logging
import os
from dataclasses import replace


CONTEXT_TOKENS = 262144


def remaining_output(prompt_tokens, requested_tokens):
    if prompt_tokens >= CONTEXT_TOKENS:
        raise ValueError('Prompt fills model native context window')
    return min(requested_tokens, CONTEXT_TOKENS - prompt_tokens)


def main():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    from bonsai_prompt_alias import install as install_prompt_alias
    install_prompt_alias()
    logging.warning('Bonsai prompt-only base-model alias enabled; weight identity unchanged')
    from contextlib import nullcontext
    from mlx_vlm.server import generation, main as serve
    from mlx_vlm.generate import ar as ar_runtime
    logging.info('MLX-VLM batch cache eval interval=%d (evaluate committed cache state and clear temporary cache)',
                 ar_runtime._get_batch_cache_eval_interval())
    if os.environ.get('LONG_KV_VECTOR_ATTENTION') == '1':
        from long_kv_vector_attention import install as install_attention
        install_attention()
    if os.environ.get('APC_TEXT_EMBED_HASH_FIX') == '1':
        from importlib.metadata import version
        if version('mlx-vlm') != '0.6.8':
            raise RuntimeError('APC workaround requires reviewed mlx-vlm 0.6.8; re-audit after runtime changes')
        from mlx_vlm.generate import ar
        from text_apc_hash_fix import install
        install(generation, ar)
        logging.warning('APC internal unmasked text embedding hash workaround enabled; media/external embeddings unchanged')

    if os.environ.get('APC_IMAGE_EMBED_HASH_FIX') == '1':
        from mlx_vlm.generate import ar
        from image_apc_hash_fix import install as install_image_apc
        install_image_apc(generation, ar)
        logging.warning('Opt-in image APC fix enabled; image/model/tenant identity retained; no video/audio workaround')

    original = generation.ResponseGenerator.generate

    def generate(self, prompt, images=None, audio=None, args=None, videos=None):
        self.wait_until_ready()
        args = args or generation.GenerationArguments(max_tokens=CONTEXT_TOKENS)
        lock = getattr(self, '_tokenizer_lock', None)
        with lock if lock is not None else nullcontext():
            inputs = self._preprocess_request(prompt, images, audio, videos)
        prompt_tokens = generation._count_prompt_tokens(inputs)
        allowed = remaining_output(prompt_tokens, args.max_tokens)
        logging.info('Bonsai context envelope: prompt=%d requested_output=%d allowed_output=%d thinking_budget=%s',
                     prompt_tokens, args.max_tokens, allowed, args.thinking_budget)
        args = replace(args, max_tokens=allowed)
        logging.info('Bonsai effective generation arguments: %s', args)
        return original(self, prompt, images=images, audio=audio, args=args, videos=videos)

    generation.ResponseGenerator.generate = generate
    serve()


if __name__ == '__main__':
    main()
