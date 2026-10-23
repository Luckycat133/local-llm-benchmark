#!/bin/zsh
set -eu

SCRIPT_DIR=${0:A:h}
export LOCAL_LLM_BENCHMARK_ROOT=${SCRIPT_DIR:h:h}
cd "$LOCAL_LLM_BENCHMARK_ROOT/frontend-comparison"
printf '\033]0;DeepSeek V4 Flash 0731 Q8 - Energy Dashboard\007'
printf '\033[8;52;150t'
clear
printf 'DeepSeek V4 Flash 0731 Q8\n'
printf 'Claude Code / MAX effort / Energy Dashboard\n'
printf '高分辨率录屏、Ollama 指标与逐秒资源采集将在运行时自动开始。\n\n'
exec /usr/bin/screen -S deepseek-energy-dashboard -c ./scripts/tools/record_task3.screenrc
