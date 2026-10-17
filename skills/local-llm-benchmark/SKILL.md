---
name: local-llm-benchmark
description: Design and execute reproducible local LLM engineering benchmarks covering load time, prefill, decode, TTFT, context capacity, memory, power, sustained output, and coding Agent behavior. Use for practical device or runtime evaluation; not for reproducing broad academic knowledge leaderboards.
---

# Local LLM Benchmark

Answer what a specific model build can actually do on a specific machine and runtime.

## Capture enough evidence to resume and verify

Record the exact model source/release, quantization, runtime/backend version, model digest, hardware, memory, operating system, context setting, prompt/output settings, cache state, and test time. Refuse to merge results from different model digests unless the comparison explicitly requires that change.

Before any expensive run:

- confirm no other model or Agent job is active;
- run a small sanity request and capture runtime metrics;
- snapshot free disk, RAM pressure, Swap, and loaded models;
- create a unique run directory with an immutable config snapshot;
- make the event log append-only and resume-safe.

Keep this operational evidence in the run directory. Do not turn routine setup
details into user-facing disclaimers.

One request being accepted by an API is not evidence that it completed. Require observable milestones such as model loaded, prompt processed, first token, terminal response, and independent score.

## Model-specific preflight

Before a new model/runtime comparison, verify its current official configuration and record the selected values: exact weights/revision and quantization, sampling, prompt/chat template, context/RoPE, Prefill chunking, concurrency, prefix/KV cache, MTP/speculative mode, tool parser and vision/audio capability where relevant. Use the approved test matrix; unsupported and untested features must remain distinct. A flag being enabled is not proof that the feature is effective.

For an anomalous cached continuation, use `skills/mlx-cache-diagnostics/SKILL.md` from the project root. Diagnose the failing point before restarting a whole matrix. Keep retries bounded, retain failed attempts and reconcile unknown request outcomes before resubmitting. Do not restore user-cancelled dimensions during recovery.

## Choose only the relevant test modules

- Load behavior: cold process/model load and warm reload.
- Performance sweep: Prefill, TTFT, Decode, RAM, Swap, and power across realistic context depths.
- Real-input boundary: cold deterministic prompts, actual token counts, first-token proof, unlimited output, then bisection between known success and known failure.
- Sustained generation: long output with speed decay, repetition, thermal behavior, and memory growth.
- Retrieval/aggregation: multiple needles distributed through the context; do not rely on a single easy needle.
- Agent engineering: isolated repositories, fixed prompts/tools, independent tests, and full tool/process logs.
- Product tasks: finished artifacts, independent functional checks, desktop/mobile screenshots, and visual review.
- Acceleration features: paired OFF/ON tests on the same prompt, output, backend, and residency plan.

Do not run every module just because it exists. Match the matrix to the user's decision and available machine time.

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

- For speed sweeps, real-input bisection, sustained output, and speculative decoding, read [references/performance-and-boundary.md](references/performance-and-boundary.md).
- For coding Agent and frontend/product tasks, read [references/agent-and-product-evals.md](references/agent-and-product-evals.md).
- For run states, recovery, and failure classification, read [references/execution-state.md](references/execution-state.md).
- Use [scripts/summarize_ollama_metrics.py](scripts/summarize_ollama_metrics.py) to extract canonical timing metrics from an Ollama JSON or streaming JSONL response.

## Handoff

Report the strongest completed evidence first: device/runtime/model identity, completed points, actual prompt/output tokens, Prefill/Decode/TTFT, memory/Swap/power, independent pass rate, and unresolved runs. Keep diagnostics, interrupted attempts, and completed formal results visibly separate.

Lead user-facing updates, reports, decks, and video material with results. Do not
label a run "contaminated" or add comparability caveats merely because ordinary
background applications, small environmental variation, or an accepted test
condition existed. Preserve automatic telemetry internally. Mention an
environmental condition only when it demonstrably caused a failure or anomalous
result, the user asks about it, or it still blocks the next action. Once the user
accepts a condition and asks to proceed, do not keep restating it.
