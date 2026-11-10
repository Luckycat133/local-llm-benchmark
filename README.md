# 本地大模型评测项目 (local-llm-benchmark)

这里集中保存 Apple Silicon 平台（Mac Studio / Mac mini）本地运行大模型（Qwen3.8-27B 与 DeepSeek-V4-Flash）及其多量化版本的评测代码、原始数据、整理后图表、前端 Agent 成品与项目级评测 skills。

## 从哪里开始

- 查看项目地图：[`PROJECT_MAP_CN.md`](PROJECT_MAP_CN.md)
- 查看数据总入口：[`DATA_INDEX_CN.md`](DATA_INDEX_CN.md)
- 查看 DeepSeek-V4-Flash 评测复现：[`artifacts/DeepSeek-V4-Flash-评测数据与复现/`](artifacts/DeepSeek-V4-Flash-评测数据与复现/)
- 查看 Qwen3.8 Q8 完整评测：[`artifacts/Qwen3.8-Q8完整评测/`](artifacts/Qwen3.8-Q8完整评测/)
- 查看 Qwen3.8 不同量化对比：[`artifacts/Qwen3.8量化对比/`](artifacts/Qwen3.8量化对比/)
- 查看前端 Agent 对比：[`frontend-comparison/docs/FRONTEND_RESULTS_CN.md`](frontend-comparison/docs/FRONTEND_RESULTS_CN.md)
- 查看评测脚本说明：[`scripts/README_CN.md`](scripts/README_CN.md)
- 查看项目级 skills：[`skills/README_CN.md`](skills/README_CN.md)

## 目录约定

```text
local-llm-benchmark/
├── configs/                  # 模型评测与多量化配置
├── scripts/                  # 评测、报告与图表构建代码
├── fixtures/                 # Coding Agent 与代码库测试夹具
├── runs/                     # 每次运行的状态、JSONL、原始回答、功耗与报告
├── artifacts/                # 独立成果包（DeepSeek、Qwen Q8、Qwen量化对比）
│   ├── DeepSeek-V4-Flash-评测数据与复现/
│   ├── Qwen3.8-Q8完整评测/    # Q8 单模型全维度数据与 7 个前端单文件成品
│   └── Qwen3.8量化对比/      # 8K-64K 速度曲线、MTP配对、DFlash加速与硬件分立数据集
├── frontend-comparison/      # 8 道前端题、模型产物、评分与运行证据
├── skills/                   # 可复用的项目级评测 skills
├── docs/                     # 设计说明与架构说明
├── tests/                    # 不加载模型的自动测试
└── legacy/                   # 早期探索脚本与历史数据
```

## 运行原则

1. 先执行 `python3 scripts/benchmark/benchmark.py doctor`，确认模型、服务和磁盘状态。
2. 每次正式运行使用新的 `run-id`；恢复旧实验时明确传入原 `run-id` 和 `--resume`。
3. 一次只运行一个本地大模型任务，运行期间不要改配置文件。
4. 结论以 `results.jsonl`、`state.json`、独立评分和资源日志为准，不以模型自述为准。
5. 当前数据入口与硬件分立说明以 [`DATA_INDEX_CN.md`](DATA_INDEX_CN.md) 为准。
