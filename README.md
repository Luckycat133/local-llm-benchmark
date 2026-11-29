# 本地大模型评测项目 (local-llm-benchmark)

这里集中保存 Apple Silicon 平台（Mac Studio / Mac mini）本地运行大模型（Qwen3.8-27B 与 DeepSeek-V4-Flash）及其多量化版本的评测代码、原始数据、整理后图表、前端 Agent 成品与项目级评测 skills。

## 从哪里开始

- 查看项目地图：[`PROJECT_MAP_CN.md`](PROJECT_MAP_CN.md)
- 查看数据总入口：[`DATA_INDEX_CN.md`](DATA_INDEX_CN.md)
- 长 KV 分块注意力优化适用于半精度输入。float32 使用 MLX 原生运算，以保持与参考路径相同的数值结果。
- 要严格核验历史多模态样本，可把 `LOCAL_LLM_MULTIMODAL_FIXTURE_ROOT` 指向含原始 `manifest.json` 和 `media/` 的目录，再运行 `tests/test_quantization_multimodal_preflight.py`。设置该变量后，缺失视频也会报错。
- 上下文分配测试中断后，用原 run-id 和 `--resume` 继续。粗测和细测均按已保存的成功或失败结果选择下一个候选值。
- 查看版本变更记录：[`CHANGELOG.md`](CHANGELOG.md)
- 查看 Qwen3.8 互动数据看板（20 组 ECharts 图表 + 7 个前端原型）：[`artifacts/qwen38-dashboard/index.html`](artifacts/qwen38-dashboard/index.html)
- 查看 Qwen3.8 视频策划与讲解逐字稿：[`artifacts/Qwen3.8完整视频策划与讲解逐字稿.md`](artifacts/Qwen3.8完整视频策划与讲解逐字稿.md)
- 查看 DeepSeek-V4-Flash 评测复现：[`artifacts/DeepSeek-V4-Flash-评测数据与复现/`](artifacts/DeepSeek-V4-Flash-评测数据与复现/)
- 查看 Qwen3.8 Q8 完整评测：[`artifacts/Qwen3.8-Q8完整评测/`](artifacts/Qwen3.8-Q8完整评测/)
- 查看 Qwen3.8 不同量化对比：[`artifacts/Qwen3.8量化对比/`](artifacts/Qwen3.8量化对比/)
- 查看前端 Agent 对比：[`frontend-comparison/docs/FRONTEND_RESULTS_CN.md`](frontend-comparison/docs/FRONTEND_RESULTS_CN.md)
- 查看评测脚本说明：[`scripts/README_CN.md`](scripts/README_CN.md)
- 查看项目级 skills 与路由：[项目 Skill 路由](.agents/SKILLS.md)

## 目录约定

```text
local-llm-benchmark/
├── configs/                  # 模型评测、YaRN、多模态与多量化配置
├── scripts/                  # 评测执行（scripts/benchmark/）、报告与图表构建（scripts/report/）
├── fixtures/                 # Coding Agent 与代码库测试夹具
├── runs/                     # 每次运行的状态、JSONL、原始回答、功耗与报告（未入库）
├── artifacts/                # 独立成果包、互动看板与视频文稿
│   ├── DeepSeek-V4-Flash-评测数据与复现/
│   ├── Qwen3.8-Q8完整评测/    # Q8 单模型全维度数据、图表、提词与 7 个前端单文件成品
│   ├── Qwen3.8量化对比/      # 8K-64K 速度曲线、MTP配对、DFlash加速与硬件分立数据集
│   ├── qwen38-dashboard/     # 离线 ECharts 互动基准评测看板（20 组图表）
│   └── Qwen3.8完整视频策划与讲解逐字稿.md
├── frontend-comparison/      # 8 道前端题、模型产物、评分与运行证据
├── skills/                   # 可复用的项目级评测与运维 skills
├── docs/                     # 设计说明、Agent 模型配置与故障/多模态接入检查
├── tests/                    # 不加载模型的自动测试
├── CHANGELOG.md              # 版本变更日志
└── legacy/                   # 早期探索脚本与历史数据
```

## 运行原则

1. 先执行 `python3 scripts/benchmark/benchmark.py doctor`，确认模型、服务和磁盘状态。
2. 每次正式运行使用新的 `run-id`；恢复旧实验时明确传入原 `run-id` 和 `--resume`。
3. 一次只运行一个本地大模型任务，运行期间不要改配置文件。
4. 结论以 `results.jsonl`、`state.json`、独立评分和资源日志为准，不以模型自述为准。
5. 当前数据入口与硬件分立说明以 [`DATA_INDEX_CN.md`](DATA_INDEX_CN.md) 为准。

在仓库根目录运行 `python -m pytest` 验证维护中的评测工具。crouter 集成测试默认查找同级的 `crouter/`，独立工作树可用 `CROUTER_ROOT` 指向其检出路径。历史 run 和评分夹具中的测试由各自的复现流程调用。
