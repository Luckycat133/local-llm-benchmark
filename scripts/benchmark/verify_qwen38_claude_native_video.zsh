#!/bin/zsh
set -euo pipefail

ROOT=/Users/Shared/projects/local-llm-benchmark
RUN_DIR="$ROOT/runs/qwen38-mlx-8bit-multimodal-20260911/claude-code-native-video-e2e"
VIDEO="$RUN_DIR/red-green-blue.mp4"
EVIDENCE="$RUN_DIR/native-video-call.json"
RESPONSE="$RUN_DIR/claude-response.json"

hour=$(date +%H)
if (( 10#$hour < 9 || 10#$hour >= 21 )); then
  print -u2 "outside daytime window 09:00-21:00"
  exit 4
fi
if pgrep -f 'mlx_four_point_eval.py|mlx_yarn_queue.py' >/dev/null; then
  print -u2 "long-context benchmark is active; native-video verification deferred"
  exit 4
fi
pgrep -f 'mlx_vlm.server.*Qwen3.8-27B-8bit' >/dev/null || {
  print -u2 "Qwen3.8 MLX-VLM service is not active"
  exit 3
}

mkdir -p "$RUN_DIR"
if [[ ! -f "$VIDEO" ]]; then
  ffmpeg -hide_banner -loglevel error -y \
    -f lavfi -i 'color=c=red:s=640x360:d=2:r=2' \
    -f lavfi -i 'color=c=green:s=640x360:d=2:r=2' \
    -f lavfi -i 'color=c=blue:s=640x360:d=2:r=2' \
    -filter_complex '[0:v][1:v][2:v]concat=n=3:v=1:a=0,format=yuv420p[v]' \
    -map '[v]' "$VIDEO"
fi

cd "$ROOT"
prompt="Inspect this video visually: $VIDEO . Follow the qwen-video-inspection workflow and use its native MLX-VLM video bridge, not the storyboard fallback. Pass --evidence $EVIDENCE to the native analyzer. Return only the three full-screen colors in chronological order separated by |."
crouter ollama qwen3.8-27b -p "$prompt" --output-format json >"$RESPONSE"

python3 - "$RESPONSE" "$EVIDENCE" "$RUN_DIR/scorecard.json" <<'PY'
import json
import pathlib
import sys

response_path, evidence_path, score_path = map(pathlib.Path, sys.argv[1:])
response_text = response_path.read_text(encoding="utf-8").lower()
evidence = json.loads(evidence_path.read_text(encoding="utf-8")) if evidence_path.exists() else {}
checks = {
    "claude_code_video_answer": all(value in response_text for value in ("red", "green", "blue"))
    and response_text.index("red") < response_text.index("green") < response_text.index("blue"),
    "native_video_transport": evidence.get("status") == "success"
    and evidence.get("transport") == "video_url",
    "terminal_usage": bool(evidence.get("usage")),
}
score_path.write_text(
    json.dumps({"checks": checks, "passed": all(checks.values())}, indent=2) + "\n",
    encoding="utf-8",
)
print(json.dumps(checks, indent=2))
raise SystemExit(0 if all(checks.values()) else 1)
PY
