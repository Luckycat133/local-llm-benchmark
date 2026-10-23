#!/bin/zsh
set -euo pipefail

script_dir="${0:A:h}"
project_dir="${script_dir:h:h}"
matrix="${1:-full}"
run_id="${2:-qwen38-yarn-$(date +%Y%m%d-%H%M%S)}"

cd "$project_dir"

python3 scripts/benchmark/yarn_context_eval.py plan --matrix "$matrix"
exec caffeinate -dimsu python3 scripts/benchmark/yarn_context_eval.py run \
  --matrix "$matrix" \
  --run-id "$run_id"
