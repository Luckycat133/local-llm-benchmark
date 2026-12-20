# Changelog

All notable changes to `local-llm-benchmark` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses pre-1.0 [Semantic Versioning](https://semver.org/) (`0.x.y`).

## [Unreleased]

### Added

- Added `ruff.toml` (`target-version = "py312"`, `line-length = 120`, lint rules `E9`, `F63`, `F7`, `F82`, `B018`, `B023`, `F402`, `F811`, `RUF034`, `F841`, `RUF012`, `SIM115`) and ignored `.ruff_cache/` in `.gitignore`.

### Changed

- Hardened `.github/workflows/offline-tests.yml` with top-level `concurrency` (`cancel-in-progress: true`), `refactor/*` push branch trigger, pinned `pip install ruff==0.9.10`, and full `python -m ruff check scripts tests` + `compileall` linting.
- Extracted shared benchmark runtime layers (`mlx_profile_runner.py`, `benchmark_telemetry.py`, `speedbench_backends.py`, `benchmark_prompts.py`), decomposed `benchmark.py` (`ollama_client.py`, `benchmark_phases_scaling.py`, `benchmark_phases_tasks.py`), `speedbench.py` (`speedbench_metrics.py`), `report.py` (`report_charts.py`), `yarn_context_eval.py` (`yarn_composite.py`, `yarn_llama_client.py`, `yarn_report.py`), DFlash evaluators/scorers (`dflash_common.py`), Matplotlib report builders (`scripts/report/chart_theme.py`), and the Qwen3.8 ECharts dashboard (`artifacts/qwen38-dashboard/chart-theme.js` + dynamic `app.js` bindings).
- Unified mutable run state, CSV, and Markdown persistence onto `benchmark_io` staging-directory atomic writes (`os.fsync` + `os.replace`) across `speedbench.py`, `report.py`, `yarn_report.py`, `prepare_speedbench.py`, `quantization_speed_queue.py`, `quantization_agent_queue.py`, `input_memory_boundary.py`, `warm_prefix_boundary.py`, and DFlash harnesses.

### Fixed

- Added portable `resolve_crouter_root()` discovery (`CROUTER_ROOT` env, git common-dir parent, sibling workspace, `~/.local/bin/crouter` symlink) with Python 3.9 compatibility and dual-generation `11436`/`11435` `crouter` contract tests, bounded `HTTPError` payload reads to 64 KiB in `ollama_client.py` and `yarn_llama_client.py`, added `proc.pid > 1` process-group termination guard in `mlx_profile_runner.py`, and wrapped `fig.savefig(...)` calls in `try/finally` `plt.close(fig)` across report generators.

- Added missing `os` import in `q4_optiq_server.py` (`LONG_KV_VECTOR_ATTENTION` check), fixed `speedbench.resource_snapshot()` argument bug with integer PID validation in `benchmark_memory.raw_resource_snapshot()`, and eliminated `yarn_context_eval.py self-test` temporary artifact pollution under `tests/`.
- Fixed Qwen3.8 dashboard `chart-q8-speed` context-length sorting (`[8K, 16K, 32K, 64K]`) and replaced hardcoded diagnostic/MTP/hardware series arrays with live `window.QWEN_DATA` bindings.
- Hardened `frontend_lock.py` (`EPERM` live-PID detection, empty/prefix session-ID boundary matching, `.locks/` and `runs/_queue/` session path resolution, inode verification), `ollama_dflash_pair_driver.OwnedServer` (`stdout` FD closure and blank `ps` argv tolerance), `quantization_speed_queue.py` (child process-group reaping on interrupt), Modelfile whitespace path quoting, and `ProcessLookupError` signal races in `boundary_guard.py` / `stop_after_case.py`.
- Removed unreferenced scripts `scripts/benchmark/detach_runtime_repair.py`, `scripts/benchmark/reconcile_orphaned_bonsai.py`, and `scripts/report/build_all_qwen_charts.py`, and updated `scripts/README_CN.md` to replace the stale `report_generator.py` reference with `scripts/benchmark/report.py`, `scripts/benchmark/report_charts.py`, and `scripts/report/*.py` (keeping `scripts/report/update_qwen38_q8_manifest.py` as it is referenced by delivery reproduction docs).
- Hardened `dspark` timeouts, swap parsing, guardrail checks (`scripts/benchmark/runtime_guardrails.py`, `scripts/dspark_benchmark.py`, commit `7d25d65`), environment-gated long-KV/matplotlib test skips (`tests/test_agent_model_profiles.py`, `tests/test_round2_scoring_and_dashboard.py`, commit `0843b59`), and added `tests/test_dspark_benchmark.py` (commit `e3056a8`).

## [0.4.10] - 2026-12-02

- Validate the raw evidence output before starting an Agent. Unify process/pipe/signal cleanup for normal exit, renderer startup failure and disk-write failure; reap owned child processes without imposing an Agent task deadline.

## [0.4.9] - 2026-12-02

- Give preview startup and draining a five-second inactivity window, refreshed
  after each successful write. Slow but progressing renderers are no longer
  truncated by a fixed one-second completion deadline on CI runners.

## [0.4.8] - 2026-12-02

- Capture the Agent stream once and let its display renderer tail that evidence
  independently. A stalled preview no longer blocks the Agent or truncates raw
  output; after Agent completion, preview cleanup is bounded and preserves the
  Agent exit status. Normal previews receive the full stream.
- Make the synthetic queue integration test use a fixed daytime clock and restore
  its signal handlers; overnight CI no longer waits for the real morning window.
- Share the active/draining evidence-write path and close its selector and pipe.
  No model task timeout, run-id, scoring input or historical evidence was changed.

## [0.4.7] - 2026-11-29

- Update the maintained environments' AnyIO, certifi, filelock, Pillow and urllib3 security pins through one shared requirements file.
- Resolve the existing Click/Hugging Face Hub constraint conflict so the complete current VLM requirements can be installed together.
- Verify the complete VLM dependency set in CI, keep OptiQ in its separate environment, and check dependency consistency in both jobs.
- Document Python 3.12+ for the current full dependency set, as already required by its NumPy and SciPy pins. Historical evidence and reproduction requirements remain unchanged.

## [0.4.6] - 2026-11-29

- Resuming allocation refinement now uses the recorded result of each completed probe to choose the next context size.

## [0.4.5] - 2026-11-29

- Concurrent runner state writes now publish complete JSON from separate staging paths. A failed serialization preserves the last completed state.
- The default pytest run collects the maintained suite under `tests/`. Archived benchmark workspaces and grading fixtures retain their own test entrypoints.

## [0.4.4] - 2026-11-29

- Preserve MLX float32 attention results by dispatching those inputs to the native operator. The query-slicing optimization continues to apply to supported half-precision inputs.
- Separate offline scoring and historical summaries from the benchmark runner. SPEED-Bench sampling now drops exhausted categories from the round-robin queue.

## [0.4.3] - 2026-11-28

### Added

- Unified config-driven MLX / Ollama tuning runner (`scripts/benchmark/tune_mlx_model.py`) backed by `configs/mlx_speedbench_profiles.json` (schema v2), replacing per-model tuning scripts so new models only require a JSON profile entry.
- Extended `tests/test_speedbench.py` with offline plan and custom-profile coverage for `tune_mlx_model.py`, `run_mlx_speedbench_window.py`, native Ollama Modelfile sampler preservation, and `mlx_vlm.server` streaming timings merge.

### Changed

- Upgraded `scripts/benchmark/speedbench.py`, `scripts/benchmark/bonsai_speed.py`, and `scripts/benchmark/q4_optiq_speed.py` with `--presence-penalty`, `--num-batch`, `--reasoning-effort`, `16384` default output budget for thinking models, and Modelfile-preserving `None` sampling defaults.
- Generalized `scripts/benchmark/run_mlx_speedbench_window.py` to read model profiles and stages dynamically from `configs/mlx_speedbench_profiles.json` and dispatch splits directly through `speedbench.py`.
- Removed hardcoded personal paths (`/Users/...`, `/Volumes/...`) across `AGENTS.md`, `configs/`, `scripts/benchmark/`, and `skills/`, parameterizing them via `MODEL_LIBRARY_ROOT`, `MODEL_HF_ROOT`, `BONSAI_DEMO_DIR`, and `Path.home()`, and ignored local `runs/` artifacts in `.gitignore`.

### Removed

- Removed redundant model-specific tuning scripts (`scripts/benchmark/tune_bonsai25_mlx.py` and `scripts/benchmark/tune_inkling2_mlx.py`).

## [0.4.2] - 2026-11-26

### Changed

- Refactored `scripts/benchmark/bonsai_speed.py`, `scripts/benchmark/q4_optiq_speed.py`, `scripts/benchmark/ollama_dflash_pair.py`, and `scripts/benchmark/quantization_speed_queue.py` onto a unified NVIDIA SPEED-Bench v1.1 runner (`scripts/benchmark/speedbench.py`) and dataset preparer (`scripts/benchmark/prepare_speedbench.py`) supporting Ollama (`/api/chat` + speculative log polling), PrismML/llama.cpp `llama-server`, and `mlx_vlm.server` (`/v1/chat/completions` `GenerationTimings`), with `--quick` stratified sampling, category-quota backfill across public splits, and canonical `timing.json` / `acceptance_rate.json` / `specbench.json` outputs.
- Added `tests/test_speedbench.py`, extended `tests/test_ollama_dflash_pair.py`, ignored `data/` in `.gitignore`, and updated `scripts/README_CN.md`.

## [0.4.1] - 2026-11-13

### Fixed

- Corrected acceptance rate axis scaling, legend collisions, and card layouts in `artifacts/qwen38-dashboard/` (`app.js`, `index.html`, `styles.css`).

### Docs

- Rewrote and aligned the Qwen3.8 video plan, verbatim script (`artifacts/Qwen3.8完整视频策划与讲解逐字稿.md`), and teleprompter cues (`artifacts/Qwen3.8-Q8完整评测/录制素材/录制提词.md`) with verified benchmark evidence and target presentation style.

## [0.4.0] - 2026-11-11

### Added

- Interactive offline ECharts web dashboard at `artifacts/qwen38-dashboard/` (`index.html`, `app.js`, `data.js`, `styles.css`, `echarts.min.js`) presenting 20 Qwen3.8 benchmark charts across quantization scaling, hardware comparisons, the Q8 full evaluation suite, and 7 frontend Agent prototypes.

## [0.3.0] - 2026-11-10

### Added

- Curation and presentation guardrails rule (`.agents/rules/curation-and-presentation-guardrails.md`) and top-level `llms.txt` index.
- Comprehensive Qwen3.8 video planning document and verbatim script (`artifacts/Qwen3.8完整视频策划与讲解逐字稿.md`) with updated teleprompter cues (`artifacts/Qwen3.8-Q8完整评测/录制素材/录制提词.md`).
- Hardware-separated Mac mini M5 Pro production profile and rebuilt Qwen3.8 Q8 / multi-quantization charts, normalized CSVs, and `SHA256SUMS.txt` manifests.

### Changed

- Unified the benchmark suite structure across `README.md`, `PROJECT_MAP_CN.md`, `DATA_INDEX_CN.md`, `TASKS.md`, `configs/`, `scripts/`, and `artifacts/`, and de-identified local file paths.

## [0.2.0] - 2026-10-23

### Added

- Benchmark execution, boundary testing, YaRN context evaluation, multimodal evaluation, quantization queue, power probing, and report/chart generation scripts under `scripts/`.
- Model and quantization benchmark configurations (`configs/`), coding-agent test fixtures (`fixtures/`), offline unit tests (`tests/`), design documentation (`docs/`), `requirements.txt`, and `legacy/` exploration archives.
- Curated DeepSeek-V4-Flash and Qwen3.8 benchmark artifacts (`artifacts/`) and the 8-task frontend Agent comparison suite (`frontend-comparison/`), along with `DATA_INDEX_CN.md`, `PROJECT_MAP_CN.md`, and `TASKS.md`.

## [0.1.0] - 2026-10-17

### Added

- Initial repository baseline preserving project-level AI agent configuration (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `AI-CONFIG-RESTORE.md`), `.agents/` / `.claude/` / `.codex/` skill routing and SessionStart hook, and project-owned benchmark skills under `skills/`.
