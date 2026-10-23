#!/bin/zsh
set -euo pipefail

ROOT=/Users/Shared/projects/local-llm-benchmark
RUN_ID=qwen38-mlx-8bit-multimodal-hard4-20260912

cd "$ROOT"
hour=$(date +%H)
if (( 10#$hour < 9 || 10#$hour >= 21 )); then
  print -u2 "outside daytime window 09:00-21:00"
  exit 4
fi
if pgrep -f 'mlx_four_point_eval.py|mlx_yarn_queue.py|qwen38_mlx_multimodal_eval.py' >/dev/null; then
  print -u2 "another benchmark runner is active"
  exit 3
fi

args=()
if [[ -f "$ROOT/runs/$RUN_ID/results.jsonl" ]]; then
  args+=(--resume)
fi
exec "$ROOT/.venv/bin/python" "$ROOT/scripts/benchmark/qwen38_mlx_multimodal_hard_eval.py" "${args[@]}"
