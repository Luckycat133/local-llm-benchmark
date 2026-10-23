#!/bin/zsh
set -u

LOG_FILE=${1:-/tmp/deepseek-frontend-ollama-proxy.log}
CROUTER_BIN=$(command -v crouter) || exit 69
CROUTER_REAL=$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$CROUTER_BIN")
CROUTER_ROOT=${CROUTER_REAL:h:h}
PROXY="$CROUTER_ROOT/lib/ollama-heartbeat-proxy.mjs"
[[ -f "$PROXY" ]] || { print -u2 "Missing Ollama heartbeat proxy: $PROXY"; exit 69; }

CHILD_PID=
stop_watchdog() {
  trap - INT TERM
  if [[ -n "$CHILD_PID" ]]; then
    kill -TERM "$CHILD_PID" 2>/dev/null || true
    wait "$CHILD_PID" 2>/dev/null || true
  fi
  exit 0
}
trap stop_watchdog INT TERM

while true; do
  print -r -- "$(date -u +%Y-%m-%dT%H:%M:%SZ) starting $PROXY" >> "$LOG_FILE"
  OLLAMA_HEARTBEAT_INTERVAL_MS=60000 node "$PROXY" >> "$LOG_FILE" 2>&1 &
  CHILD_PID=$!
  wait "$CHILD_PID"
  rc=$?
  CHILD_PID=
  print -r -- "$(date -u +%Y-%m-%dT%H:%M:%SZ) proxy exited rc=$rc; restarting" >> "$LOG_FILE"
  sleep 1
done
