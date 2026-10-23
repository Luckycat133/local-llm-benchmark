# DeepSeek V4 Flash on M2 Ultra: Boundary Benchmark Design

Date: 2026-08-09

## 1. Objective

Build a simple, reproducible benchmark suite that measures the practical limits of the local `deepseek-v4-flash:q8` model on this Mac rather than only exercising conservative settings.

The suite must distinguish four different limits:

1. Maximum allocatable context (`num_ctx`).
2. Maximum context that can be populated with real prompt tokens.
3. Maximum useful continuous output.
4. Maximum practical combined input and output workload.

The benchmark is intended for an engineering-focused video. It should produce defensible evidence and repeatable commands without attempting publication-grade statistical depth.

## 2. Safety Boundary

The benchmark may deliberately increase memory pressure until it reaches a controlled practical failure. It must not intentionally continue until the entire Mac becomes unresponsive.

A boundary failure is reached when any of these conditions occurs:

- Ollama returns an allocation or out-of-memory error.
- The Ollama runner exits or the model disappears from `/api/ps`.
- The API connection is lost during allocation or inference.
- The context allocated by Ollama is smaller than the requested context.
- macOS memory pressure remains critical for 60 consecutive seconds.
- Swap growth leaves less than the greater of 30 GiB or ten percent of the benchmark volume free.

After a failure, the suite must persist the result before attempting recovery. It then waits for memory pressure to recover, checks Ollama health, and narrows the boundary between the largest success and smallest failure. It must never automatically reboot the Mac, kill unrelated processes, delete user data, or alter global Ollama settings.

## 3. Reproducible User Interface

The normal workflow should require only these commands:

```bash
python3 benchmark.py doctor
python3 benchmark.py run
python3 report.py
```

Individual phases and interrupted runs must be supported:

```bash
python3 benchmark.py run --phase allocation
python3 benchmark.py run --phase context --resume
python3 benchmark.py run --phase output --resume
python3 benchmark.py run --phase reasoning --resume
python3 benchmark.py run --phase stability --resume
```

Benchmark execution should use the Python standard library. Report generation may depend on pinned plotting packages listed in `requirements.txt`.

## 4. Project Structure

```text
deepseek-v4-benchmark/
├── benchmark.py
├── report.py
├── cases.json
├── requirements.txt
├── README.md
├── fixtures/
│   └── codebase/
├── legacy/
├── docs/superpowers/specs/
└── runs/<run-id>/
    ├── environment.json
    ├── results.jsonl
    ├── state.json
    ├── raw/
    ├── captures/
    ├── charts/
    ├── REPORT.md
    └── VIDEO_NOTES.md
```

The current `ctx_scan.py`, `resume_160k.py`, `ctx_scan.json`, and `environment.txt` are exploratory evidence. They will be preserved under `legacy/` and will not be merged into formal results.

## 5. Run Identity and Data Integrity

Each run receives a timestamped run ID. `environment.json` records:

- Hardware, memory, macOS, and available disk.
- Ollama version and API version.
- Model name, digest, architecture, parameter count, quantization, model size, and model metadata context.
- Requested and allocated context.
- GPU offload and runtime model size.
- Temperature, seed, thinking mode, output limit, timeouts, and safety thresholds.
- Accessible Flash Attention and KV-cache configuration; unavailable values are explicitly recorded as unknown.

Resume is permitted only when the model digest and benchmark configuration hash match. A mismatch must stop with an actionable message instead of mixing incompatible measurements.

`results.jsonl` is append-only. Every case writes a start record and a terminal success, failure, skipped, or interrupted record. Large prompts and complete responses are stored as compressed raw artifacts with SHA-256 hashes referenced from the result record.

`state.json` is written atomically and tracks the next pending case. A process exception must be recorded before the program exits whenever the filesystem remains writable.

## 6. Phase A: Doctor and Baseline

The doctor performs read-only validation of Ollama connectivity, the selected model, model metadata, disk headroom, swap, and current memory pressure. It warns if other model workloads are active.

The baseline uses a small prompt and fixed output caps of 1K, 4K, and 8K tokens. It records cold and warm load duration, time to first token, prefill throughput, decode throughput, total wall time, actual output tokens, termination reason, and resource samples. The 1K case is repeated three times to characterize normal short-context variation.

Generation options are always explicit. Filler generation seed and model sampling seed are separate recorded values. Thinking is disabled for raw throughput tests and explicitly enabled or disabled for quality tests.

## 7. Phase B: KV-Cache Allocation Boundary

Allocation is tested with a tiny prompt before expensive full-context prompts. Candidate `num_ctx` values are:

```text
256K, 320K, 384K, 448K, 512K, 640K, 768K, 896K, 1024K
```

The sweep stops after the first controlled failure. It then searches between the largest success and smallest failure with 32K-token steps and finally 8,192-token resolution.

Every candidate verifies that `/api/ps` reports the requested context, records load duration, model memory, GPU offload, swap, disk availability, and process health. Allocation success is reported separately from usable prompt success.

## 8. Phase C: Actual Input and Retrieval Boundary

Candidate actual prompt targets are:

```text
8K, 32K, 64K, 128K, 192K, 256K, 320K, 384K,
512K, 640K, 768K, 896K, and near 1M when allocation permits
```

The list is dynamically truncated by the allocation boundary. The suite reserves at least 16K tokens or five percent of the allocated context, whichever is larger, for the query and response.

Because Ollama does not expose a standalone tokenizer endpoint, the suite first calibrates characters per token on a small deterministic sample. It generates each larger filler from that calibration and treats `prompt_eval_count` as the authoritative measured length. Formal reports use actual token counts and never imply that a requested target was exactly achieved.

Each prompt contains target facts at 0.5%, 5%, 25%, 50%, 75%, 95%, and 99.5% of the document, along with similar distractors, conflicting facts, a negative lookup, and a two-hop relationship. Scoring records exact retrieval by position, omissions, false positives, negative-control behavior, and multi-hop correctness.

After the first usable-input failure, the suite narrows the boundary within the successfully allocated range. The highest successful candidate and the first failure neighborhood receive three total attempts with different deterministic seeds.

## 9. Phase D: Cold and Warm Prefix Performance

Cold and warm measurements are distinct experiments at 32K, 128K, 256K when supported, and the highest stable actual-input level.

- Cold: unload the model, allocate the fixed context, and process the full prompt.
- Warm: reuse an exactly identical document prefix and change only the final question.

The allocated `num_ctx` remains fixed within a comparison. The suite reports prompt-evaluation duration and throughput differences, not a fabricated cache-hit percentage.

## 10. Phase E: Continuous Output Boundary

With a short input, hard output caps increase through:

```text
8K, 32K, 64K, 128K, 256K
```

The output task requests a long, numbered, mechanically checkable stream so that normal prose completion does not end the test prematurely. A test may still terminate by EOS, cap, repetition guard, timeout, API error, or runner failure; the reason is part of the result.

One additional endurance case uses unlimited prediction with an eight-hour wall-clock limit. This is an endurance measurement, not proof that the model has an infinite output limit.

Streaming timestamps are aggregated in 256- or 512-token windows. Metrics include time to first token, total decode throughput, local throughput over time, first-to-last-window degradation, repetition rate, output integrity, resource samples, and termination reason.

## 11. Phase F: Combined Input and Output Stress

The fixed combinations are:

```text
32K input + 32K output
128K input + 64K output
256K input + 128K output, when supported
```

Dynamic combinations based on the discovered stable context are also run:

- Approximately 50% input plus 25% output.
- A near-boundary combination that reserves the greater of 16K tokens or five percent of the allocated context.

The suite must validate total input and generated tokens against the allocated context and clearly report early EOS, truncation, and failures. It must not describe a requested output cap as achieved output.

## 12. Phase G: Reasoning and Code Quality

Quality tests run at 32K, 128K, approximately 50% of the maximum stable input, and approximately 90% of the maximum stable input. Duplicate levels are removed.

The deterministic case set contains three logic or constraint tasks and three code-debugging tasks. Cases are balanced across beginning, middle, and end placement without running a full Cartesian product. Answers use a structured format and are scored automatically against exact answers, required evidence, or executable tests.

The six-file fixture contains a cross-file data-flow defect, a SQL-injection vulnerability, visible tests, and regression tests. Pure-model evaluation packages the repository into a prompt and evaluates the proposed patch. The agent evaluation uses the same clean fixture and acceptance tests but is reported separately because it measures the model, adapter, tool protocol, and coding client as a system.

## 13. Phase H: Stability and Recovery

The highest stable actual-input level is tested with two cold starts and one warm run. A 32K-output warm case follows to expose thermal slowdown and resource accumulation; if fewer than 32K output tokens remain in the stable allocation, the cap is reduced to the available budget after the standard reserve.

The sampler records wall time, API health, runner presence, allocated context, memory pressure, swap, free disk, and model residency. After controlled failure, recovery checks confirm whether Ollama can serve a small request again. Recovery never changes global settings or restarts the computer automatically.

## 14. Capture Strategy

Continuous multi-day screen video is not required. Evidence consists of:

1. Full terminal transcript and structured result logs for the entire run.
2. Periodic screenshots or status frames suitable for a time-lapse, when macOS screen-recording permission is available.
3. Focused recordings of environment verification, the last stable and first failing context attempts, representative long-output behavior, and the coding-agent task.

Capture failures do not invalidate benchmark data. The suite records the capture status and produces a shot list with timestamps. No recording begins until the user can see which display or window will be captured, and long-duration capture uses periodic frames rather than an enormous continuous movie.

## 15. Reports and Video Deliverables

`report.py` generates six primary charts:

1. Actual input tokens and retrieval accuracy by position.
2. Context length versus cold prefill throughput.
3. Context length versus decode throughput.
4. Cold versus warm prefix processing.
5. Continuous-output decode rate over generated-token windows.
6. Boundary, reasoning, code, agent, and stability summary.

`REPORT.md` separates observed facts, derived metrics, and interpretation. Every claimed boundary names the exact model digest, hardware, runtime version, requested context, actual prompt tokens, output tokens, and repeat count.

`VIDEO_NOTES.md` contains the hook, environment card, methodology, boundary results, performance curves, reasoning and coding results, agent demonstration, stability, limitations, recommended use cases, chart callouts, and capture timestamps. Language distinguishes single-run success, repeated stable success, first controlled failure, model metadata limits, and untested regions.

## 16. Expected Duration

The boundary-oriented suite is expected to take approximately two to four days. The actual duration depends on how far allocation and real prompt processing progress and whether 128K or 256K continuous outputs reach their caps. Every phase is resumable and can be run on separate days without mixing configurations.

## 17. Acceptance Criteria

Implementation is complete when:

- The doctor and a dry-run exercise all case generation, state transitions, safety checks, scoring, and report generation without invoking a large inference.
- A small smoke run completes against Ollama and produces valid JSONL, state, raw artifacts, charts, report, and video notes.
- Interrupted and failed cases persist terminal records and resume without duplicating completed cases.
- Actual prompt and output counts, requested allocation, and observed allocation are never conflated.
- Allocation, usable input, retrieval quality, output endurance, combined stress, reasoning, code, agent, stability, and recovery are reported as separate results.
- Existing exploratory files remain preserved and are not presented as formal benchmark evidence.
