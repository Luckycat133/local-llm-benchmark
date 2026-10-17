#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only SessionStart context; malformed or out-of-scope input fails open."""
import json
import sys
from pathlib import Path

CONTEXT = '评测执行先读 skills/local-llm-benchmark/SKILL.md、DATA_INDEX_CN.md 和目标 run/state.json；诊断与恢复先核对当前暂停状态、批准范围、模型版本、缓存/Prefill/并发。新实验用新 run-id；恢复保留原 run-id 与原始 results.jsonl。缓存诊断或 sanity 不代表正式质量/吞吐恢复；完成需终态、实际 token、日志与独立评分。规则维护不启动模型或恢复实验。'
ROOT = Path(__file__).resolve().parents[2]

def in_project(raw):
    if not isinstance(raw, str) or not raw or not Path(raw).is_absolute():
        return False
    current = Path(raw).resolve(strict=True)
    if not current.is_dir() or (current != ROOT and ROOT not in current.parents):
        return False
    # A nested repository or separately instructed project owns its context.
    while current != ROOT:
        if any((current / marker).exists() for marker in
               ('.git', 'AGENTS.md', 'AGENTS.override.md', '.codex/config.toml', '.codex/hooks.json')):
            return False
        current = current.parent
    return True

def main():
    result = {}
    try:
        raw = sys.stdin.buffer.read(65537)
        if len(raw) <= 65536:
            data = json.loads(raw)
            if (isinstance(data, dict) and data.get('hook_event_name') == 'SessionStart'
                    and data.get('source') in ('startup', 'resume', 'compact', 'clear')
                    and in_project(data.get('cwd')) and in_project(str(Path.cwd()))):
                result = {'hookSpecificOutput': {'hookEventName': 'SessionStart',
                                                'additionalContext': CONTEXT}}
    except (ValueError, TypeError, OSError, RuntimeError):
        pass
    print(json.dumps(result, ensure_ascii=False))

if __name__ == '__main__':
    main()
