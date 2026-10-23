#!/bin/zsh
set -euo pipefail

ROOT=/Users/Shared/projects/local-llm-benchmark
RUN_DIR="$ROOT/runs/qwen38-mlx-8bit-multimodal-20260911/claude-code-e2e"
IMAGE="$ROOT/runs/qwen38-mlx-8bit-multimodal-20260911/fixtures/ocr_receipt.png"
VIDEO="$RUN_DIR/red-green-blue.mp4"

hour=$(date +%H)
if (( 10#$hour < 9 || 10#$hour >= 21 )); then
  print -u2 "outside daytime window 09:00-21:00"
  exit 4
fi
pgrep -f 'mlx_vlm.server.*Qwen3.8-27B-8bit' >/dev/null || {
  print -u2 "Qwen3.8 MLX-VLM service is not active"
  exit 3
}
[[ -f "$IMAGE" ]] || { print -u2 "image fixture missing"; exit 3; }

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
image_prompt="Use the Read tool to inspect this image: $IMAGE . Return only the three visible values separated by | in this order: order, total, code."
video_prompt="Inspect this video file visually: $VIDEO . Follow the qwen-video-inspection workflow, read the generated storyboard, and return only the three full-screen colors in chronological order separated by |."

crouter ollama qwen3.8-27b -p "$image_prompt" --output-format json >"$RUN_DIR/image-response.json"
crouter ollama qwen3.8-27b -p "$video_prompt" --output-format json >"$RUN_DIR/video-response.json"

python3 - "$RUN_DIR/image-response.json" "$RUN_DIR/video-response.json" "$RUN_DIR/scorecard.json" <<'PY'
import json, pathlib, sys
image_path, video_path, score_path = map(pathlib.Path, sys.argv[1:])
image_text = image_path.read_text(encoding="utf-8").upper()
video_text = video_path.read_text(encoding="utf-8").lower()
checks = {
    "claude_code_image": all(value in image_text for value in ("Q38-MLX", "274.50", "BLUE-7319")),
    "claude_code_video": all(value in video_text for value in ("red", "green", "blue")) and video_text.index("red") < video_text.index("green") < video_text.index("blue"),
}
score_path.write_text(json.dumps({"checks": checks, "passed": all(checks.values())}, indent=2) + "\n", encoding="utf-8")
print(json.dumps(checks, indent=2))
raise SystemExit(0 if all(checks.values()) else 1)
PY
