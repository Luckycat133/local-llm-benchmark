# Changelog

All notable changes to `local-llm-benchmark` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses pre-1.0 [Semantic Versioning](https://semver.org/) (`0.x.y`).

## [Unreleased]

## [0.4.14] - 2026-12-13

- Export reviewed Qwen4 data and the interactive gallery into ordinary folders. Give all 21 standalone HTML submissions descriptive names while preserving their original bytes and the gallery switcher. Verify individual files with SHA-256.

## [0.4.13] - 2026-12-13

- Added opt-in verified shard recovery, receipt-based serial handoff and process exit observation, pinned native client selection, paper comparisons, and offline office evidence checks.
- Published the reviewed Qwen4 follow-ups, 1,758 numeric request rows and a 21-demo inventory. Added reproducible gallery packaging, browser checks and private preview export.
- Fixed lost supplements, stale 1M status and missing nested checksums on report rebuild. Separated interrupted work, post-result notifications, cached input and independently scored outcomes.

### Added

- Added read-only historical Qwen4 Agent cache observations (`qwen4-real-request-cache-20261211-v2`): 208 cache-reused requests, 207 TTFT samples, median cached input 96.8% and first streaming output 2.31 s, dated December 5–6. No new inference requests; distinct from fixed-length 1M hot-cache testing. Synchronized the report, 22-page video deck and three manuscripts with the final scope.
- Added `--seed-root` and `--feedback-root` to `scripts/benchmark/native_frontend_eval.py` for isolated Round 2 iteration runs grounded in Round 1 source and independent review feedback without altering Round 1 defaults or scores, plus `--allow-subset` in `scripts/benchmark/export_native_frontend_eval.py`.
- Archived standalone `384K–1M` Splash tail measurements (`artifacts/Qwen4本机评测/数据与复现/长上下文384K至1M补测.json`, `repeats=1`, `--max-cache-disk 0 --max-memory 36G`) and separate Round 2 comparison artifacts for `05-mechanical-life-museum` and `08-dreaming-planet` (`artifacts/Qwen4本机评测/Round2对照/`).
- Backfilled the reserved Qwen4 frontend visual scores with a single-rater, non-blind review by the current-session model on the repository's historical /10 rubric (fidelity /4 + composition /2 + responsive /2 + usability /2; `artifacts/Qwen4本机评测/数据与复现/视觉评分-20261211.json`, v2 — v1's mistaken 100-point draft is recorded as superseded inside the file): Round 1 mean 7.3/10 (02 highest at 8.4, 06 at 8.0; 05 lowest at 6.3, 01 at 6.6), Round 2 re-scores 7.8 (05) and 8.0 (08). Explicitly not a substitute for the blinded local-vs-cloud comparison the original scorecards reserved `visual_score` for (that comparison has since been removed from scope, see Removed below).

### Changed

- Extracted shared benchmark runtime layers (`mlx_profile_runner.py`, `benchmark_telemetry.py`, `speedbench_backends.py`, `benchmark_prompts.py`), decomposed `benchmark.py` (`ollama_client.py`, `benchmark_phases_scaling.py`, `benchmark_phases_tasks.py`), `speedbench.py` (`speedbench_metrics.py`), `report.py` (`report_charts.py`), `yarn_context_eval.py` (`yarn_composite.py`, `yarn_llama_client.py`, `yarn_report.py`), DFlash evaluators/scorers (`dflash_common.py`), Matplotlib report builders (`scripts/report/chart_theme.py`), and the Qwen3.8 ECharts dashboard (`artifacts/qwen38-dashboard/chart-theme.js` + dynamic `app.js` bindings).
- Unified mutable run state, CSV, and Markdown persistence onto `benchmark_io` staging-directory atomic writes (`os.fsync` + `os.replace`) across `speedbench.py`, `report.py`, `yarn_report.py`, `prepare_speedbench.py`, `quantization_speed_queue.py`, `quantization_agent_queue.py`, `input_memory_boundary.py`, `warm_prefix_boundary.py`, and DFlash harnesses.

### Fixed

- Added missing `os` import in `q4_optiq_server.py` (`LONG_KV_VECTOR_ATTENTION` check), fixed `speedbench.resource_snapshot()` argument bug with integer PID validation in `benchmark_memory.raw_resource_snapshot()`, and eliminated `yarn_context_eval.py self-test` temporary artifact pollution under `tests/`.
- Fixed Qwen3.8 dashboard `chart-q8-speed` context-length sorting (`[8K, 16K, 32K, 64K]`) and replaced hardcoded diagnostic/MTP/hardware series arrays with live `window.QWEN_DATA` bindings.
- Hardened `frontend_lock.py` (`EPERM` live-PID detection, empty/prefix session-ID boundary matching, `.locks/` and `runs/_queue/` session path resolution, inode verification), `ollama_dflash_pair_driver.OwnedServer` (`stdout` FD closure and blank `ps` argv tolerance), `quantization_speed_queue.py` (child process-group reaping on interrupt), Modelfile whitespace path quoting, and `ProcessLookupError` signal races in `boundary_guard.py` / `stop_after_case.py`.

### Removed

- Removed from the Qwen4 evaluation scope (2026-12-11 decision; raw evidence retained in `runs/`): 128K oMLX formal-pair rerun, Phase 3 synthetic hot-cache/multi-needle validation (cache reporting replaced by passive real-request observations), blinded local-vs-cloud seven-task comparison, 1M answer-quality and controlled cold-KV sweep beyond 256K, wall-outlet energy measurement, and independent continuous audio listening review. Cleared the matching pending/unmeasured markers in `DATA_INDEX_CN.md`, `manifest.json`, `第二阶段补测.json`, `复现说明.md`, `评测报告.html` and the report builder.

## [0.4.12] - 2026-12-11

### Added

- Added optional `--full-context-output` flag to `scripts/benchmark/native_frontend_eval.py` (off by default, preserving existing run and `--resume` config compatibility): reads `capabilities.max_context_tokens` from the local server's `/status` endpoint, replaces the native Anthropic Messages `max_tokens` cap (default `32000`) with the full model context window so local Splash clamps output budget to remaining context after prompt tokenization, records `request-*.client-request.json`, forwarded `request-*.request.json`, and `request-*.output-policy.json`, and fails closed with HTTP `502` if a valid positive context capability cannot be retrieved. Agent execution remains without per-task wall-time or turn limits; offline proxy regression coverage is added in `tests/test_native_frontend_eval.py`, and CLI documentation is synchronized in `README.md` and `scripts/README_CN.md`.

## [0.4.11] - 2026-12-09

### Added

- Profile-driven HTTP context sweeps with runtime token calibration, cold-cache salts, attempt-specific evidence and explicit 1M runtime extrapolation scenarios.
- Clean native Claude Code evaluation for the seven established frontend tasks, with isolated configuration, transparent local request capture, independent builds and desktop/mobile screenshots.
- Isolated oMLX AR/DFlash2/native-MTP comparison workers sharing the target checkpoint, sampling and 32K workload.
- Expose `--mtp-depth` for the adaptive MTP ceiling. Qwen4's observed default ceiling 3 reached median 106.1709 tok/s; sequential follow-ups reached 108.3824 at ceiling 4 (n=1) and median 108.6478 at ceiling 7 (n=3), with 1,203-token greedy parity. Follow-ups remain separate from the original nine-arm comparison.

### Fixed

- Separate Splash total/processed prompt tokens and exclude its first speculative emission from the matching decode interval; preserve raw native counters and terminal evidence.
- Require fresh power samples before measurement, distinguish macmon DC-input power from chip estimates and mactop totals, and integrate over covered intervals with time-weighted averages.
- Record GPU unified-memory driver counters and distinguish server process-family RSS from Claude client RSS.
- Keep native frontend workspaces outside every Git checkout, link them from run evidence, and enforce the six core tools only at startup while retaining Claude Code's builtin catalogs and native helper requests.
- Preflight Playwright and Chromium in the actual evaluation environment, preserve virtualenv Python symlink paths, and record full Chromium new-headless version and actual WebGL renderer.
- Clean retained Vite previews after native execution only when exact workspace CWD and repeated PID identity match; leave mismatched processes untouched.
- Sum disjoint resume intervals for elapsed time and energy without charging interruption gaps, and distinguish Agent, pipeline and independent browser-review phases.
- Reserve both output tokens and tokenizer-calibration tolerance within the native context budget when projecting the 1M endpoint; preserve original measurements.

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
