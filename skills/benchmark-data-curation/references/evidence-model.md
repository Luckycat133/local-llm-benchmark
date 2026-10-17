# Evidence model

## Run states

Use state fields that describe what was observed:

- `planned`: case exists only in configuration;
- `started`: process or request began;
- `first_token`: real input completed and output started;
- `terminal_success`: runtime completed normally;
- `terminal_failure`: runtime returned a classified failure;
- `interrupted`: user, client, timeout, or host stopped the run;
- `safety_stop`: a resource guard deliberately stopped it;
- `independently_scored`: an external checker evaluated the artifact;
- `artifact_only`: a final artifact exists but the complete process record does not.

Store `failure_kind` separately from `status`. Suggested kinds include backend OOM, system pressure, timeout, client cancellation, server restart, competing load, malformed response, and user interruption.

## Claim classes

For each published claim, store or be able to reconstruct:

```text
claim_id
claim_text
value + unit
model/revision/quantization
hardware/runtime/backend
run_ids and case_ids
source_paths or URLs
derivation
evidence_class
reviewed_at
```

Useful evidence classes:

- `local_raw`: directly measured and preserved locally;
- `local_derived`: calculated from local raw fields;
- `independent_score`: deterministic tests or a recorded human review;
- `official`: vendor or project documentation;
- `community_reproducible`: public commands/logs/repository;
- `community_self_report`: detailed but not independently reproduced;
- `marketing`: headline claim without sufficient method.

## Joins and comparisons

Use stable IDs, not display names, to join runs. Before combining rows, compare model digest, runtime version, quantization, hardware, prompt/task version, and scoring version. If one changes intentionally, make it a comparison dimension instead of hiding it.

Do not average incompatible metrics. Single-stream Decode, aggregate throughput, Prefill, TTFT, and wall-clock Agent completion answer different questions.
