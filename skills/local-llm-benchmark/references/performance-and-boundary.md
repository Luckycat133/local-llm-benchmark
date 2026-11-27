# Performance and capacity testing

## Three different context limits

Do not collapse these into one number:

1. **Allocation limit**: the runtime can reserve the configured context/KV memory.
2. **Real-input limit**: a cold prompt is fully processed and produces a first token.
3. **Usable limit**: TTFT, Swap, decode speed, and stability remain acceptable for the intended workload.

## Context sweep

Choose logarithmic points spanning short, normal, large, and near-boundary use. A practical starting shape is 1K, 8K, 32K, 64K, 128K, 192K, 256K, then hardware-specific larger points. Do not stop at a small range when the question is machine capacity.

At each point record:

- configured context and target prompt length;
- actual prompt tokens;
- prompt-eval duration and Prefill tok/s;
- TTFT;
- generated tokens, evaluation duration, and Decode tok/s;
- peak resident memory, compressed memory, Swap, and pressure;
- load duration and cache state;
- terminal status and output-integrity checks.

Use a meaningful fixed output length for the sweep so decode speed is observable. Near the input boundary, remove the output cap when the user wants proof that the model can continue working after processing the prompt.

## Real-input boundary by bisection

1. Start from a verified successful real-input point, not merely a configured context.
2. Fix the runtime context high enough for every candidate.
3. Generate deterministic filler and embed a canary plus multiple aggregation records.
4. Run each candidate cold without cross-request prefix reuse.
5. Require the first output line to contain the canary. The first chunk proves the input stage completed.
6. Continue generation without a token cap and record output-stage behavior separately.
7. When a candidate fails, inspect runtime logs and system state before choosing the next midpoint.
8. Bisect between the maximum proven success and minimum classified failure to the requested resolution.

Record both target and actual prompt tokens. A failure before tokenization completes may not have an actual token count.

## Timing formulas

For Ollama-style nanosecond fields:

```text
Prefill tok/s = prompt_eval_count / (prompt_eval_duration / 1e9)
Decode tok/s  = eval_count / (eval_duration / 1e9)
```

TTFT should come from the first streamed byte/token timestamp. `total_duration - eval_duration` is not a general substitute because it can include load, queueing, and other work.

## Sustained output

Use a prompt that supports long, non-repetitive continuation. Sample rolling Decode speed, memory, Swap, temperature/thermal pressure, and power over time. Save output-integrity signals such as unique-token or unique-character ratio, repeated-window detection, early stop reason, and terminal completion.

## Cold load and cache

Define what “cold” means:

- model process absent;
- model unloaded but filesystem cache warm;
- filesystem cache cold after reboot.

These produce different times. Report the one actually tested. For prompt-cache tests, use identical prefixes and compare first and second requests while confirming the runtime reports reused tokens or reduced prompt evaluation.

## Speculative decoding

Compare OFF and ON with identical prompts, output caps, seeds, batch/concurrency, and temperature. Capture drafter identity/quantization, acceptance rate, main/draft KV residency, CPU offload, Prefill, Decode, and output equality. A marketed maximum is a technical upper bound, not an expected gain on every device.

## SPEED-Bench v1.1 suite

- **Data preparation (`scripts/benchmark/prepare_speedbench.py`)**: Store resolved JSONL splits and `.hf_cache` under repo-local `data/speed-bench/` (gitignored), preserving `~/.cache/huggingface/token` via `HF_TOKEN_PATH` when present without writing caches globally. Skip unauthenticated gated sources (such as `cais/hle`), record skipped IDs in `meta.json`, and backfill per-category quotas from remaining public sources.
- **Unified backends (`scripts/benchmark/speedbench.py`)**:
  - Ollama (`/api/chat`): poll `~/.ollama/logs/server.log` over a short retry window (`log_wait_seconds`) after `done=true` to avoid losing `speculative decode stats` due to buffered log flushes.
  - `llama-server` / `mlx_vlm.server` (`/v1/chat/completions`): pass `stream_options.include_usage=true`, merge non-null `timings` keys across chunks so `StreamingTimings` does not clobber `GenerationTimings`, and record `timing_source` when falling back to `predicted_per_second` or stream timestamps.
- **4-arm OFF/ON pairing (`scripts/benchmark/ollama_dflash_pair.py --dataset speedbench`)**: Pass `--server-pid` whenever verifying `llama-server` arms so preflight records process `--spec-type` verification in `raw/{arm}.preflight.json`.
