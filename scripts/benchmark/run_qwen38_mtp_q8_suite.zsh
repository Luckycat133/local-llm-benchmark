#!/bin/zsh
set -eu
setopt PIPE_FAIL

SCRIPT_DIR=${0:A:h}
ROOT=${SCRIPT_DIR:h:h}
CONFIG="$ROOT/configs/qwen38_mtp_q8.json"
MODEL=qwen3.8:27b-mtp-q8_0
RUN_ID=${1:-qwen38-mtp-q8-$(date +%Y%m%d-%H%M%S)}
RUN_DIR="$ROOT/runs/$RUN_ID"
QUEUE_DIR="$ROOT/runs/_qwen38-automation"
STATUS_LOG="$QUEUE_DIR/$RUN_ID.log"
SERVICE_LABEL=local.qwen38-cache
SERVICE_PLIST="$HOME/Library/LaunchAgents/$SERVICE_LABEL.plist"
SERVICE_WAS_RUNNING=0
MACTOP_PID=
MACTOP_RAW="${TMPDIR:-/tmp}/$RUN_ID-mactop.json"
MACTOP_ERR="${TMPDIR:-/tmp}/$RUN_ID-mactop.err.log"

mkdir -p "$QUEUE_DIR"

log() {
  print -r -- "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" | tee -a "$STATUS_LOG"
}

stop_mactop() {
  [[ -n "$MACTOP_PID" ]] || return 0
  kill -INT "$MACTOP_PID" 2>/dev/null || true
  wait "$MACTOP_PID" 2>/dev/null || true
  MACTOP_PID=
  if [[ -d "$RUN_DIR" ]]; then
    mkdir -p "$RUN_DIR/raw/power"
    [[ -f "$MACTOP_RAW" ]] && mv "$MACTOP_RAW" "$RUN_DIR/raw/power/mactop.json"
    [[ -f "$MACTOP_ERR" ]] && mv "$MACTOP_ERR" "$RUN_DIR/raw/power/mactop.stderr.log"
    [[ -f "$RUN_DIR/raw/power/mactop.json" ]] && gzip -f "$RUN_DIR/raw/power/mactop.json"
  fi
}

restore_services() {
  stop_mactop
  ollama stop "$MODEL" >/dev/null 2>&1 || true
  if (( SERVICE_WAS_RUNNING )) && ! launchctl print "gui/$(id -u)/$SERVICE_LABEL" >/dev/null 2>&1; then
    launchctl bootstrap "gui/$(id -u)" "$SERVICE_PLIST" >/dev/null 2>&1 || true
    log "restored $SERVICE_LABEL"
  fi
}
trap restore_services EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

wait_for_qwen_service_idle() {
  local stable=0
  local busy deferred
  while true; do
    if ! curl -fsS --max-time 5 http://127.0.0.1:11437/health >/dev/null 2>&1; then
      log "custom Qwen service is not reachable; continuing with Ollama preflight"
      return 0
    fi
    busy=$(curl -fsS --max-time 5 http://127.0.0.1:11437/slots | jq '[.[] | select(.is_processing == true)] | length')
    deferred=$(curl -fsS --max-time 5 http://127.0.0.1:11437/metrics | awk '/^llamacpp:requests_deferred / {print $2; exit}')
    deferred=${deferred:-0}
    if (( busy == 0 && deferred == 0 )); then
      (( stable += 1 ))
      log "custom Qwen queue idle check $stable/2"
      (( stable >= 2 )) && return 0
    else
      stable=0
      log "waiting for existing Qwen work: processing=$busy deferred=$deferred"
    fi
    sleep 30
  done
}

pause_custom_qwen_service() {
  if launchctl print "gui/$(id -u)/$SERVICE_LABEL" >/dev/null 2>&1; then
    SERVICE_WAS_RUNNING=1
    launchctl bootout "gui/$(id -u)/$SERVICE_LABEL"
    log "paused $SERVICE_LABEL for uncontaminated measurements"
  fi
}

unload_ollama_models() {
  local loaded non_qwen
  loaded=$(curl -fsS http://127.0.0.1:11434/api/ps | jq -r '.models[].name')
  non_qwen=$(print -r -- "$loaded" | awk 'NF && $0 !~ /^qwen3\.8/ {print}')
  if [[ -n "$non_qwen" ]]; then
    log "refusing to stop unrelated loaded models: ${non_qwen//$'\n'/, }"
    return 75
  fi
  while IFS= read -r name; do
    [[ -n "$name" ]] || continue
    ollama stop "$name"
  done <<< "$loaded"
}

run_core() {
  local phases=$1
  shift
  python3 "$SCRIPT_DIR/benchmark.py" --config "$CONFIG" run \
    --phase "$phases" "$@"
}

run_agents() {
  python3 "$SCRIPT_DIR/agent_tasks.py" --run-id "$RUN_ID" prepare
  local task
  for task in failing_test_fix rest_endpoint cross_file_flow sql_injection large_repo_change; do
    log "coding agent: $task"
    python3 "$SCRIPT_DIR/agent_tasks.py" --run-id "$RUN_ID" run \
      --task "$task" --timeout-seconds 0 \
      --command-template "$SCRIPT_DIR/run_qwen38_agent.zsh"
  done
  python3 "$SCRIPT_DIR/agent_tasks.py" --run-id "$RUN_ID" score
}

log "run_id=$RUN_ID model=$MODEL"
wait_for_qwen_service_idle
pause_custom_qwen_service
unload_ollama_models

python3 "$SCRIPT_DIR/benchmark.py" --config "$CONFIG" doctor | tee -a "$STATUS_LOG"

log "sanity check"
SANITY_DIR="$QUEUE_DIR/$RUN_ID"
mkdir -p "$SANITY_DIR"
jq -n --arg model "$MODEL" \
  '{model:$model,prompt:"只回答：QWEN38_OK",stream:false,think:false,keep_alive:0,options:{num_ctx:8192,num_predict:32,temperature:0,seed:20260827}}' \
  | curl -fsS http://127.0.0.1:11434/api/generate -H 'Content-Type: application/json' --data-binary @- \
  > "$SANITY_DIR/sanity.json"
jq -e '.done == true and (.response | length > 0)' "$SANITY_DIR/sanity.json" >/dev/null

XDG_STATE_HOME="$QUEUE_DIR/mactop-state" mactop --headless --format json --count 0 -i 1000 \
  > "$MACTOP_RAW" 2> "$MACTOP_ERR" &
MACTOP_PID=$!

log "stage 1: load, fixed-context performance, cache and retrieval"
run_core baseline,allocation,context,depth_decode,cache,aggregation --run-id "$RUN_ID"

log "stage 2: five isolated coding-agent tasks"
run_agents

log "stage 3: three one-line frontend tasks"
ollama stop "$MODEL" >/dev/null 2>&1 || true
"$ROOT/frontend-comparison/scripts/run_queue.zsh" --backend qwen

log "stage 4: long output, combined load, reasoning, repo and stability"
run_core output,combined,reasoning,repo,stability --resume --run-id "$RUN_ID"

python3 "$SCRIPT_DIR/report.py" --run-id "$RUN_ID"
log "complete: $RUN_DIR"
