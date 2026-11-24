# Curated Project Skill Routing

This repository keeps task-specific Skills in skills with links from .agents/.codex/.claude. Codex and Claude entry directories point to the same project-owned copies where links are present.

This table lists the project-owned Skills linked from `.agents/skills/`, `.claude/skills/`, and `.codex/skills/`.

Load only the Skill whose trigger matches the current task. A Skill may be reused by several projects, and this project may use several Skills. Existing repository instructions and the user's current request take priority over a Skill.

| Skill | Use here for |
|---|---|
| `local-llm-benchmark` | Benchmark execution |
| `local-model-acquisition` | Model artifact acquisition and verification |
| `benchmark-data-curation` | Evidence normalization and scorecards |
| `model-community-research` | Current release and community evidence research |
| `benchmark-video-deck` | Video-ready benchmark presentation |
| `benchmark-runtime-contracts` | Real HTTP tool-calling, streaming termination, image/video input, and cache identity contract verification for runtime admission or protocol regressions |
| `darkbloom-serving-audit` | Inspecting Darkbloom provider serving, per-model demand, concurrency, residency costs, earnings evidence, and requested pause/resume or collector behavior |
| `mlx-cache-diagnostics` | Diagnosing MLX or Bonsai cached-continuation slowdowns, KV allocation/copy behavior, and prefix-cache correctness for cache regressions and resume readiness |
| `managing-python-dependencies` | Python environment and dependency changes |

## Maintenance rules

- Keep domain and implementation Skills in the project instead of the global Codex Skill directory.
- Preserve project-specific Skills as the source of truth; do not replace them with an archived global copy.
- Prefer links for IDE-specific discovery so Codex and Claude read the same maintained content.
- Add or expand a Skill only when it captures repeatable project knowledge that is not already clear from code or repository documentation.
- For small changes, run focused checks first and expand testing only when failures, risk, or new scope justify it.
