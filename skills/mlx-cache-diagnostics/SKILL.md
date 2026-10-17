---
name: mlx-cache-diagnostics
description: Diagnose MLX or Bonsai cached-continuation slowdowns, KV allocation/copy behavior, and prefix-cache correctness in this benchmark project. Use for cache regressions and resume readiness, not routine model benchmarking.
---

# MLX cache diagnostics

Read the target run's current `state.json`, immutable configuration, and relevant logs. Follow `AGENTS.md` and `skills/local-llm-benchmark/SKILL.md` for run identity and measurement. Diagnose with a separate run-id; an old pause or recovery note is not current runtime state.

## Locate the actual path

- Inspect installed runtime versions and the source actually imported by the configured interpreter. Follow cache creation, extraction, merge, update and eviction calls in that version. Package names alone do not establish which implementation ran.
- Compare cold prefill, prefix-cache hit, and generation continuing from a cached conversation. A fast cold response cannot validate the continuation path.
- Record allocated capacity, logical offset, bytes copied/reallocated per token, peak memory, and runtime evaluation boundaries. MLX lazy execution requires matching synchronization in both comparison arms; otherwise host timing can be misleading.
- Keep model/quantization, input, output budget, context, concurrency, cache switches and sampling fixed between comparisons. Test APC and MTP only when included in the approved matrix; do not remove cache or change algorithms merely to make a result faster.

## Minimal reproduction before formal rerun

`scripts/benchmark/diagnose_singleton_cache_copy.py` is a cache-only reproduction using synthetic tensors; it does not load model weights. Read it and check compatibility with the installed cache API before use. It requires `--run-id` and creates a fresh directory. Its timings are cache-operation timings, never model tokens/s.

After a targeted repair, check prefix preservation, offsets, new-token values, independent sequences, and the relevant cache-hit/miss/invalidation behavior. Use project runtime sanity scripts only after inspecting their arguments and side effects; some start servers or issue real inference requests.

Validate an actual cached conversation continuation with the intended runtime and model before declaring recovery. Then resume only the user-authorized original matrix under its original run identity and resume protocol. Preserve the failed attempt and diagnostic evidence. A cache microbenchmark pass alone leaves formal rerun readiness unverified.

Report the measured cause, changed code/version, correctness evidence, continuation throughput and remaining formal points. Keep diagnostic and formal results separate in data and charts.
