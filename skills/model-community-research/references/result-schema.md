# Community result schema

Capture these fields before placing a public result in a comparison table:

```text
source_url
published_at / accessed_at
source_tier
model_family
model_release_or_revision
quantization_and_format
runtime_backend_and_build
acceleration_features
hardware_and_memory
CPU_or_host_memory_offload
context_tokens_actual_or_target
output_tokens
batch_and_concurrency
prompt_or_task
cache_state
metric_name
metric_value_and_unit
run_count_or_summary_statistic
raw_logs_or_repository
notes
```

## Comparison gates

Before directly comparing two values, match or prominently disclose:

- same model release and quantization class;
- same metric, such as single-stream Decode tok/s;
- similar context and output length;
- same batching/concurrency interpretation;
- equivalent cache state;
- acceleration ON/OFF and drafter details;
- runtime/backend family.

When these do not match, use sections such as “Mac unified-memory reports,” “single-GPU CUDA,” and “multi-GPU aggregate serving” instead of one sorted leaderboard.

## Useful derived fields

- speedup only from an internally paired baseline;
- memory headroom = physical/VRAM capacity minus reported working set;
- tokens per joule only when power scope and integration method are known;
- practical status such as interactive, batch-only, or allocation-only based on TTFT and successful output.

Do not derive missing fields from hardware specifications alone.
