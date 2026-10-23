#!/bin/zsh
set -u

SCRIPT_DIR=${0:A:h}
ROOT=${SCRIPT_DIR:h}
CONTROL_DIR="$ROOT/runs/_queue"
STOP_AFTER_CURRENT_FILE="$CONTROL_DIR/stop-after-current"
DRY_ARG=
BACKEND=local
PROXY_WATCHDOG_PID=
while [[ ${1:-} == --* ]]; do
  case "$1" in
    --dry-run) DRY_ARG=--dry-run; shift ;;
    --backend) [[ $# -ge 2 ]] || { print -u2 'Missing --backend value'; exit 64; }; BACKEND=$2; shift 2 ;;
    --backend=*) BACKEND=${1#--backend=}; shift ;;
    *) print -u2 "Unknown option: $1"; exit 64 ;;
  esac
done

TASKS=("$@")
if (( ${#TASKS[@]} == 0 )); then
  TASKS=(01-threejs-ocean 02-product-landing 03-energy-dashboard)
fi

cleanup_queue() {
  if [[ -n "$PROXY_WATCHDOG_PID" ]]; then
    kill -TERM "$PROXY_WATCHDOG_PID" 2>/dev/null || true
    wait "$PROXY_WATCHDOG_PID" 2>/dev/null || true
  fi
}
trap cleanup_queue EXIT INT TERM

if [[ ( "$BACKEND" == local || "$BACKEND" == qwen ) && -z "$DRY_ARG" ]]; then
  if /usr/sbin/lsof -nP -iTCP:11435 -sTCP:LISTEN >/dev/null 2>&1; then
    print -u2 "Refusing to use an externally owned port-11435 proxy. Stop it before starting this queue."
    exit 75
  fi
  mkdir -p "$ROOT/runs/_queue"
  : > "$ROOT/runs/_queue/queue-ollama-proxy.log"
  "$SCRIPT_DIR/tools/ollama_proxy_watchdog.zsh" "$ROOT/runs/_queue/queue-ollama-proxy.log" &
  PROXY_WATCHDOG_PID=$!
  proxy_ready=0
  for _ in {1..30}; do
    if curl -fsS --max-time 1 http://127.0.0.1:11435/health 2>/dev/null | grep -q crouter-ollama-heartbeat; then
      proxy_ready=1
      break
    fi
    sleep 0.2
  done
  if (( ! proxy_ready )); then
    print -u2 "Queue-owned Ollama heartbeat proxy failed to start."
    exit 69
  fi
fi

for task_id in "${TASKS[@]}"; do
  if [[ -f "$STOP_AFTER_CURRENT_FILE" ]]; then
    print -r -- "Queue pause requested before $task_id; no new task started."
    exit 0
  fi
  print -r -- "==> $task_id"
  "$SCRIPT_DIR/run_project.zsh" ${DRY_ARG:+$DRY_ARG} --backend "$BACKEND" "$task_id"
  rc=$?
  if (( rc != 0 )); then
    print -u2 -- "Queue stopped at $task_id (exit $rc). Later tasks were not started."
    exit "$rc"
  fi
  if [[ -f "$STOP_AFTER_CURRENT_FILE" ]]; then
    print -r -- "Queue pause requested after $task_id; later tasks were not started."
    exit 0
  fi
done

print -r -- "All requested tasks completed."
