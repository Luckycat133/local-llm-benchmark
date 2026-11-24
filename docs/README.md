# Local LLM Benchmark 文档索引

本目录收录本地大模型边界评测的运行指南、配置排查与历史设计说明。项目总览见 [`../README.md`](../README.md)，变更记录见 [`../CHANGELOG.md`](../CHANGELOG.md)。

## 运行与配置指南

| 文档 | 说明 |
| :--- | :--- |
| [模型整体对比执行计划.md](模型整体对比执行计划.md) | 本地大模型多维对比评测总计划与阶段划分 |
| [Agent模型配置与启动检查.md](Agent模型配置与启动检查.md) | Agent 评测阶段模型配置、启动前检查项与连通性核验 |
| [量化多模态接入检查.md](量化多模态接入检查.md) | 量化与多模态后端接入校验清单 |
| [运行故障与共用检查.md](运行故障与共用检查.md) | 常见 OOM、缓存、推理服务故障排查与通用自检 |
| [agent扩展建议.md](agent扩展建议.md) | Agent 评测维度与工具链扩展建议 |

## 历史参考与设计归档

| 文档 | 说明 |
| :--- | :--- |
| [benchmark-source-readme.md](benchmark-source-readme.md) | *(历史源文档)* DeepSeek V4 Flash 本地边界评测原始运行说明 |
| [2026-08-09-deepseek-v4-boundary-benchmark-design.md](superpowers/specs/2026-08-09-deepseek-v4-boundary-benchmark-design.md) | *(历史设计)* DeepSeek V4 边界评测设计规格 |
| [2026-08-09-deepseek-v4-medium-engineering-eval-design.md](superpowers/specs/2026-08-09-deepseek-v4-medium-engineering-eval-design.md) | *(历史设计)* 中档工程评测设计规格 |
| [2026-08-14-threejs-ocean-agent-comparison-design.md](superpowers/specs/2026-08-14-threejs-ocean-agent-comparison-design.md) | *(历史设计)* Three.js 前端 Agent 对比设计规格 |
