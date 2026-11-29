"""Long-KV Qwen attention via MLX short-query kernels for FP16 and BF16.

No context truncation, KV mutation, precision conversion, or vision-tower patch.
Runtime workaround, not an upstream recommended performance configuration.
"""
import logging


def make_attention(original, threshold=61440, query_step=4):
    import mlx.core as mx
    if threshold < 1 or not 1 <= query_step <= 8:
        raise ValueError('invalid attention slicing settings')

    def attention(queries, keys, values, cache, scale, mask, sinks=None):
        if (not isinstance(keys, mx.array) or not isinstance(values, mx.array)
                or hasattr(cache, 'bits') or 'TurboQuant' in type(cache).__name__
                or keys.shape[-2] < threshold or queries.shape[-2] <= 1
                or isinstance(mask, str) and mask != 'causal'):
            return original(queries, keys, values, cache=cache, scale=scale, mask=mask, sinks=sinks)
        q_length, k_length = queries.shape[-2], keys.shape[-2]
        if k_length < q_length:
            raise ValueError('long KV attention requires K >= Q')
        # On M5 Pro, MLX 0.32.2's float32 prefill and vector kernels differ
        # by ~2e-3 on the same inputs. Keep native prefill semantics for
        # float32, including mixed dtypes that MLX promotes to float32.
        if mx.result_type(queries, keys, values) == mx.float32:
            return original(queries, keys, values, cache=cache, scale=scale, mask=mask, sinks=sinks)
        group = queries.shape[-3] // keys.shape[-3]
        step = min(query_step, max(1, 32 // group))
        causal = isinstance(mask, str) and mask == 'causal'
        prefix = k_length - q_length
        outputs = []
        logging.info('Long-KV vector attention: q=%d k=%d query_step=%d causal=%s', q_length, k_length, step, causal)
        for start in range(0, q_length, step):
            end = min(start + step, q_length)
            key_end = prefix + end if causal else k_length
            part_mask = mask
            if isinstance(mask, mx.array):
                if mask.ndim >= 2 and mask.shape[-2] != 1:
                    part_mask = part_mask[..., start:end, :]
                part_mask = part_mask[..., :key_end]
            out = original(queries[..., start:end, :], keys[..., :key_end, :],
                           values[..., :key_end, :], cache=cache, scale=scale,
                           mask=part_mask, sinks=sinks)
            # Complete one small kernel graph at a time, outside any primitive.
            mx.eval(out)
            outputs.append(out)
        return mx.concatenate(outputs, axis=-2)
    return attention


def install():
    from importlib.metadata import version
    if version('mlx') != '0.32.2' or version('mlx-vlm') != '0.6.8':
        raise RuntimeError('long-KV workaround requires reviewed MLX/VLM versions')
    from mlx_vlm.models.qwen3_5 import language
    language.scaled_dot_product_attention = make_attention(language.scaled_dot_product_attention)
    logging.warning('Long-KV vector attention workaround enabled: threshold=61440 query_step<=4; full context preserved')


def install_text():
    from importlib.metadata import version
    if version('mlx') != '0.32.2' or version('mlx-lm') != '0.31.3':
        raise RuntimeError('text long-KV workaround requires reviewed MLX/LM versions')
    from mlx_lm.models import qwen3_5, qwen3_next
    if qwen3_5.Attention is not qwen3_next.Qwen3NextAttention:
        raise RuntimeError('unexpected Qwen text attention owner')
    # qwen3_5 imports its Attention class; the SDPA global used by __call__
    # belongs to qwen3_next, not the module that constructs the decoder.
    qwen3_next.scaled_dot_product_attention = make_attention(qwen3_next.scaled_dot_product_attention)
    logging.warning('Text long-KV vector attention enabled: threshold=61440 query_step<=4; full context preserved')
