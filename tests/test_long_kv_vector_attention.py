import sys
import unittest
try:
    import mlx.core as mx
except ModuleNotFoundError:
    if sys.platform == 'darwin':
        raise
    raise unittest.SkipTest('mlx requires Apple Silicon / macOS') from None
from scripts.benchmark.long_kv_vector_attention import make_attention


def original(q, k, v, cache, scale, mask, sinks=None):
    return mx.fast.scaled_dot_product_attention(q, k, v, scale=scale, mask=mask, sinks=sinks)


class VectorAttentionTests(unittest.TestCase):
    def test_numerical_masks_dtypes_and_gqa(self):
        mx.random.seed(17)
        wrapper = make_attention(original, threshold=1, query_step=4)
        for dtype, tolerance in [(mx.float32, 0.0001), (mx.float16, .006), (mx.bfloat16, .04)]:
            for group in (1, 6):
                q = mx.random.normal((1, 2 * group, 17, 256)).astype(dtype)
                k = mx.random.normal((1, 2, 49, 256)).astype(dtype)
                v = mx.random.normal((1, 2, 49, 256)).astype(dtype)
                allowed = mx.arange(49)[None, :] <= mx.arange(32, 49)[:, None]
                masks = [None, 'causal', allowed, mx.where(allowed, 0., -float('inf')).astype(dtype),
                         mx.ones((1, 1, 1, 49), dtype=mx.bool_)]
                for mask in masks:
                    with self.subTest(dtype=dtype, group=group, mask=str(type(mask))):
                        expected = original(q, k, v, None, .0625, mask)
                        actual = wrapper(q, k, v, None, .0625, mask)
                        error = mx.max(mx.abs(expected.astype(mx.float32) - actual.astype(mx.float32))).item()
                        self.assertLess(error, tolerance)
                        self.assertEqual(actual.dtype, expected.dtype)
                        self.assertEqual(actual.shape, expected.shape)

    def test_short_context_keeps_original(self):
        calls = []
        def spy(*args, **kwargs):
            calls.append(args[0].shape[-2])
            return original(*args, **kwargs)
        q = mx.ones((1, 1, 4, 256))
        make_attention(spy)(q, q, q, None, .0625, None)
        self.assertEqual(calls, [4])


if __name__ == '__main__':
    unittest.main()
