#!/bin/zsh
set -u
setopt PIPE_FAIL

SCRIPT_DIR=${0:A:h}
ROOT=${SCRIPT_DIR:h}
if (( $# == 1 )); then
  TASK_ID=01-threejs-ocean
  RUN_ID=$1
elif (( $# == 2 )); then
  TASK_ID=$1
  RUN_ID=$2
else
  print -u2 "Usage: run_visible_threejs.zsh [TASK_ID] RUN_ID"
  exit 64
fi
TASK_DIR="$ROOT/$TASK_ID"
STARTER="$TASK_DIR/starter"
WORKSPACE="$ROOT/workspaces/$RUN_ID"
ARTIFACTS="$ROOT/runs/$RUN_ID"
TOOLS="$SCRIPT_DIR/tools"
PROMPT_FILE="$TASK_DIR/prompt.txt"
[[ -f "$PROMPT_FILE" ]] || { print -u2 "Missing prompt file: $PROMPT_FILE"; exit 66; }
MODEL_NAME=deepseek-v4-flash:q8
CONTEXT_TOKENS=373760
PWCLI=${HOME}/.codex/skills/playwright/scripts/playwright_cli.sh
OLLAMA_LOG=${HOME}/.ollama/logs/server.log
STATE_ROOT="$ROOT/.mactop-state"
LOCK_DIR="$ROOT/.locks/ollama-exclusive"

mkdir -p "$ROOT/.locks"
if ! mkdir "$LOCK_DIR" 2>/dev/null; then
  print -u2 "Another local-model run owns $LOCK_DIR"
  exit 75
fi
print -r -- "pid=$$ run=$RUN_ID started=$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$LOCK_DIR/owner.txt"

# Ensure dependency/setup failures before the full cleanup trap is installed do
# not leave a stale exclusivity lock that blocks the next uncontaminated run.
early_cleanup() {
  rm -f "$LOCK_DIR/owner.txt"
  rmdir "$LOCK_DIR" 2>/dev/null || true
}
trap early_cleanup EXIT INT TERM

mkdir -p "$WORKSPACE" "$ARTIFACTS" "$STATE_ROOT/mactop"
rsync -a --exclude node_modules --exclude dist "$STARTER/" "$WORKSPACE/"
cd "$WORKSPACE"
npm ci > "$ARTIFACTS/npm-ci.log" 2>&1 || exit 1
(cd "$STARTER" && find . -type f -not -path '*/node_modules/*' -exec shasum -a 256 {} + | sort) > "$ARTIFACTS/starter.sha256"
cp "$PROMPT_FILE" "$ARTIFACTS/prompt.txt"
date -u +%Y-%m-%dT%H:%M:%SZ > "$ARTIFACTS/run.started-at"
print -r -- "$RUN_ID" > "$ARTIFACTS/run.id"

OLLAMA_LOG_OFFSET=0
[[ -f "$OLLAMA_LOG" ]] && OLLAMA_LOG_OFFSET=$(stat -f%z "$OLLAMA_LOG")
SAMPLER_PID=
MACTOP_PID=
PREVIEW_PID=
STATUS_WRITTEN=0

stop_pid_file() {
  local signal=$1
  local file=$2
  local pid
  [[ -f "$file" ]] || return 0
  pid=$(<"$file")
  [[ "$pid" == <-> ]] || return 0
  kill -"$signal" "$pid" 2>/dev/null || true
}

cleanup() {
  [[ -n "$SAMPLER_PID" ]] && kill -INT "$SAMPLER_PID" 2>/dev/null || true
  [[ -n "$MACTOP_PID" ]] && kill -INT "$MACTOP_PID" 2>/dev/null || true
  [[ -n "$PREVIEW_PID" ]] && kill "$PREVIEW_PID" 2>/dev/null || true
  stop_pid_file INT "$ARTIFACTS/capture-claude.pid"
  stop_pid_file INT "$ARTIFACTS/capture-mactop.pid"
  stop_pid_file TERM "$ARTIFACTS/mactop-ui.pid"
  "$PWCLI" -s="$RUN_ID" close >/dev/null 2>&1 || true
  ollama stop "$MODEL_NAME" >/dev/null 2>&1 || true
  rm -f "$LOCK_DIR/owner.txt"
  rmdir "$LOCK_DIR" 2>/dev/null || true
  if (( ! STATUS_WRITTEN )); then
    print -r -- interrupted > "$ARTIFACTS/run.status"
  fi
}
trap cleanup EXIT INT TERM

if ! curl -fsS --max-time 3 http://127.0.0.1:11434 >/dev/null; then
  print -u2 "Ollama is not reachable."
  exit 69
fi
if [[ $(curl -fsS http://127.0.0.1:11434/api/ps | jq '.models | length') != 0 ]]; then
  print -u2 "Ollama already has a loaded model; refusing a contaminated run."
  exit 75
fi

PROMPT=$(tr '\n' ' ' < "$PROMPT_FILE" | sed 's/[[:space:]]*$//')
print -P "%F{cyan}DeepSeek V4 Flash Q8 · $TASK_ID%f"
print -P "%F{yellow}Prompt:%f $PROMPT"
print -P "%F{yellow}Claude Code:%f effort=max · no artificial timeout"
print -P "%F{yellow}Waiting for focused recording and mactop capture...%f"
while [[ ! -f "$ARTIFACTS/recording.ready" ]]; do
  sleep 0.2
done

python3 "$TASK_DIR/tools/resource_sampler.py" \
  --workspace "$WORKSPACE" --output "$ARTIFACTS/resources.jsonl" \
  --summary "$ARTIFACTS/resource-summary.json" --interval 5 &
SAMPLER_PID=$!

XDG_STATE_HOME="$STATE_ROOT" mactop --headless --format json --count 0 -i 1000 \
  > "$ARTIFACTS/mactop.json" 2> "$ARTIFACTS/mactop.stderr.log" &
MACTOP_PID=$!

print -P "%F{green}Recording active. Starting Claude Code CLI now.%f"
/usr/bin/script -q "$ARTIFACTS/claude-terminal.log" /usr/bin/env \
  MODEL="$MODEL_NAME" \
  MODEL_SUBAGENT="$MODEL_NAME" \
  CLAUDE_CODE_SUBAGENT_MODEL="$MODEL_NAME" \
  CLAUDE_CODE_MAX_CONTEXT_TOKENS="$CONTEXT_TOKENS" \
  API_TIMEOUT_MS=1800000 \
  CLAUDE_STREAM_IDLE_TIMEOUT_MS=1800000 \
  CLAUDE_BYTE_STREAM_IDLE_TIMEOUT_MS=1800000 \
  claude-ollama "$MODEL_NAME" \
  --bare --safe-mode --effort max \
  --tools Bash,Edit,Read,Glob,Grep \
  --allowedTools Bash,Edit,Read,Glob,Grep \
  --permission-mode acceptEdits \
  "$PROMPT"
AGENT_RC=$?
print -r -- "$AGENT_RC" > "$ARTIFACTS/agent.exit-code"

kill -INT "$SAMPLER_PID" 2>/dev/null || true
wait "$SAMPLER_PID" 2>/dev/null || true
SAMPLER_PID=
kill -INT "$MACTOP_PID" 2>/dev/null || true
wait "$MACTOP_PID" 2>/dev/null || true
MACTOP_PID=
stop_pid_file INT "$ARTIFACTS/capture-claude.pid"
stop_pid_file INT "$ARTIFACTS/capture-mactop.pid"
stop_pid_file TERM "$ARTIFACTS/mactop-ui.pid"

if [[ -f "$OLLAMA_LOG" ]]; then
  tail -c +$((OLLAMA_LOG_OFFSET + 1)) "$OLLAMA_LOG" > "$ARTIFACTS/ollama-server-delta.log"
fi

if (( AGENT_RC != 0 )); then
  date -u +%Y-%m-%dT%H:%M:%SZ > "$ARTIFACTS/run.completed-at"
  print -r -- invalid_agent_run > "$ARTIFACTS/run.status"
  STATUS_WRITTEN=1
  print -P "%F{red}Claude Code exited with $AGENT_RC; build and scoring were skipped.%f"
  exit "$AGENT_RC"
fi

print -P "%F{cyan}Claude Code exited. Running independent build and browser checks.%f"
npm run build > "$ARTIFACTS/build.log" 2>&1
BUILD_RC=$?
print -r -- "$BUILD_RC" > "$ARTIFACTS/build.exit-code"
if (( BUILD_RC == 0 )); then
  npm run preview -- --host 127.0.0.1 --port 4173 > "$ARTIFACTS/preview.log" 2>&1 &
  PREVIEW_PID=$!
  for _ in {1..60}; do
    curl -fsS http://127.0.0.1:4173 >/dev/null 2>&1 && break
    sleep 1
  done
  "$PWCLI" -s="$RUN_ID" open http://127.0.0.1:4173 --headed > "$ARTIFACTS/playwright.log" 2>&1
  "$PWCLI" -s="$RUN_ID" resize 1440 900 >> "$ARTIFACTS/playwright.log" 2>&1
  "$PWCLI" -s="$RUN_ID" snapshot > "$ARTIFACTS/desktop.snapshot.txt" 2>&1
  "$PWCLI" -s="$RUN_ID" console > "$ARTIFACTS/console.txt" 2>&1
  "$PWCLI" -s="$RUN_ID" --raw eval "() => JSON.stringify({title:document.title,canvasCount:document.querySelectorAll('canvas').length,canvasRects:[...document.querySelectorAll('canvas')].map(c=>c.getBoundingClientRect().toJSON()),viewport:{width:innerWidth,height:innerHeight},scrollWidth:document.documentElement.scrollWidth,scrollHeight:document.documentElement.scrollHeight,bodyScrollHeight:document.body.scrollHeight})" > "$ARTIFACTS/desktop-page-facts.json" 2>&1
  "$PWCLI" -s="$RUN_ID" screenshot --filename "$ARTIFACTS/desktop-1440x900.png" >> "$ARTIFACTS/playwright.log" 2>&1
  "$PWCLI" -s="$RUN_ID" resize 390 844 >> "$ARTIFACTS/playwright.log" 2>&1
  "$PWCLI" -s="$RUN_ID" --raw eval "() => JSON.stringify({canvasCount:document.querySelectorAll('canvas').length,canvasRects:[...document.querySelectorAll('canvas')].map(c=>c.getBoundingClientRect().toJSON()),viewport:{width:innerWidth,height:innerHeight},scrollWidth:document.documentElement.scrollWidth,scrollHeight:document.documentElement.scrollHeight,bodyScrollHeight:document.body.scrollHeight})" > "$ARTIFACTS/mobile-page-facts.json" 2>&1
  "$PWCLI" -s="$RUN_ID" screenshot --filename "$ARTIFACTS/mobile-390x844.png" >> "$ARTIFACTS/playwright.log" 2>&1
fi

python3 "$TOOLS/evaluate_submission.py" --workspace "$WORKSPACE" \
  --artifacts "$ARTIFACTS" --rubric "$TASK_DIR/rubric.json" > "$ARTIFACTS/scorecard.txt"
date -u +%Y-%m-%dT%H:%M:%SZ > "$ARTIFACTS/run.completed-at"
if (( AGENT_RC == 0 && BUILD_RC == 0 )); then
  print -r -- completed > "$ARTIFACTS/run.status"
else
  print -r -- failed > "$ARTIFACTS/run.status"
fi
STATUS_WRITTEN=1
print -P "%F{green}Run finished:%f $ARTIFACTS"
exit "$BUILD_RC"
