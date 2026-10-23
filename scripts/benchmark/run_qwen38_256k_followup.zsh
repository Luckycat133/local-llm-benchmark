#!/bin/zsh
set -eu
setopt PIPE_FAIL

SCRIPT_DIR=${0:A:h}
ROOT=${SCRIPT_DIR:h:h}
CONFIG="$ROOT/configs/qwen38_mtp_q8_256k.json"
MODEL=qwen3.8:27b-mtp-q8_0
MAIN_PID=${1:?main suite pid is required}
MAIN_RUN=${2:-qwen38-mtp-q8-20260827}
RUN_ID=${3:-qwen38-mtp-q8-256k-20260827}
RUN_DIR="$ROOT/runs/$RUN_ID"
LOG_DIR="$ROOT/runs/_qwen38-automation"
LOG_FILE="$LOG_DIR/$RUN_ID.log"
SERVICE_LABEL=local.qwen38-cache
SERVICE_PLIST="$HOME/Library/LaunchAgents/$SERVICE_LABEL.plist"
SERVICE_WAS_RUNNING=0
MACTOP_PID=
MACTOP_RAW="${TMPDIR:-/tmp}/$RUN_ID-mactop.json"
MACTOP_ERR="${TMPDIR:-/tmp}/$RUN_ID-mactop.err.log"

mkdir -p "$LOG_DIR"

log() {
  print -r -- "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" | tee -a "$LOG_FILE"
}

cleanup() {
  if [[ -n "$MACTOP_PID" ]]; then
    kill -INT "$MACTOP_PID" 2>/dev/null || true
    wait "$MACTOP_PID" 2>/dev/null || true
    MACTOP_PID=
  fi
  if [[ -d "$RUN_DIR" ]]; then
    mkdir -p "$RUN_DIR/raw/power"
    [[ -f "$MACTOP_RAW" ]] && mv "$MACTOP_RAW" "$RUN_DIR/raw/power/mactop.json"
    [[ -f "$MACTOP_ERR" ]] && mv "$MACTOP_ERR" "$RUN_DIR/raw/power/mactop.stderr.log"
    [[ -f "$RUN_DIR/raw/power/mactop.json" ]] && gzip -f "$RUN_DIR/raw/power/mactop.json"
  fi
  ollama stop "$MODEL" >/dev/null 2>&1 || true
  if (( SERVICE_WAS_RUNNING )) && ! launchctl print "gui/$(id -u)/$SERVICE_LABEL" >/dev/null 2>&1; then
    launchctl bootstrap "gui/$(id -u)" "$SERVICE_PLIST" >/dev/null 2>&1 || true
    log "restored $SERVICE_LABEL"
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

log "waiting for main suite pid=$MAIN_PID run=$MAIN_RUN"
while kill -0 "$MAIN_PID" 2>/dev/null; do
  sleep 30
done

while pgrep -f 'benchmark.py.*qwen38|agent_tasks.py.*qwen38|run_queue.zsh.*qwen' >/dev/null 2>&1; do
  log "waiting for remaining Qwen benchmark process"
  sleep 30
done

stable=0
while curl -fsS --max-time 5 http://127.0.0.1:11437/health >/dev/null 2>&1; do
  busy=$(curl -fsS --max-time 5 http://127.0.0.1:11437/slots | jq '[.[] | select(.is_processing == true)] | length')
  deferred=$(curl -fsS --max-time 5 http://127.0.0.1:11437/metrics | awk '/^llamacpp:requests_deferred / {print $2; exit}')
  deferred=${deferred:-0}
  if (( busy == 0 && deferred == 0 )); then
    (( stable += 1 ))
    (( stable >= 2 )) && break
  else
    stable=0
    log "waiting for custom Qwen queue: processing=$busy deferred=$deferred"
  fi
  sleep 30
done

if launchctl print "gui/$(id -u)/$SERVICE_LABEL" >/dev/null 2>&1; then
  SERVICE_WAS_RUNNING=1
  launchctl bootout "gui/$(id -u)/$SERVICE_LABEL"
  log "paused $SERVICE_LABEL"
fi

loaded=$(curl -fsS http://127.0.0.1:11434/api/ps | jq -r '.models[].name')
non_qwen=$(print -r -- "$loaded" | awk 'NF && $0 !~ /^qwen3\.8/ {print}')
[[ -z "$non_qwen" ]] || { log "unrelated model loaded: ${non_qwen//$'\n'/, }"; exit 75; }
while IFS= read -r name; do
  [[ -n "$name" ]] || continue
  ollama stop "$name"
done <<< "$loaded"

python3 "$SCRIPT_DIR/benchmark.py" --config "$CONFIG" doctor | tee -a "$LOG_FILE"

SANITY_DIR="$LOG_DIR/$RUN_ID"
mkdir -p "$SANITY_DIR"
jq -n --arg model "$MODEL" \
  '{model:$model,prompt:"只回答：QWEN38_256K_OK",stream:false,think:false,keep_alive:0,options:{num_ctx:8192,num_predict:32,temperature:0,seed:20260827}}' \
  | curl -fsS http://127.0.0.1:11434/api/generate -H 'Content-Type: application/json' --data-binary @- \
  > "$SANITY_DIR/sanity.json"
jq -e '.done == true and (.response | length > 0)' "$SANITY_DIR/sanity.json" >/dev/null

XDG_STATE_HOME="$LOG_DIR/mactop-state-256k" mactop --headless --format json --count 0 -i 1000 \
  > "$MACTOP_RAW" 2> "$MACTOP_ERR" &
MACTOP_PID=$!

log "starting fixed 256K-context follow-up"
python3 "$SCRIPT_DIR/benchmark.py" --config "$CONFIG" run \
  --phase allocation,context,depth_decode,cache,aggregation --run-id "$RUN_ID"
python3 "$SCRIPT_DIR/report.py" --run-id "$RUN_ID"
python3 "$SCRIPT_DIR/report.py" --run-id "$MAIN_RUN" --include-run "$RUN_ID" || true
log "complete: $RUN_DIR"
