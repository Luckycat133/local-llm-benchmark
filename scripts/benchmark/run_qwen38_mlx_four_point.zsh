#!/bin/zsh
set -euo pipefail

ROOT="${0:A:h:h:h}"
PYTHON="/Users/jack/.local/share/uv/tools/mlx-lm/bin/python"
RUN_ID="${QWEN38_MLX_RUN_ID:-qwen38-mlx-8bit-four-point-20260906}"
CONTROL_DIR="$ROOT/runs/_qwen38-mlx-four-point"
LOG_PATH="$CONTROL_DIR/$RUN_ID.log"
PID_PATH="$CONTROL_DIR/$RUN_ID.pid"
JOB_LABEL="com.openai.local-llm-benchmark.qwen38-mlx-four-point"

mkdir -p "$CONTROL_DIR"

case "${1:-start}" in
  start|resume)
    if [[ -f "$PID_PATH" ]]; then
      existing_pid="$(<"$PID_PATH")"
      existing_command="$(ps -p "$existing_pid" -o command= 2>/dev/null || true)"
      if [[ "$existing_command" == *"mlx_four_point_eval.py"* && "$existing_command" == *"$RUN_ID"* ]]; then
        echo "runner already active: PID $existing_pid"
        exit 0
      fi
      rm -f "$PID_PATH"
    fi
    resume_flag=()
    if [[ "${1:-start}" == resume || -d "$ROOT/runs/$RUN_ID" ]]; then
      resume_flag=(--resume)
    fi
    launchctl remove "$JOB_LABEL" 2>/dev/null || true
    launchctl submit -l "$JOB_LABEL" -o "$LOG_PATH" -e "$LOG_PATH" -- \
      "$PYTHON" "$ROOT/scripts/benchmark/mlx_four_point_eval.py" run \
      --run-id "$RUN_ID" "${resume_flag[@]}"
    sleep 1
    if [[ -f "$PID_PATH" ]] && kill -0 "$(<"$PID_PATH")" 2>/dev/null; then
      echo "started $RUN_ID as PID $(<"$PID_PATH"); log=$LOG_PATH"
    else
      echo "launchd submitted $RUN_ID; inspect $LOG_PATH if PID does not appear" >&2
    fi
    ;;
  stop)
    "$PYTHON" "$ROOT/scripts/benchmark/mlx_four_point_eval.py" stop --run-id "$RUN_ID" || true
    if [[ -f "$PID_PATH" ]]; then
      stopping_pid="$(<"$PID_PATH")"
      for _ in {1..30}; do
        kill -0 "$stopping_pid" 2>/dev/null || break
        sleep 1
      done
    fi
    launchctl remove "$JOB_LABEL" 2>/dev/null || true
    echo "stopped $RUN_ID and removed launchd job $JOB_LABEL"
    ;;
  status)
    "$PYTHON" "$ROOT/scripts/benchmark/mlx_four_point_eval.py" status --run-id "$RUN_ID"
    ;;
  doctor|plan)
    "$PYTHON" "$ROOT/scripts/benchmark/mlx_four_point_eval.py" "$1" --run-id "$RUN_ID"
    ;;
  *)
    echo "usage: $0 {start|resume|stop|status|doctor|plan}" >&2
    exit 2
    ;;
esac
