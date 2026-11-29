# 项目地图

## 最常用入口

- `README.md`：项目总入口与运行原则。
- `DATA_INDEX_CN.md`：Qwen3.8 全维度评测与多量化对比数据索引。
- `docs/splash-observed-speed.md`：Splash 日常请求的被动采集、输出文件与指标口径。
- `scripts/benchmark/collect_agent_speed.py`：原有 MLX 日志采集与 Splash 自然请求观察的统一入口。
- `configs/benchmark_config.json`：当前主评测配置。
- `artifacts/DeepSeek-V4-Flash-评测数据与复现/`：DeepSeek-V4-Flash 本地能力边界评测、脱敏数据、图表与复现包。
- `artifacts/Qwen3.8-Q8完整评测/`：Q8 单模型完整评测图表、7 个前端单文件成品、视频时序理解及完整测试数据。
- `artifacts/Qwen3.8量化对比/`：Bonsai (2-bit)、Q2、Q4 (OptiQ)、Q8 的速度曲线对比、MTP 开关对比、DFlash 跨量化加速与硬件分立数据集（Mac Studio M2 Ultra vs Mac mini M5 Pro）。
- `frontend-comparison/docs/FRONTEND_RESULTS_CN.md`：前端 Agent 项目成果汇总。
- `skills/`：下载、评测、数据整理、社区调研与视频讲解五套项目级 skills。

## 目录结构

```text
local-llm-benchmark/
├── README.md                     # 使用说明与运行规范
├── DATA_INDEX_CN.md              # 评测与量化对比数据索引
├── scripts/benchmark/            # 评测执行（含 SPEED-Bench v1.1 测速套件）、边界、Agent、功耗和报告脚本
├── configs/                      # 评测配置与量化配置
├── artifacts/                    # 评测报告、图表、标准化数据与前端成品
│   ├── DeepSeek-V4-Flash-评测数据与复现/
│   ├── Qwen3.8-Q8完整评测/
│   └── Qwen3.8量化对比/
├── fixtures/                     # Agent/代码库测试夹具
├── tests/                        # 自动测试
├── docs/                         # 设计文档
├── legacy/                       # 早期探索性脚本与数据
├── runs/                         # 原始运行日志与状态
├── skills/                       # 可复用的项目级 skills
└── frontend-comparison/          # 前端对比套件与工作区
```

> [!NOTE]
> 本仓库为本地大模型综合评测仓库，内部通过独立成果包严格隔离 DeepSeek-V4-Flash 与 Qwen3.8-27B 评测数据。
