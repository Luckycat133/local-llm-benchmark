# 项目级评测 Skills

以下 9 套项目级 Skill 沉淀了本仓库的本地模型获取、评测、数据对账、诊断与视频制作流程，完整路由见 [`../.agents/SKILLS.md`](../.agents/SKILLS.md)。

| Skill | 用途 |
|---|---|
| `local-model-acquisition` | Hugging Face 下载、断点续传、分片合并、哈希校验与 Ollama 导入 |
| `local-llm-benchmark` | 性能、上下文、长输出、内存边界、功耗、Coding Agent 与恢复执行 |
| `benchmark-data-curation` | 原始数据对账、状态分类、公式复算、图表、报告与可分享数据包 |
| `benchmark-runtime-contracts` | 评测运行时契约、状态机与防回归边界校验 |
| `darkbloom-serving-audit` | Darkbloom 本地算力节点与评测推理服务核验 |
| `mlx-cache-diagnostics` | Apple Silicon MLX KV Cache 与内存压力诊断 |
| `model-community-research` | 官方版本、推理后端、社区硬件数据和来源分级 |
| `benchmark-video-deck` | 将证据制作成中文视频讲解页、PPT、视觉图表和提词材料 |
| `managing-python-dependencies` | Python 虚拟环境与依赖清单维护 |

`.agents/skills/`、`.claude/skills/` 与 `.codex/skills/` 均以软链指向唯一维护副本，避免内容漂移。

