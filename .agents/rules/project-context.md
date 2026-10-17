---
trigger: always_on
---

# 项目接续要点

评测执行先读 skills/local-llm-benchmark/SKILL.md、DATA_INDEX_CN.md 和目标 run/state.json；诊断与恢复先核对当前暂停状态、批准范围、模型版本、缓存/Prefill/并发。新实验用新 run-id；恢复保留原 run-id 与原始 results.jsonl。缓存诊断或 sanity 不代表正式质量/吞吐恢复；完成需终态、实际 token、日志与独立评分。规则维护不启动模型或恢复实验。

<!-- Static counterpart of .codex/hooks/session_start.py CONTEXT; maintain together with CLAUDE.md project context. No runtime hook required. -->
