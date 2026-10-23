#!/bin/zsh
set -euo pipefail

ROOT="${0:A:h:h:h}"
PYTHON="/Users/jack/.local/share/uv/tools/mlx-lm/bin/python"
CONTROL="$ROOT/runs/_qwen38-mlx-yarn"
PID_PATH="$CONTROL/queue.pid"
LOG_PATH="$CONTROL/queue.log"
LABEL="com.openai.local-llm-benchmark.qwen38-mlx-yarn"
DOMAIN="gui/$(id -u)"
PLIST="$ROOT/scripts/benchmark/$LABEL.plist"

mkdir -p "$CONTROL"

case "${1:-start}" in
  start|resume)
    if [[ -f "$PID_PATH" ]]; then
      existing_pid="$(<"$PID_PATH")"
      existing_command="$(ps -p "$existing_pid" -o command= 2>/dev/null || true)"
      if [[ "$existing_command" == *"mlx_yarn_queue.py"* ]]; then
        echo "YaRN queue already active: PID $existing_pid"
        exit 0
      fi
      rm -f "$PID_PATH"
    fi
    launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
    launchctl bootstrap "$DOMAIN" "$PLIST"
    sleep 1
    if [[ -f "$PID_PATH" ]] && kill -0 "$(<"$PID_PATH")" 2>/dev/null; then
      echo "started YaRN queue as PID $(<"$PID_PATH")"
    else
      echo "YaRN queue failed to start; inspect $LOG_PATH" >&2
      exit 1
    fi
    ;;
  stop)
    "$PYTHON" "$ROOT/scripts/benchmark/mlx_yarn_queue.py" stop || true
    if [[ -f "$PID_PATH" ]]; then
      stopping_pid="$(<"$PID_PATH")"
      for _ in {1..30}; do
        kill -0 "$stopping_pid" 2>/dev/null || break
        sleep 1
      done
    fi
    launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
    launchctl remove "$LABEL" 2>/dev/null || true
    echo "stopped YaRN queue and removed launchd job $LABEL"
    ;;
  status)
    "$PYTHON" "$ROOT/scripts/benchmark/mlx_yarn_queue.py" status
    ;;
  *)
    echo "usage: $0 {start|resume|stop|status}" >&2
    exit 2
    ;;
esac
