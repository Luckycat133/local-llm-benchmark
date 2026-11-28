#!/bin/zsh
set -euo pipefail

ROOT=${BENCHMARK_ROOT:-${0:A:h:h:h}}
RUN_ID=qwen38-mlx-8bit-multimodal-20260911
PLIST=${HOME}/Library/LaunchAgents/local.mlx-qwen38.plist
DOMAIN="gui/$(id -u)"

cd "$ROOT"
hour=$(date +%H)
if (( 10#$hour < 9 || 10#$hour >= 21 )); then
  print -u2 "outside daytime window 09:00-21:00"
  exit 4
fi

if pgrep -f 'qwen38_mlx_multimodal_eval.py|scripts/benchmark/.*benchmark' >/dev/null; then
  print -u2 "another benchmark runner is active"
  exit 3
fi

server_was_loaded=0
if launchctl print "$DOMAIN/local.mlx-qwen38" >/dev/null 2>&1; then
  server_was_loaded=1
  launchctl bootout "$DOMAIN/local.mlx-qwen38"
fi

restore_server() {
  if (( server_was_loaded )); then
    launchctl bootstrap "$DOMAIN" "$PLIST" 2>/dev/null || true
  fi
}
trap restore_server EXIT INT TERM

MODEL_HF_ROOT=${MODEL_HF_ROOT:-${HOME}/.cache/huggingface}
server_pattern="/mlx_(lm|vlm)\\.server --model .*Qwen3\\.8-27B-8bit"
for _ in {1..30}; do
  if ! pgrep -f "$server_pattern" >/dev/null; then
    break
  fi
  sleep 1
done
if pgrep -f "$server_pattern" >/dev/null; then
  print -u2 "Qwen3.8 service did not stop"
  exit 3
fi

"$ROOT/.venv/bin/python" "$ROOT/scripts/benchmark/patch_mlx_vlm_qwen38.py"

args=()
if [[ -f "$ROOT/runs/$RUN_ID/results.jsonl" ]]; then
  args+=(--resume)
fi
"$ROOT/.venv/bin/python" "$ROOT/scripts/benchmark/qwen38_mlx_multimodal_eval.py" "${args[@]}"
