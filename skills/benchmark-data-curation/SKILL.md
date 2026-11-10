---
name: benchmark-data-curation
description: Reconcile, validate, normalize, calculate, chart, and package heterogeneous model-benchmark evidence from logs, scorecards, telemetry, screenshots, bills, and community references. Use after or during an evaluation campaign; not for running the model itself.
---

# Benchmark Data Curation

Turn messy benchmark artifacts into a traceable dataset and presentation layer without rewriting uncertain events as completed results.

## Data layers

Keep four layers distinct:

1. **Raw evidence**: append-only logs, API responses, screenshots, videos, command output, bills, and system samples.
2. **Normalized data**: one row per run/case with stable IDs, units, statuses, model identity, and source paths.
3. **Derived metrics**: throughput, cost, energy, score summaries, comparisons, and confidence/evidence grades.
4. **Presentation artifacts**: charts, reports, dashboards, decks, and data-only packages.

Never edit raw evidence to make a chart easier. Fix normalization or derivation code instead.

## Workflow

1. Inventory every candidate source and assign a stable run/case ID.
2. Build a source map from each final claim or table row back to raw evidence.
3. Classify run state before calculating metrics. Use [references/evidence-model.md](references/evidence-model.md).
4. Normalize units and meanings. Target tokens and actual prompt tokens, wall time and model evaluation time, process power and whole-system power, and visual score and functional score are different fields.
5. Recalculate costs and energy from component values. Use [scripts/cost_calculator.py](scripts/cost_calculator.py) and [references/cost-energy.md](references/cost-energy.md).
6. Audit JSONL logs for malformed lines, duplicate terminal events, and cases without a terminal state using [scripts/audit_event_log.py](scripts/audit_event_log.py).
7. Generate tables/charts only from the reviewed normalized layer. Keep the source path and derivation version in the output.
8. Apply collision-avoidance layout algorithms on multi-series charts. Refer to [references/chart-collision-avoidance.md](references/chart-collision-avoidance.md).
9. Visually inspect rendered chart images (checking label overlap, marker visibility, and CJK font glyphs) before publishing.
10. Package with an explicit file list, validate the archive, and hash the result with SHA-256 manifests. Read [references/layout-and-packaging.md](references/layout-and-packaging.md).

Traceability belongs in the data package and source map. Do not turn routine
assumptions, evidence grades, or minor environment differences into visible
warnings in charts, decks, or the main report. Surface them only when they
materially change a number or answer a question the user actually asked.

## Non-obvious checks

- For multi-series line charts with shared X-ticks, never stack text labels naively at the same X coordinate. Implement staggered vertical/horizontal ladders with leader lines pointing directly to points.
- Expand the X-axis limit boundaries on log-scale plots (e.g. 7000~78000 for 8K~64K) to prevent edge labels from colliding with plot spines or clipping outside the canvas.
- Lock macOS CJK font stacks explicitly (`PingFang SC`, `Heiti SC`, `Arial Unicode MS`) to prevent glyph tofu warnings.
- A user-supplied actual cloud bill is evidence for the total charged. Official per-token prices should independently reconcile to it within currency rounding; do not invent a blended rate to force the match.
- Token price classes must be calculated separately: cached input, uncached input, and output. Preserve the exact price date and region/currency.
- A local model's “API-equivalent cost” is a derived comparison, not a local bill. Keep it separate from electricity and hardware cost.
- Electricity uses integrated energy (`Wh` or `kWh`) multiplied by the applicable tariff, not peak watts multiplied by wall time.
- Depreciation, embodied carbon, and device-cost allocation are scenario calculations. Store their assumptions as editable inputs.
- Community self-reports belong in a separate evidence class from local raw logs.
- A completed artifact can coexist with incomplete process telemetry. Preserve both facts rather than dropping the artifact or upgrading the run.
- Data-only archives should not accidentally include video, caches, dependency directories, or the archive itself.

## Handoff

Produce a source map, normalized tables, calculation inputs/outputs, chart inventory, package manifest, and archive checksum. Include unresolved records only when they still block a requested result. The next person should be able to find the raw evidence for any headline number in under a minute.
