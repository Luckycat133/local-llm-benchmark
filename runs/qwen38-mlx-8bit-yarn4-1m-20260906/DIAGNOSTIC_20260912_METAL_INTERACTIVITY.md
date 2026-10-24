# 1M YaRN attempt diagnostic — 2026-09-12

## Classification

- Run case: `1m-r1`
- Requested prompt: `983040` tokens; server planned actual input: `983000`
- Last observed prefill milestone: `310784 / 983000` tokens (`31.6%`)
- Terminal run status: `failed`
- Failure class: MLX/Metal runtime interruption, not a proven model context/OOM boundary

## Evidence

- At `2026-09-12 13:02:15 +08:00`, MLX-VLM raised:
  `kIOGPUCommandBufferCallbackErrorImpactingInteractivity`.
- The client stream consequently ended without terminal usage.
- Resource telemetry immediately before failure showed about `29.59 GiB` server RSS,
  negligible Swap (`0.0042 GiB`), normal memory pressure (`1`), and no safety stop.
- Photos video playback/edit UI was active during the failure window. The timing is
  consistent with GPU-interactivity contention, but does not by itself prove sole causality.

## Retry conditions

- Preserve this failed attempt and reuse the same run id with `--resume`.
- Retry only with a full daytime window and no Photos/video playback, editing, rendering,
  or other deliberate GPU-interactive work during the request.
- Require terminal usage, actual prompt/output tokens, canary verification, and resource
  telemetry before reporting 1M success or failure.

## Second attempt — 2026-09-12 13:16–14:08 +08:00

- The service was restarted and Photos was closed before the retry.
- The same prompt reached `316160 / 983000` tokens (`32.2%`) before failing with the
  same `kIOGPUCommandBufferCallbackErrorImpactingInteractivity` Metal error.
- The append-only `case_end` records `3107.28 s`, normal memory pressure (`1`),
  negligible Swap (`0.0042 GiB`), and no safety stop. This again is not an OOM or a
  demonstrated context-length rejection.
- At `14:08:45`, the resource sample shows the MLX process and Blender both consuming
  GPU time (`386.8` and `181.0 ms/s`, respectively) while total GPU activity was about
  `99.8%`. This is direct evidence of a concurrent GPU workload at the failure instant.
- Because the required conservative 8-hour window no longer remains before 22:00,
  do not retry again on 2026-09-12. Defer to the next 09:00 window and first verify
  that Blender or any other GPU-rendering workload is inactive. Do not close an app
  that may contain unsaved user work merely to start the benchmark.

## User decision — 2026-09-12

- The user decided that the 1M point is no longer required.
- Do not automatically resume or retry this run. Preserve both failed attempts as
  diagnostic evidence; keep the verified upper result at the completed 512K point.
- The recurring `qwen3-8-mlx` automation was set to `PAUSED` after this decision.
