#!/bin/zsh
set -euo pipefail

SCRIPT_DIR=${0:A:h}
exec "$SCRIPT_DIR/run_queue.zsh" "$@" \
  04-one-take-worlds \
  05-mechanical-life-museum \
  06-digital-life-lab \
  07-droplet-city \
  08-dreaming-planet
