#!/bin/zsh
set -u
setopt PIPE_FAIL

SCRIPT_DIR=${0:A:h}
ROOT=${SCRIPT_DIR:h}
PWCLI=/Users/jack/.codex/skills/playwright/scripts/playwright_cli.sh
OLLAMA_LOG="$HOME/.ollama/logs/server.log"
MACTOP_STATE_ROOT="$ROOT/.mactop-state"
SCREEN_RECORDING_MODE_WAS_SET=0
[[ -n ${SCREEN_RECORDING_MODE+x} ]] && SCREEN_RECORDING_MODE_WAS_SET=1
SCREEN_RECORDING_MODE=${SCREEN_RECORDING_MODE:-screen}
if [[ ${EXTERNAL_RECORDING:-0} == 1 ]]; then
  SCREEN_RECORDING_MODE=external
fi
case "$SCREEN_RECORDING_MODE" in
  screen|external|off) ;;
  *) print -u2 "Invalid SCREEN_RECORDING_MODE: $SCREEN_RECORDING_MODE"; exit 64 ;;
esac

if [[ -z ${CLAUDE_BIN:-} ]]; then
  CLAUDE_BIN=$(command -v claude 2>/dev/null || true)
  if [[ -z "$CLAUDE_BIN" ]]; then
    claude_candidates=("$HOME"/.nvm/versions/node/*/bin/claude(N))
    (( ${#claude_candidates[@]} > 0 )) && CLAUDE_BIN=${claude_candidates[-1]}
  fi
fi
[[ -x ${CLAUDE_BIN:-} ]] || { print -u2 "Missing Claude Code binary"; exit 69; }
export CLAUDE_BIN

usage() {
  print -u2 "Usage: $0 [--dry-run] [--backend local|qwen|deepseek|bonsai] <task-id>"
}

DRY_RUN=0
BACKEND=local
RECOVERY_SOURCE=
while [[ ${1:-} == --* ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --backend) [[ $# -ge 2 ]] || { usage; exit 64; }; BACKEND=$2; shift 2 ;;
    --backend=*) BACKEND=${1#--backend=}; shift ;;
    --resume-agent-run) [[ $# -ge 2 ]] || { usage; exit 64; }; RECOVERY_SOURCE=$2; shift 2 ;;
    *) usage; exit 64 ;;
  esac
done

case "$BACKEND" in
  local)
    PROVIDER_NAME=ollama
    MODEL_NAME=deepseek-v4-flash:q8
    OLLAMA_MODEL_TAG=deepseek-v4-flash:q8
    EXPECTED_MODEL_DIGEST=
    MODEL_MANIFEST_PATH=
    MODEL_VERSION=0731
    CONTEXT_TOKENS=373760
    EFFORT=max
    RUN_FLAVOR=local-0731-q8-max
    ;;
  qwen)
    PROVIDER_NAME=ollama
    # Keep the Claude Code model string compatible with Vibe Usage pricing,
    # while loading the already-verified local Ollama tag and weights.
    MODEL_NAME=qwen3.8-27b
    OLLAMA_MODEL_TAG=qwen3.8-27b:latest
    EXPECTED_MODEL_DIGEST=8a15828773037bdbb79b103ca20344c67a05251521b918a534c135ca76f1f04d
    MODEL_MANIFEST_PATH="$HOME/.ollama/models/manifests/registry.ollama.ai/library/qwen3.8-27b/latest"
    MODEL_VERSION=qwen3.8-27b-mtp-q8
    CONTEXT_TOKENS=262144
    EFFORT=max
    RUN_FLAVOR=local-qwen38-27b-mtp-q8-max
    ;;
  deepseek)
    PROVIDER_NAME=deepseek
    MODEL_NAME=deepseek-v4-flash
    OLLAMA_MODEL_TAG=
    EXPECTED_MODEL_DIGEST=
    MODEL_MANIFEST_PATH=
    MODEL_VERSION=official-cloud
    CONTEXT_TOKENS=1000000
    EFFORT=max
    RUN_FLAVOR=cloud-flash
    ;;
  bonsai)
    PROVIDER_NAME=bonsai
    MODEL_NAME=ternary-bonsai-2-27b
    OLLAMA_MODEL_TAG=
    EXPECTED_MODEL_DIGEST=
    MODEL_MANIFEST_PATH=
    MODEL_VERSION=ternary-bonsai-2-27b-mlx-hadamard-2bit
    CONTEXT_TOKENS=262144
    EFFORT=max
    RUN_FLAVOR=local-bonsai-27b-mlx-2bit-max
    ;;
  *) usage; exit 64 ;;
esac

# Qwen / Bonsai Agent runs are data-only by default. The user can still request a
# process recording explicitly with SCREEN_RECORDING_MODE=screen.
if [[ ( "$BACKEND" == qwen || "$BACKEND" == bonsai ) && $SCREEN_RECORDING_MODE_WAS_SET -eq 0 && ${EXTERNAL_RECORDING:-0} != 1 ]]; then
  SCREEN_RECORDING_MODE=off
fi

LOCAL_BACKEND=0
[[ "$BACKEND" == local || "$BACKEND" == qwen ]] && LOCAL_BACKEND=1

TASK_ID=${1:-}
[[ -n "$TASK_ID" ]] || { usage; exit 64; }

case "$TASK_ID" in
  01-threejs-ocean) PORT=4173 ;;
  02-product-landing) PORT=4174 ;;
  03-energy-dashboard) PORT=4175 ;;
  04-one-take-worlds) PORT=4176 ;;
  05-mechanical-life-museum) PORT=4177 ;;
  06-digital-life-lab) PORT=4178 ;;
  07-droplet-city) PORT=4179 ;;
  08-dreaming-planet) PORT=4180 ;;
  *) usage; exit 64 ;;
esac

TASK_DIR="$ROOT/$TASK_ID"
STARTER="$TASK_DIR/starter"
RUBRIC="$TASK_DIR/rubric.json"
PROMPT_FILE="$STARTER/TASK.md"
TOOLS="$SCRIPT_DIR/tools"
for required in "$STARTER/package.json" "$STARTER/package-lock.json" "$STARTER/index.html" "$PROMPT_FILE" "$RUBRIC"; do
  [[ -f "$required" ]] || { print -u2 "Missing required file: $required"; exit 66; }
done
for command_name in python3 npm curl jq crouter; do
  command -v "$command_name" >/dev/null || { print -u2 "Missing command: $command_name"; exit 69; }
done
if [[ "$SCREEN_RECORDING_MODE" == screen ]]; then
  command -v screencapture >/dev/null || { print -u2 "Missing command: screencapture"; exit 69; }
fi
if (( LOCAL_BACKEND )) || [[ "$BACKEND" == bonsai ]]; then
  command -v mactop >/dev/null || { print -u2 "Missing command: mactop"; exit 69; }
fi
if (( LOCAL_BACKEND )); then
  command -v ollama >/dev/null || { print -u2 "Missing command: ollama"; exit 69; }
fi
[[ -x "$PWCLI" ]] || { print -u2 "Missing Playwright CLI: $PWCLI"; exit 69; }

if (( DRY_RUN )); then
  python3 -m json.tool "$RUBRIC" >/dev/null
  python3 -m py_compile "$TOOLS/validate_agent_run.py" "$TOOLS/evaluate_submission.py" \
    "$TOOLS/run_agent_stream.py" \
    "$TASK_DIR/../01-threejs-ocean/tools/resource_sampler.py" \
    "$TASK_DIR/../01-threejs-ocean/tools/render_claude_stream.py" \
    "$TASK_DIR/../01-threejs-ocean/tools/summarize_run.py"
  jq -n --arg task "$TASK_ID" --arg prompt "$(tr '\n' ' ' < "$PROMPT_FILE")" \
    --arg backend "$BACKEND" --arg provider "$PROVIDER_NAME" --arg model "$MODEL_NAME" \
    --arg ollama_model_tag "$OLLAMA_MODEL_TAG" --arg expected_digest "$EXPECTED_MODEL_DIGEST" \
    --arg claude_bin "$CLAUDE_BIN" \
    --arg screen_recording_mode "$SCREEN_RECORDING_MODE" \
    --arg effort "$EFFORT" --argjson context "$CONTEXT_TOKENS" --argjson port "$PORT" \
    '{dry_run:true,task:$task,backend:$backend,provider:$provider,model:$model,ollama_model_tag:$ollama_model_tag,expected_digest:$expected_digest,claude_bin:$claude_bin,screen_recording_mode:$screen_recording_mode,effort:$effort,context:$context,port:$port,prompt:$prompt,claude_session_persistence:true,vibe_usage_compatible:true,model_not_started:true}'
  exit 0
fi

LOCK_ROOT="$ROOT/.locks"
LOCK_DIR="$LOCK_ROOT/frontend-agent-exclusive"
mkdir -p "$LOCK_ROOT" "$ROOT/runs" "$ROOT/workspaces" "$MACTOP_STATE_ROOT/mactop"
if ! python3 "$ROOT/scripts/tools/frontend_lock.py" "$LOCK_DIR"; then
  print -u2 "Frontend Agent lock is active: $LOCK_DIR"
  [[ -f "$LOCK_DIR/owner.txt" ]] && print -u2 "$(<"$LOCK_DIR/owner.txt")"
  exit 75
fi
print -r -- "pid=$$ task=$TASK_ID started=$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$LOCK_DIR/owner.txt"
release_owned_lock() {
  if [[ -f "$LOCK_DIR/owner.txt" && $(<"$LOCK_DIR/owner.txt") == "pid=$$ "* ]]; then
    rm -f "$LOCK_DIR/owner.txt" "$LOCK_DIR/run.id"
    rmdir "$LOCK_DIR" 2>/dev/null || true
  fi
}
# Recovery checks below can exit before workspace cleanup is installed.
trap release_owned_lock EXIT
trap 'release_owned_lock; exit 130' INT
trap 'release_owned_lock; exit 143' TERM

RUN_ID="${TASK_ID}-${RUN_FLAVOR}-$(date +%Y%m%d-%H%M%S)"
CLAUDE_SESSION_ID=$(uuidgen | tr '[:upper:]' '[:lower:]')
CLAUDE_SESSION_NAME="benchmark-${TASK_ID}-${RUN_ID}"
print -r -- "$RUN_ID" > "$LOCK_DIR/run.id"
WORKSPACE_ARCHIVE="$ROOT/workspaces/$RUN_ID"
WORKSPACE_PARENT=
if [[ -n "$RECOVERY_SOURCE" ]]; then
  [[ "$RECOVERY_SOURCE" == "${TASK_ID}-"* && "$RECOVERY_SOURCE" != */* ]] || { print -u2 "Invalid recovery run"; exit 64; }
  RECOVERY_ARTIFACTS="$ROOT/runs/$RECOVERY_SOURCE"
  RECOVERY_ARCHIVE="$ROOT/workspaces/$RECOVERY_SOURCE"
  [[ -d "$RECOVERY_ARCHIVE" && -f "$RECOVERY_ARTIFACTS/claude-session-id.txt" ]] || { print -u2 "Recovery evidence missing"; exit 66; }
  [[ $(<"$RECOVERY_ARTIFACTS/backend.txt") == "$BACKEND" ]] || { print -u2 "Recovery backend mismatch"; exit 65; }
  CLAUDE_SESSION_ID=$(<"$RECOVERY_ARTIFACTS/claude-session-id.txt")
  WORKSPACE=$(<"$RECOVERY_ARTIFACTS/workspace-runtime-path.txt")
  [[ "$WORKSPACE" == */deepseek-frontend-${TASK_ID}.*/* && ${WORKSPACE:t} == ${TASK_ID}-* && ! -e "$WORKSPACE" ]] || { print -u2 "Original isolated recovery path unavailable"; exit 65; }
  WORKSPACE_PARENT=${WORKSPACE:h}
elif [[ ${ISOLATE_WORKSPACE:-0} == 1 ]]; then
  WORKSPACE_PARENT=$(mktemp -d "${TMPDIR:-/tmp}/deepseek-frontend-${TASK_ID}.XXXXXX")
  WORKSPACE="$WORKSPACE_PARENT/$RUN_ID"
else
  WORKSPACE="$WORKSPACE_ARCHIVE"
fi
ARTIFACTS="$ROOT/runs/$RUN_ID"
mkdir -p "$WORKSPACE" "$ARTIFACTS"

CAPTURE_PID=
POWER_PID=
MACTOP_PID=
SAMPLER_PID=
PREVIEW_PID=
AGENT_STREAM_PID=
STATUS_WRITTEN=0

stop_and_reap() {
  local pid=${1:-}
  local signal_name=${2:-TERM}
  [[ -n "$pid" ]] || return 0
  kill -"$signal_name" "$pid" 2>/dev/null || true
  local _i
  for _i in {1..40}; do
    kill -0 "$pid" 2>/dev/null || break
    sleep 0.25
  done
  if kill -0 "$pid" 2>/dev/null; then
    kill -KILL "$pid" 2>/dev/null || true
  fi
  wait "$pid" 2>/dev/null || true
}

close_playwright_session() {
  "$PWCLI" -s="$RUN_ID" close >/dev/null 2>&1 &
  local close_pid=$!
  local _i
  for _i in {1..20}; do
    kill -0 "$close_pid" 2>/dev/null || break
    sleep 0.25
  done
  if kill -0 "$close_pid" 2>/dev/null; then
    kill -TERM "$close_pid" 2>/dev/null || true
  fi
  wait "$close_pid" 2>/dev/null || true
}

cleanup() {
  stop_and_reap "$AGENT_STREAM_PID" TERM
  stop_and_reap "$SAMPLER_PID" INT
  stop_and_reap "$PREVIEW_PID" TERM
  if [[ -n "$POWER_PID" ]]; then
    sudo -n kill -INT "$POWER_PID" 2>/dev/null || true
    wait "$POWER_PID" 2>/dev/null || true
  fi
  stop_and_reap "$MACTOP_PID" INT
  # Waiting here lets the recorder flush its final fragments before the run exits.
  stop_and_reap "$CAPTURE_PID" INT
  close_playwright_session
  (( LOCAL_BACKEND )) && ollama stop "$OLLAMA_MODEL_TAG" >/dev/null 2>&1 || true
  if [[ -n "$WORKSPACE_PARENT" && -d "$WORKSPACE" ]]; then
    if [[ -e "$WORKSPACE_ARCHIVE" ]]; then
      print -u2 "Cannot archive isolated workspace; target exists: $WORKSPACE_ARCHIVE"
    else
      mv "$WORKSPACE" "$WORKSPACE_ARCHIVE"
    fi
    rmdir "$WORKSPACE_PARENT" 2>/dev/null || true
  fi
  if (( ! STATUS_WRITTEN )); then
    print -r -- "interrupted" > "$ARTIFACTS/run.status"
  fi
  release_owned_lock
}
trap cleanup EXIT
trap 'trap - EXIT; cleanup; exit 130' INT
trap 'trap - EXIT; cleanup; exit 143' TERM

if (( LOCAL_BACKEND )); then
  if ! curl -fsS --max-time 3 http://127.0.0.1:11434 >/dev/null; then
    print -u2 "Ollama is not reachable on 127.0.0.1:11434"
    exit 69
  fi
  if ! ollama list | awk 'NR > 1 {print $1}' | grep -Fx "$OLLAMA_MODEL_TAG" >/dev/null; then
    print -u2 "Model is not installed: $OLLAMA_MODEL_TAG"
    exit 69
  fi
  if [[ -n "$EXPECTED_MODEL_DIGEST" ]]; then
    [[ -f "$MODEL_MANIFEST_PATH" ]] || { print -u2 "Model manifest is missing: $MODEL_MANIFEST_PATH"; exit 69; }
    ACTUAL_MODEL_DIGEST=$(shasum -a 256 "$MODEL_MANIFEST_PATH" | awk '{print $1}')
    if [[ "$ACTUAL_MODEL_DIGEST" != "$EXPECTED_MODEL_DIGEST" ]]; then
      print -u2 "Model digest mismatch for $OLLAMA_MODEL_TAG"
      print -u2 "expected=$EXPECTED_MODEL_DIGEST actual=$ACTUAL_MODEL_DIGEST"
      exit 69
    fi
  fi
  LOADED_COUNT=$(curl -fsS http://127.0.0.1:11434/api/ps | jq '.models | length')
  if (( LOADED_COUNT > 0 )); then
    print -u2 "Refusing to contaminate the run: Ollama already has a loaded model."
    curl -fsS http://127.0.0.1:11434/api/ps | jq -r '.models[].name' >&2
    exit 75
  fi
elif [[ "$BACKEND" == bonsai ]]; then
  if ! curl -fsS --max-time 3 http://127.0.0.1:8000/v1/models >/dev/null; then
    print -u2 "PrismML MLX server is not reachable on 127.0.0.1:8000"
    exit 69
  fi
  if ! curl -fsS http://127.0.0.1:8000/v1/models | grep -q "models--ternary-bonsai-2-27b"; then
    print -u2 "Model is not loaded in PrismML MLX server: $MODEL_NAME"
    exit 69
  fi
else
  crouter list keys deepseek | grep 'deepseek-api-key.*in Keychain' >/dev/null || {
    print -u2 "DeepSeek API key is not available in Keychain"
    exit 69
  }
fi

if [[ -n "$RECOVERY_SOURCE" ]]; then
  rsync -a --exclude node_modules --exclude dist "$RECOVERY_ARCHIVE/" "$WORKSPACE/"
  print -r -- "$RECOVERY_SOURCE" > "$ARTIFACTS/recovery-source-run.txt"
else
  rsync -a --exclude node_modules --exclude dist "$STARTER/" "$WORKSPACE/"
fi
cd "$WORKSPACE"
npm ci > "$ARTIFACTS/npm-ci.log" 2>&1 || { print -u2 "npm ci failed"; exit 1; }
(cd "$STARTER" && find . -type f -not -path '*/node_modules/*' -exec shasum -a 256 {} + | sort) > "$ARTIFACTS/starter.sha256"
date -u +%Y-%m-%dT%H:%M:%SZ > "$ARTIFACTS/run.started-at"
cp "$PROMPT_FILE" "$ARTIFACTS/prompt.txt"
print -r -- "$RUN_ID" > "$ARTIFACTS/run.id"
print -r -- "$WORKSPACE" > "$ARTIFACTS/workspace-runtime-path.txt"
print -r -- "$WORKSPACE_ARCHIVE" > "$ARTIFACTS/workspace-archive-path.txt"
print -r -- "$BACKEND" > "$ARTIFACTS/backend.txt"
print -r -- "$PROVIDER_NAME" > "$ARTIFACTS/provider.txt"
print -r -- "$MODEL_NAME" > "$ARTIFACTS/model.txt"
print -r -- "$OLLAMA_MODEL_TAG" > "$ARTIFACTS/ollama-model-tag.txt"
print -r -- "$EXPECTED_MODEL_DIGEST" > "$ARTIFACTS/model-digest.txt"
print -r -- "$MODEL_VERSION" > "$ARTIFACTS/model-version.txt"
print -r -- "$EFFORT" > "$ARTIFACTS/effort.txt"
print -r -- "$CLAUDE_SESSION_ID" > "$ARTIFACTS/claude-session-id.txt"
print -r -- "$CLAUDE_SESSION_NAME" > "$ARTIFACTS/claude-session-name.txt"
crouter provider show "$PROVIDER_NAME" > "$ARTIFACTS/provider-config-redacted.txt"
if (( LOCAL_BACKEND )); then
  ollama list | awk -v model="$OLLAMA_MODEL_TAG" 'NR == 1 || $1 == model' > "$ARTIFACTS/ollama-model-list.txt"
  ollama show -v "$OLLAMA_MODEL_TAG" > "$ARTIFACTS/ollama-model-show.txt"
elif [[ "$BACKEND" == bonsai ]]; then
  curl -fsS http://127.0.0.1:8000/v1/models > "$ARTIFACTS/mlx-models.json" 2>/dev/null || true
fi
OLLAMA_LOG_OFFSET=0
(( LOCAL_BACKEND )) && [[ -f "$OLLAMA_LOG" ]] && OLLAMA_LOG_OFFSET=$(stat -f%z "$OLLAMA_LOG")

if [[ "$SCREEN_RECORDING_MODE" == external ]]; then
  print -r -- "EXTERNAL_RECORDING: system recording was confirmed before queue start." \
    > "$ARTIFACTS/screen-recording.log"
elif [[ "$SCREEN_RECORDING_MODE" == off ]]; then
  print -r -- "NOT_COLLECTED: unattended locked-session run; Claude stream, telemetry, browser screenshots and scoring remain enabled." \
    > "$ARTIFACTS/screen-recording.log"
else
  screencapture -v -D1 -C -x \
    "$ARTIFACTS/full-run-screen.mov" \
    > "$ARTIFACTS/screen-recording.log" 2>&1 &
  CAPTURE_PID=$!
  sleep 3
  if ! kill -0 "$CAPTURE_PID" 2>/dev/null; then
    print -u2 "Screen recording did not start; refusing to run an unrecorded benchmark."
    [[ -s "$ARTIFACTS/screen-recording.log" ]] && cat "$ARTIFACTS/screen-recording.log" >&2
    exit 69
  fi
fi
if sudo -n true 2>/dev/null; then
  sudo -n /usr/bin/powermetrics --sample-rate 1000 --samplers cpu_power,gpu_power,ane_power,thermal --show-plimits > "$ARTIFACTS/powermetrics.txt" 2>&1 &
  POWER_PID=$!
else
  print -r -- "NOT_COLLECTED: sudo credentials unavailable at run start." > "$ARTIFACTS/powermetrics.txt"
fi

python3 "$ROOT/01-threejs-ocean/tools/resource_sampler.py" \
  --workspace "$WORKSPACE" --output "$ARTIFACTS/resources.jsonl" \
  --summary "$ARTIFACTS/resource-summary.json" --interval 5 &
SAMPLER_PID=$!

if (( LOCAL_BACKEND )) || [[ "$BACKEND" == bonsai ]]; then
  XDG_STATE_HOME="$MACTOP_STATE_ROOT" mactop --headless --format json --count 0 -i 1000 \
    > "$ARTIFACTS/mactop.json" 2> "$ARTIFACTS/mactop.stderr.log" &
  MACTOP_PID=$!
fi

PROMPT=$(tr '\n' ' ' < "$PROMPT_FILE" | sed 's/[[:space:]]*$//')
SESSION_ARGS=(--session-id "$CLAUDE_SESSION_ID" --name "$CLAUDE_SESSION_NAME")
if [[ -n "$RECOVERY_SOURCE" ]]; then
  SESSION_ARGS=(--resume "$CLAUDE_SESSION_ID")
  PROMPT="刚才推理服务发生了外部故障，现已恢复。继续完成原任务，从现有工作区和会话断点接着做。"
  print -r -- "$PROMPT" > "$ARTIFACTS/recovery-prompt.txt"
fi
python3 "$TOOLS/run_agent_stream.py" \
  --stream "$ARTIFACTS/claude.stream.jsonl" \
  --renderer "$ROOT/01-threejs-ocean/tools/render_claude_stream.py" -- \
  crouter "$PROVIDER_NAME" "$MODEL_NAME" \
  --bare --safe-mode --effort "$EFFORT" \
  --tools Bash,Edit,Read,Glob,Grep \
  --allowedTools Bash,Edit,Read,Glob,Grep \
  --permission-mode acceptEdits \
  "${SESSION_ARGS[@]}" \
  --output-format stream-json --include-partial-messages --verbose \
  -p "$PROMPT" &
AGENT_STREAM_PID=$!
wait "$AGENT_STREAM_PID"
AGENT_RC=$?
AGENT_STREAM_PID=
print -r -- "$AGENT_RC" > "$ARTIFACTS/agent.exit-code"

CLAUDE_SESSION_FILE=$(find "$HOME/.claude/projects" -type f -name "$CLAUDE_SESSION_ID.jsonl" -print -quit 2>/dev/null || true)
if [[ -n "$CLAUDE_SESSION_FILE" ]]; then
  print -r -- "$CLAUDE_SESSION_FILE" > "$ARTIFACTS/claude-session-path.txt"
  stat -f '%z' "$CLAUDE_SESSION_FILE" > "$ARTIFACTS/claude-session-bytes.txt"
else
  print -r -- "NOT_FOUND" > "$ARTIFACTS/claude-session-path.txt"
  print -r -- "0" > "$ARTIFACTS/claude-session-bytes.txt"
fi

kill -INT "$SAMPLER_PID" 2>/dev/null || true
wait "$SAMPLER_PID" 2>/dev/null || true
SAMPLER_PID=
if [[ -n "$MACTOP_PID" ]]; then
  kill -INT "$MACTOP_PID" 2>/dev/null || true
  wait "$MACTOP_PID" 2>/dev/null || true
  MACTOP_PID=
fi
if (( LOCAL_BACKEND )) && [[ -f "$OLLAMA_LOG" ]]; then
  tail -c +$((OLLAMA_LOG_OFFSET + 1)) "$OLLAMA_LOG" > "$ARTIFACTS/ollama-server-delta.log"
fi

python3 "$TOOLS/validate_agent_run.py" \
  --stream "$ARTIFACTS/claude.stream.jsonl" --starter "$STARTER" \
  --workspace "$WORKSPACE" --model "$MODEL_NAME" \
  --output "$ARTIFACTS/agent-validation.json" \
  > "$ARTIFACTS/agent-validation.txt"
VALID_RC=$?
if (( AGENT_RC != 0 || VALID_RC != 0 )); then
  print -r -- "invalid_agent_run" > "$ARTIFACTS/run.status"
  STATUS_WRITTEN=1
  date -u +%Y-%m-%dT%H:%M:%SZ > "$ARTIFACTS/run.completed-at"
  python3 "$ROOT/01-threejs-ocean/tools/summarize_run.py" --artifacts "$ARTIFACTS" > "$ARTIFACTS/run-summary.txt"
  exit 2
fi

npm run build > "$ARTIFACTS/build.log" 2>&1
BUILD_RC=$?
print -r -- "$BUILD_RC" > "$ARTIFACTS/build.exit-code"
if (( BUILD_RC == 0 )); then
  npm run preview -- --host 127.0.0.1 --port "$PORT" > "$ARTIFACTS/preview.log" 2>&1 &
  PREVIEW_PID=$!
  for _ in {1..60}; do
    curl -fsS "http://127.0.0.1:$PORT" >/dev/null 2>&1 && break
    sleep 1
  done
  "$PWCLI" -s="$RUN_ID" open "http://127.0.0.1:$PORT" --headed > "$ARTIFACTS/playwright.log" 2>&1
  "$PWCLI" -s="$RUN_ID" resize 1440 900 >> "$ARTIFACTS/playwright.log" 2>&1
  "$PWCLI" -s="$RUN_ID" snapshot > "$ARTIFACTS/desktop.snapshot.txt" 2>&1
  "$PWCLI" -s="$RUN_ID" console > "$ARTIFACTS/console.txt" 2>&1
  "$PWCLI" -s="$RUN_ID" --raw eval "() => JSON.stringify({title:document.title,canvasCount:document.querySelectorAll('canvas').length,canvasRects:[...document.querySelectorAll('canvas')].map(c=>{const r=c.getBoundingClientRect();return {left:r.left,top:r.top,right:r.right,bottom:r.bottom,width:r.width,height:r.height}}),buttonCount:document.querySelectorAll('button,[role=button]').length,inputCount:document.querySelectorAll('input,select').length,bodyText:document.body.innerText.slice(0,4000),viewport:{width:innerWidth,height:innerHeight},scrollWidth:document.documentElement.scrollWidth,scrollHeight:document.documentElement.scrollHeight})" > "$ARTIFACTS/desktop-page-facts.json" 2>&1
  "$PWCLI" -s="$RUN_ID" screenshot --filename "$ARTIFACTS/desktop-1440x900.png" >> "$ARTIFACTS/playwright.log" 2>&1
  "$PWCLI" -s="$RUN_ID" --raw eval "() => {scrollTo(0, document.documentElement.scrollHeight * 0.45); return scrollY}" >> "$ARTIFACTS/playwright.log" 2>&1
  sleep 2
  "$PWCLI" -s="$RUN_ID" screenshot --filename "$ARTIFACTS/desktop-mid-scroll.png" >> "$ARTIFACTS/playwright.log" 2>&1
  "$PWCLI" -s="$RUN_ID" --raw eval "() => {scrollTo(0, document.documentElement.scrollHeight); return scrollY}" >> "$ARTIFACTS/playwright.log" 2>&1
  sleep 2
  "$PWCLI" -s="$RUN_ID" screenshot --filename "$ARTIFACTS/desktop-end-scroll.png" >> "$ARTIFACTS/playwright.log" 2>&1
  "$PWCLI" -s="$RUN_ID" --raw eval "() => {scrollTo(0, 0); return scrollY}" >> "$ARTIFACTS/playwright.log" 2>&1
  "$PWCLI" -s="$RUN_ID" resize 390 844 >> "$ARTIFACTS/playwright.log" 2>&1
  "$PWCLI" -s="$RUN_ID" --raw eval "() => JSON.stringify({canvasCount:document.querySelectorAll('canvas').length,canvasRects:[...document.querySelectorAll('canvas')].map(c=>{const r=c.getBoundingClientRect();return {left:r.left,top:r.top,right:r.right,bottom:r.bottom,width:r.width,height:r.height}}),buttonCount:document.querySelectorAll('button,[role=button]').length,inputCount:document.querySelectorAll('input,select').length,viewport:{width:innerWidth,height:innerHeight},scrollWidth:document.documentElement.scrollWidth,scrollHeight:document.documentElement.scrollHeight})" > "$ARTIFACTS/mobile-page-facts.json" 2>&1
  "$PWCLI" -s="$RUN_ID" screenshot --filename "$ARTIFACTS/mobile-390x844.png" >> "$ARTIFACTS/playwright.log" 2>&1
  "$PWCLI" -s="$RUN_ID" --raw eval "() => {scrollTo(0, document.documentElement.scrollHeight * 0.45); return scrollY}" >> "$ARTIFACTS/playwright.log" 2>&1
  sleep 2
  "$PWCLI" -s="$RUN_ID" screenshot --filename "$ARTIFACTS/mobile-mid-scroll.png" >> "$ARTIFACTS/playwright.log" 2>&1
fi

python3 "$TOOLS/evaluate_submission.py" --workspace "$WORKSPACE" \
  --artifacts "$ARTIFACTS" --rubric "$RUBRIC" > "$ARTIFACTS/scorecard.txt"
python3 "$ROOT/01-threejs-ocean/tools/summarize_run.py" --artifacts "$ARTIFACTS" > "$ARTIFACTS/run-summary.txt"
date -u +%Y-%m-%dT%H:%M:%SZ > "$ARTIFACTS/run.completed-at"
print -r -- "completed" > "$ARTIFACTS/run.status"
STATUS_WRITTEN=1
exit "$BUILD_RC"
