#!/bin/zsh
set -eu

PROMPT='Read TASK.md, inspect the repository, implement the requested fix, and run the full test suite. Work autonomously until the tests pass. Do not modify TASK.md or tests. Work only inside the current directory.'

exec crouter ollama qwen3.8:27b-mtp-q8_0 \
  --bare --safe-mode --effort max \
  --tools Bash,Edit,Read,Glob,Grep \
  --allowedTools Bash,Edit,Read,Glob,Grep \
  --permission-mode acceptEdits \
  --no-session-persistence \
  --output-format stream-json --verbose \
  -p "$PROMPT"
