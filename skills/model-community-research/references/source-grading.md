# Source grading

## Tier A: primary or reproducible

- model author documentation, model card, release note, paper, official pricing;
- runtime source, merged pull request, issue with maintainer diagnosis;
- public benchmark repository with commands, environment, raw logs, and outputs;
- paired OFF/ON or version A/B data with enough detail to rerun.

Use Tier A for release identity, supported features, pricing, and headline technical claims.

## Tier B: detailed community evidence

- a post or blog with exact hardware, model revision, quantization, runtime, arguments, and measured values;
- screenshots or logs that support the stated metric;
- a video description with reproducible configuration and unedited observable output.

Use Tier B to contextualize local results. Phrase it as a public report, not a universal hardware fact.

## Tier C: directional or promotional

- titles, marketing graphics, benchmark snippets without workload details;
- comments that omit model/backend/context;
- reposts and search-result summaries;
- “works at 1M” claims that only show context allocation.

Tier C can identify a lead worth investigating but should not anchor a numerical conclusion.

## Triangulation

Prefer one official source for identity/support and one independent detailed source for actual deployment behavior. When sources disagree, compare dates, versions, arguments, and workload before assuming either is wrong.

For time-sensitive claims, note the access date and refresh near publication.
