#!/bin/zsh
set -euo pipefail

script_dir=${0:A:h}
project_dir=${script_dir:h:h}
config="$project_dir/configs/qwen38_mtp_q8.json"
model='qwen3.8:27b-mtp-q8_0'
expected_digest='8a15828773037bdbb79b103ca20344c67a05251521b918a534c135ca76f1f04d'
run_id=${1:-qwen38-mtp-q8-20260827}
supplement_run=${2:-qwen38-mtp-q8-256k-20260827}
run_dir="$project_dir/runs/$run_id"
control_dir="$project_dir/runs/_automation/qwen38-week-loop"
stamp=$(date +%Y%m%d-%H%M%S)
mactop_raw="$control_dir/mactop-core-$stamp.json"
mactop_err="$control_dir/mactop-core-$stamp.stderr.log"
mactop_pid=

mkdir -p "$control_dir" "$run_dir/raw/power"

cleanup() {
  if [[ -n "$mactop_pid" ]]; then
    kill -INT "$mactop_pid" 2>/dev/null || true
    wait "$mactop_pid" 2>/dev/null || true
    mactop_pid=
  fi
  if [[ -f "$mactop_raw" ]]; then
    mv "$mactop_raw" "$run_dir/raw/power/mactop-remaining-core-$stamp.json"
    gzip -f "$run_dir/raw/power/mactop-remaining-core-$stamp.json"
  fi
  if [[ -f "$mactop_err" ]]; then
    mv "$mactop_err" "$run_dir/raw/power/mactop-remaining-core-$stamp.stderr.log"
  fi
  ollama stop "$model" >/dev/null 2>&1 || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

cd "$project_dir"

actual_digest=$(curl -fsS http://127.0.0.1:11434/api/tags \
  | jq -r --arg model "$model" '.models[] | select(.name == $model) | .digest')
if [[ "$actual_digest" != "$expected_digest" ]]; then
  print -u2 "Qwen model digest mismatch: $actual_digest"
  exit 65
fi

if pgrep -f 'run_project.zsh --backend qwen|yarn_context_eval.py run' >/dev/null 2>&1; then
  print -u2 'Another local Qwen benchmark stage is active.'
  exit 75
fi

loaded=$(curl -fsS http://127.0.0.1:11434/api/ps | jq -r '.models[].name')
unrelated=$(print -r -- "$loaded" | awk 'NF && $0 !~ /^qwen3\.8/ {print}')
if [[ -n "$unrelated" ]]; then
  print -u2 "Unrelated Ollama model is loaded: ${unrelated//$'\n'/, }"
  exit 75
fi

python3 "$script_dir/benchmark.py" --config "$config" doctor

XDG_STATE_HOME="$control_dir/mactop-state-core" \
  mactop --headless --format json --count 0 -i 1000 \
  > "$mactop_raw" 2> "$mactop_err" &
mactop_pid=$!

caffeinate -dimsu python3 "$script_dir/benchmark.py" --config "$config" run \
  --phase output,combined,reasoning,repo,stability \
  --resume --retry-failed --run-id "$run_id"

python3 "$script_dir/report.py" --run-id "$run_id" --include-run "$supplement_run"

