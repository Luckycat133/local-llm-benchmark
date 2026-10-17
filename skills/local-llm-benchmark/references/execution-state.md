# Execution state and recovery

## Minimal state model

Use explicit events rather than a single “done” flag:

```text
planned -> started -> model_loaded -> prompt_started -> first_token
        -> terminal_success | terminal_failure | interrupted | safety_stop
        -> independently_scored
```

An API request, PID, or active GPU load proves only that work started. A first token proves input processing, not full output completion. A final Agent message proves neither the code nor tests.

## Append-only runs

Recommended run layout:

```text
runs/<run-id>/
  config.json
  environment.json
  state.json
  results.jsonl
  terminal.log
  raw/
  scorecard.json
```

Write terminal events append-only and update `state.json` atomically. Resume by reading terminal case IDs and skipping completed cases. Preserve the original config snapshot and reject a resume if the model digest changes.

## Concurrency and diagnosis

Before launching a heavy request, inspect exact processes and the runtime's loaded-model endpoint. Never run two large-model tests concurrently unless concurrency itself is the experiment.

When a request ends unexpectedly, classify it from evidence:

- **Metal/CUDA OOM**: matching backend log or device allocation error;
- **system pressure/safety stop**: guard event with samples;
- **client cancellation**: client or proxy closed the stream;
- **timeout**: harness deadline expired;
- **competing load**: another model/process occupied resources;
- **runner/API failure**: server restart, malformed response, or connection loss;
- **user interruption**: explicit stop or machine use.

Do not infer one category from high RAM or a missing terminal response alone.

## Safe stopping

Resolve the exact benchmark PID and case ID. Send a graceful interrupt first, persist state, and stop only the model associated with that run. Do not kill all Python, Ollama, or Agent processes. After stopping, verify the request and model are actually gone before starting the next point.
