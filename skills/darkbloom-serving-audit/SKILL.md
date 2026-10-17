---
name: darkbloom-serving-audit
description: Inspect Darkbloom provider serving, per-model demand, concurrency, residency costs, earnings evidence, and requested pause/resume or collector behavior. Use for Darkbloom operations in this project, not ordinary benchmark charts or model quality tests.
---

# Darkbloom serving and demand evidence

Read the project's current task context and the user's requested observation period or change. This workflow does not prescribe which models stay loaded or whether the provider should currently be running. Historical offline, paused or healthy observations are not current state.

## Answer the actual operational question

For “is it serving now?”, bind observations to observation time/timezone, provider identity, process/session and source freshness. Compare the local daemon state with coordinator/fleet evidence available for that same provider. Keep these claims separate:

| Claim | Evidence needed |
|---|---|
| Process exists | Exact process identity and current state freshness; a PID alone can be reused |
| Connected and eligible | Current coordinator/trust and fleet/model-slot state |
| Models resident | Actual warm models/slots and memory; a saved preload list is intent |
| Processing work | Fresh request/inference activity tied to the relevant provider and model |
| Concurrent work | Overlapping request/slot activity, not several resident models |
| Completed work or paid income | Completed request/usage records or platform settlement, respectively |

A healthy install or connected provider is not an order. Prefer a short result with the observation time and only the unresolved distinction that affects the user's question. Do not require all rows when the user only asks one of them.

For “which model was busy last night?”, use the requested time window and account for sample cadence, gaps, stale state and session/counter resets. Report active samples as samples; zero observations does not establish zero orders. A provider's current model cannot retrospectively assign all its cumulative requests to that model. Network-wide demand cannot be relabeled as this machine's workload. Read [the installed CLI and collector notes](references/local-operations.md) before selecting commands or interpreting existing telemetry.

## Turn observations into a bounded decision

For residency or concurrency optimization, compare observed demand, memory pressure and simultaneous benchmark work under the user's accepted conditions. Distinguish an observed association from a controlled throughput result. More tokens per second or more loaded models does not establish higher earnings. Separate usage income, base-reward eligibility and actual settlement; verify current official rules when they affect a recommendation, and do not hard-code historical rates or eligibility percentages.

Inspect effective settings and current help before changing a version-specific option. Retain the prior values needed to undo the requested change without copying credentials into the repository. A provider pause/resume request does not also resume a benchmark queue, alter model weights, or authorize unrelated settings. Preserve accepted background-serving conditions rather than imposing a new universal exclusivity rule.

After an authorized stop/start/switch, inspect the resulting process, drain/load transition, coordinator and requested model state as relevant. A command returning, a launcher starting or a drain timeout is not the final state. Report incomplete transitions as such; do not turn a graceful request into forceful interruption implicitly.

## Use existing collection deliberately

Locate the existing sampler and launcher before adding recurring collection. Review source without importing or executing it; a sampler may contact authenticated endpoints, write logs, or contain recovery behavior. Check the actual launch environment before concluding a recovery branch is disabled. Observation should respect explicit stops; don't create a duplicate collector or enable an old healer merely because it exists.

Keep raw telemetry and credentials in their existing local locations. Export only the fields needed for a requested report, with identity/secret redaction as appropriate. No hook or skill invocation itself starts the daemon, schedules monitoring or changes provider configuration.
