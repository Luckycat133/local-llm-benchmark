# Speculative decoding research

Speculative decoding adds a smaller drafter that proposes tokens and a main model that verifies several proposals in one pass. The speedup depends on more than acceptance rate.

## Extract from every report

- main and draft model release/quantization;
- runtime/backend build and feature implementation;
- proposal length and acceptance rate;
- where main weights, drafter weights, and both KV caches reside;
- CPU offload or slower-tier memory traffic;
- OFF and ON Prefill, Decode, and output equality;
- context, output, batch, and concurrency;
- OOM or workspace-memory behavior.

## Interpretation

The ideal case keeps the main model, drafter, and KV working sets in the fast accelerator memory and has kernels optimized for the hardware. A system may have enough aggregate RAM to store every file while still failing accelerator allocation or losing the gain to cross-tier transfers.

High acceptance with little speedup usually points to verification overhead, memory movement, insufficient batching, or a slow drafter path. A Decode improvement can coexist with worse Prefill or TTFT, so report all three.

For server reports, separate single-request latency from aggregate throughput under concurrency. Speculative decoding may help one and not the other.

## Local reproduction

Use the exact same prompt, seed, output length, context, and main model for OFF and ON. Run at least one warm paired repeat, verify output equivalence where deterministic, and capture backend placement. If ON requires CPU fallback, treat that as part of the configuration rather than hiding it.
