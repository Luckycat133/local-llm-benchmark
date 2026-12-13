---
name: local-llm-benchmark
description: Design and execute reproducible local LLM engineering benchmarks covering load time, prefill, decode, TTFT, context capacity, memory, power, sustained output, and coding Agent behavior. Use for practical device or runtime evaluation; not for reproducing broad academic knowledge leaderboards.
---

# Local LLM Benchmark

Answer what a specific model build can actually do on a specific machine and runtime.

## Run evidence
Record device, OS, memory, runtime, date, build, model revision/digest, quantization, context, prompt, output and cache state. Compare distinct digests only intentionally. Before expensive runs, check for competing jobs, exercise one small request, record disk, pressure, Swap and loaded models, and create a unique run directory with immutable config and append-only events. Track load, prompt processing, first token, terminal response and independent scoring. Keep routine diagnostics in the run.

## Model-specific preflight

Before a new model/runtime comparison, verify its current official configuration and record the selected values: exact weights/revision and quantization, sampling, prompt/chat template, context/RoPE, Prefill chunking, concurrency, prefix/KV cache, MTP/speculative mode, tool parser and vision/audio capability where relevant. Use the approved test matrix; unsupported and untested features must remain distinct. A flag being enabled is not proof that the feature is effective.

For an anomalous cached continuation, use `skills/mlx-cache-diagnostics/SKILL.md` from the project root. Diagnose the failing point before restarting a whole matrix. Keep retries bounded, retain failed attempts and reconcile unknown request outcomes before resubmitting. Do not restore user-cancelled dimensions during recovery.

## Select tests
Match scope to the decision and time budget. Test cold/warm loading, speed and power sweeps, real-input bisection, sustained output, multi-needle retrieval, isolated Agent tasks or finished product flows as applicable. Pair acceleration OFF/ON with identical prompt, output, backend and residency.

## Measurement rules

- Keep Prefill and Decode separate. Compute them from prompt/evaluation counts and durations, not wall-clock guesses.
- TTFT is the user-visible wait to the first output token or first streamed chunk.
- For context tests, record actual prompt tokens returned by the runtime; target length is only an input parameter.
- Label cold and warm cache states explicitly. A warm-prefix test should intentionally reuse a prefix; a boundary test should not accidentally share it.
- Distinguish model-context allocation, successful real-input processing, and practical interactive usability. They are different boundaries.
- Do not treat a client cancellation, external timeout, competing model, runner crash, or user interruption as an OOM without matching runtime/system evidence.
- Safety guards may stop a machine under sustained critical pressure, but that outcome is `safety_stop`, not model failure.
- Do not impose an arbitrary Agent timeout that changes whether a task can be solved. If a harness timeout interrupts the run, preserve it as a harness event and rerun under the intended conditions.

## Resources

- For pinned local clients, event-driven handoff, resumed requests and private office evidence, start with the [Qwen4 reproduction guide](../../docs/qwen4-reproduction.md).

- For speed sweeps, real-input bisection, sustained output, and speculative decoding, read [references/performance-and-boundary.md](references/performance-and-boundary.md).
- For coding Agent and frontend/product tasks, read [references/agent-and-product-evals.md](references/agent-and-product-evals.md).
- For run states, recovery, and failure classification, read [references/execution-state.md](references/execution-state.md).
- Use [scripts/summarize_ollama_metrics.py](scripts/summarize_ollama_metrics.py) to extract canonical timing metrics from an Ollama JSON or streaming JSONL response.

## Handoff
Lead with completed results. Report device/runtime/model, actual input and output tokens, Prefill, Decode, TTFT, RAM, Swap, power, independent pass rate and open runs. Separate diagnostics, interrupted attempts and formal results. Preserve telemetry internally. Explain environment differences only if requested, blocking, or demonstrably affecting outcomes. Do not repeat accepted conditions or label ordinary background activity as contamination.
