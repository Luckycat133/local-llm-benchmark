# Installed CLI and collector notes

Source inspection: 2026-10-03, installed `darkbloom --version` = **0.9.17**. These are command/source semantics, not a live availability assessment. Recheck the relevant `--help` after upgrades. This skill's audit ran help/version only, not provider status, diagnostics, configuration or inference.

## Choose the command by its effects

| Entry point | Observed behavior and scope |
|---|---|
| `status --help` | Describes local configuration/hardware; status output alone does not establish orders or earnings. Review/redact operational output before sharing |
| `doctor --help` | Diagnostics may run ProviderCore check subprocesses and coordinator network checks; `--support` prints local identifiers. `--clear-backend-guard` deletes a crash-loop guard and changes next-load behavior; it is not a read-only check |
| `verify --help` | Equivalent to strict doctor; warnings also exit nonzero. Not proof of an actual order or settlement |
| `logs --help` | Defaults to live streaming. Use a bounded `--last` period for a historical question; `--follow` adds continuous tailing. `--lines` applies only with `--file` (legacy file), not unified logs |
| `start --help` | Launches a background service, can load selected/all models and persist idle settings. `--local` does not connect to the coordinator; a local endpoint responding does not prove fleet serving |
| `stop --help` | Drains accepted requests then persistently stops. A timeout leaves draining; `--force` permits cancellation/interruption; `--uninstall` also removes the launchd plist |
| `idle --help`, `autopilot --help` | Default help resolves to status forms. Status fields and configured consent still need distinction from active behavior |
| `schedule --help` | No flags opens an editor; changes persist and apply on next start/restart. `--show` inspects saved settings, while `--disable` modifies them |

Do not use `darkbloom local` as a generic status probe: it can print the local API key. `darkbloom report` uploads diagnostic logs; it is not a local read. Avoid reading auth-token/config contents wholesale just to discover paths. Confirm any other subcommand's help before assuming read-only behavior.

## Existing collector source

The collector is outside the repository: home-relative `.local/state/darkbloom-monitor/sampler.py`. Its neighboring `telemetry.jsonl` is runtime data; it was not read by this skill audit. Do not copy the source, credentials or runtime data into this project merely to use the workflow.

The inspected source:

- `record_sample()` reads an auth token, queries network stats, reads daemon state, probes local llama metrics and appends JSONL. Do not import/run it for a documentation or static-analysis task.
- `network` holds network-wide totals. `model_breakdown` groups provider records by their **current_model** and sums their cumulative request/token counters. It is not this machine's billing ledger or exact historical per-model usage. Even the field named `active_providers` is derived from grouped provider records; verify upstream semantics before interpreting eligibility/activity.
- `local_darkbloom` records request/token counters, current model, inference activity, memory, trust status, PID/start time, written-at/age, warm models, pending work and slot flags. The source labels this `minute_snapshot_not_per_model_order_or_billing_record`. Derive actual cadence from records and launcher configuration, not that label alone.
- `process_alive` uses `os.kill(pid, 0)` and maps both missing-process and permission errors to false. That flag alone does not distinguish inaccessible from absent processes or establish identity.
- Main always calls `record_sample()`. Legacy `check_and_heal_darkbloom()` remains in the file, including forced restart paths, but main calls it only when `DARKBLOOM_MONITOR_ENABLE_LEGACY_HEAL=1`. Source alone does not prove the live launcher's environment or that collection is currently enabled. Do not activate this branch as a routine repair.

For project benchmark decisions, the repository-relative context remains `AGENTS.md`, `DATA_INDEX_CN.md`, the target run's state, and its actual runner (for example `scripts/benchmark/quantization_speed_queue.py`). Those records can explain an accepted coexistence or pause, but old records do not override the current user's scope.
