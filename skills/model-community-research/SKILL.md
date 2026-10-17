---
name: model-community-research
description: Research current model releases, local-inference runtimes, acceleration features, and community cross-hardware results using official sources plus source-graded public reports. Use when planning or contextualizing a model evaluation; not for generic AI news summaries.
---

# Model Community Research

Build a current, source-backed picture of what exists, what changed, and what public performance reports actually measured.

## Research sequence

1. Turn the request into concrete questions: exact release, supported runtimes, quantizations, context, acceleration feature, hardware results, or known failure modes.
2. Browse current sources. Start with the model author, model card, official documentation, release notes, runtime repository, and implementation pull requests/issues.
3. Expand to Hugging Face discussions, reproducible repositories, technical blogs, Reddit/forum reports, and videos only where they add deployment evidence.
4. For every result, extract the complete benchmark tuple described in [references/result-schema.md](references/result-schema.md).
5. Grade the source using [references/source-grading.md](references/source-grading.md).
6. Compare only compatible measurements. Group or annotate results when model revision, quantization, backend, context/output, batch, concurrency, or metric differs.
7. Record contradictions and missing information internally instead of resolving them by guesswork; surface only those that materially change the requested conclusion.
8. Save direct URLs, access dates, relevant screenshots, and a short note explaining exactly what each source supports.

## Rules that prevent misleading comparisons

- A model name without a dated release/revision is incomplete. Preview and final releases can share branding while behaving very differently.
- Single-stream Decode, aggregate server throughput, Prefill, TTFT, and end-to-end Agent completion are not interchangeable.
- “Up to 2×” is an implementation ceiling. It does not predict gains when the drafter, KV cache, or main model spills to CPU or a slower memory tier.
- A community result on Q4, MLX, CUDA, or a custom fork does not establish the same result for Q8, Metal, Ollama, or stock llama.cpp.
- Hardware memory only answers whether a working set may fit. Memory bandwidth, interconnect, kernels, batch/concurrency, and CPU offload often decide speed.
- Keep local measurements primary. Community results explain the wider landscape; they do not retroactively change local evidence.
- Do not rank rows that use incompatible workloads. A grouped reference table is often more honest and more useful than a leaderboard.

## Screenshots and translation

When a source must appear in a Chinese video or report, preserve the original site's identity, URL, and relevant UI. If a browser translation extension is available, translate the actual page and capture the relevant region at high resolution. Do not recreate a homemade Chinese card and present it as a translated community page.

Crop to the claim, keep enough surrounding context to identify the source, and retain an uncropped original separately.

## Resources

- Read [references/source-grading.md](references/source-grading.md) when deciding which claims can lead a report.
- Read [references/result-schema.md](references/result-schema.md) before building cross-hardware tables.
- Read [references/speculative-decoding.md](references/speculative-decoding.md) for MTP/DSpark/speculative-decoding research.

## Handoff

Deliver a research ledger with question, supported claim, source tier, exact URL, publication/access dates, extracted configuration, and whether a local reproduction exists. Include limitations only when they materially change the conclusion. Then provide a concise comparison table and the two or three community findings that materially change the evaluation plan.
