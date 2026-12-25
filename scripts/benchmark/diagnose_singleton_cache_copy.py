#!/usr/bin/env python3
"""Cache-only diagnostic; no model loading or formal generation."""
import json
import sys
import time
from pathlib import Path
import mlx.core as mx
from mlx_vlm.models.cache import KVCache, BatchKVCache

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

try:
    from scripts.benchmark.benchmark_io import atomic_write_json
except ImportError:
    from benchmark_io import atomic_write_json


def measure(length, batched, steps=16):
    base = KVCache()
    base.keys = mx.zeros((1, 4, length, 256), dtype=mx.bfloat16)
    base.values = mx.zeros_like(base.keys)
    base.offset = length
    mx.eval(base.state)
    cache = BatchKVCache.merge([base]) if batched else base
    mx.eval(cache.state)
    del base
    token = mx.ones((1, 4, 1, 256), dtype=mx.bfloat16)
    mx.eval(token)
    capacities = []
    started = time.perf_counter()
    for _ in range(steps):
        # Exact installed Qwen3_5Model singleton shortcut: extract, forward,
        # then class.merge([row_cache]) after every model invocation.
        row = cache.extract(0) if batched else cache
        row.update_and_fetch(token, token)
        cache = BatchKVCache.merge([row]) if batched else row
        mx.eval(cache.state)
        mx.clear_cache()  # both arms use the current runtime interval=1
        capacities.append(cache.keys.shape[2])
    elapsed = time.perf_counter() - started
    offset = cache._idx if batched else cache.offset
    correct = bool(mx.all(cache.keys[..., :length, :] == 0).item())
    correct &= bool(mx.all(cache.keys[..., length:offset, :] == 1).item())
    correct &= bool(mx.all(cache.values[..., :length, :] == 0).item())
    correct &= bool(mx.all(cache.values[..., length:offset, :] == 1).item())
    result = dict(length=length, path='singleton_extract_merge' if batched else 'plain_kv',
                  steps=steps, seconds=elapsed, milliseconds_per_step=elapsed*1000/steps,
                  capacities=capacities, final_offset=offset, correctness=correct)
    del cache, row, token
    mx.clear_cache()
    return result


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    out = root / 'runs' / args.run_id
    out.mkdir(exist_ok=False)
    results = [measure(length, batch) for length in (8192, 76000) for batch in (False, True)]
    report = dict(kind='cache_only_diagnostic_not_model_speed', model_weights_loaded=False,
                  dtype='bfloat16', shape_heads=4, head_dim=256, results=results)
    atomic_write_json(out / 'results.json', report)
    print(json.dumps(report, indent=2))
