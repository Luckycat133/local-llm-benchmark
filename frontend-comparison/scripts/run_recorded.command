#!/bin/zsh
set -eu

TASK_ID=${1:-}
case "$TASK_ID" in
  01-threejs-ocean)
    TASK_LABEL="Three.js Ocean"
    SESSION_NAME="deepseek-threejs-ocean"
    ;;
  02-product-landing)
    TASK_LABEL="Product Landing"
    SESSION_NAME="deepseek-product-landing"
    ;;
  03-energy-dashboard)
    TASK_LABEL="Energy Dashboard"
    SESSION_NAME="deepseek-energy-dashboard"
    ;;
  *)
    print -u2 "Usage: $0 <01-threejs-ocean|02-product-landing|03-energy-dashboard>"
    exit 64
    ;;
esac

SCRIPT_DIR=${0:A:h}
export LOCAL_LLM_BENCHMARK_ROOT=${SCRIPT_DIR:h:h}
cd "$LOCAL_LLM_BENCHMARK_ROOT/frontend-comparison"
export FRONTEND_TASK_ID="$TASK_ID"
export FRONTEND_TASK_LABEL="$TASK_LABEL"

printf '\033]0;DeepSeek V4 Flash 0731 Q8 - %s\007' "$TASK_LABEL"
printf '\033[8;52;150t'
clear
printf 'DeepSeek V4 Flash 0731 Q8\n'
printf 'Claude Code / MAX requested / Ollama thinking-enabled / %s\n' "$TASK_LABEL"
printf '高分辨率录屏、Ollama 指标与逐秒资源采集将在运行时自动开始。\n\n'
exec /usr/bin/screen -S "$SESSION_NAME" -c ./scripts/tools/record_frontend.screenrc
