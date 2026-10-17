# Claude Code 项目入口

先遵守 [`AGENTS.md`](AGENTS.md)，按当前任务范围阅读 [`README.md`](README.md)；涉及评测数据或报告时再阅读 [`DATA_INDEX_CN.md`](DATA_INDEX_CN.md)。

本项目默认只操作仓库内的脚本、数据和隔离工作区。不得自动下载/删除模型，不得并发运行两个本地模型任务，也不得把模型自述当成评分结果。

@AGENTS.md

## 项目技能入口

按当前任务从 `.agents/SKILLS.md` 选择技能；`.claude/skills` 仅提供发现入口，正文维护在项目现有真源。不要一次加载全部技能。

## 当前任务接续提醒（2026-10-06）

评测执行先读 skills/local-llm-benchmark/SKILL.md、DATA_INDEX_CN.md 和目标 run/state.json；诊断与恢复先核对当前暂停状态、批准范围、模型版本、缓存/Prefill/并发。新实验用新 run-id；恢复保留原 run-id 与原始 results.jsonl。缓存诊断或 sanity 不代表正式质量/吞吐恢复；完成需终态、实际 token、日志与独立评分。规则维护不启动模型或恢复实验。

此处承载静态上下文；不另设只重复文本的 Claude SessionStart 钩子。
