#!/bin/sh
set -eu
REPO=PocketAiHub/Qwen3.8-27B-MLX
REVISION=dcc3732f8c93ccf5580bf7a55e4ae639a40f194c
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
EVIDENCE="$ROOT/runs/qwen-q2-vision-acquisition-20261001"
mkdir -p "$EVIDENCE"
printf 'downloading\n' > "$EVIDENCE/status.txt"
trap 'printf "download_or_validation_failed\n" > "$EVIDENCE/status.txt"' 0
model_snapshot=$(hf download "$REPO" --revision "$REVISION" --include '2bit/*' --max-workers 2 --quiet)
printf '%s\n' "$model_snapshot/2bit" > "$EVIDENCE/model-path.txt"
hf cache verify "$REPO" --revision "$REVISION"
for shard in model-00001-of-00003.safetensors model-00002-of-00003.safetensors model-00003-of-00003.safetensors; do
  test -s "$model_snapshot/2bit/$shard"
done
jq -e '.vision_config.depth > 0 and .quantization.bits == 2' "$model_snapshot/2bit/config.json"
jq -e '[.weight_map | keys[] | select(test("visual|vision"))] | length > 0' "$model_snapshot/2bit/model.safetensors.index.json"
printf 'downloaded_and_verified_not_runtime_tested\n' > "$EVIDENCE/status.txt"
trap - 0
