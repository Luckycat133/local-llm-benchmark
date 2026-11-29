# 本地大模型评测项目 (local-llm-benchmark)

当前版本：**0.4.4**（见 [`VERSION`](VERSION)）。

这里集中保存 Apple Silicon 平台（Mac Studio / Mac mini）本地运行大模型（Qwen3.8-27B 与 DeepSeek-V4-Flash）及其多量化版本的评测代码、原始数据、整理后图表、前端 Agent 成品与项目级评测 skills。

## 从哪里开始

- 查看项目地图：[`PROJECT_MAP_CN.md`](PROJECT_MAP_CN.md)
- 查看数据总入口：[`DATA_INDEX_CN.md`](DATA_INDEX_CN.md)
- 采集 Splash 日常请求性能：[`docs/splash-observed-speed.md`](docs/splash-observed-speed.md)
- 查看版本变更记录：[`CHANGELOG.md`](CHANGELOG.md)
- 查看 Qwen3.8 互动数据看板（20 组 ECharts 图表 + 7 个前端原型）：[`artifacts/qwen38-dashboard/index.html`](artifacts/qwen38-dashboard/index.html)
- 查看 Qwen3.8 视频策划与讲解逐字稿：[`artifacts/Qwen3.8完整视频策划与讲解逐字稿.md`](artifacts/Qwen3.8完整视频策划与讲解逐字稿.md)
- 查看 DeepSeek-V4-Flash 评测复现：[`artifacts/DeepSeek-V4-Flash-评测数据与复现/`](artifacts/DeepSeek-V4-Flash-评测数据与复现/)
- 查看 Qwen3.8 Q8 完整评测：[`artifacts/Qwen3.8-Q8完整评测/`](artifacts/Qwen3.8-Q8完整评测/)
- 查看 Qwen3.8 不同量化对比：[`artifacts/Qwen3.8量化对比/`](artifacts/Qwen3.8量化对比/)
- 查看前端 Agent 对比：[`frontend-comparison/docs/FRONTEND_RESULTS_CN.md`](frontend-comparison/docs/FRONTEND_RESULTS_CN.md)
- 查看评测脚本说明：[`scripts/README_CN.md`](scripts/README_CN.md)
- 查看项目级 skills 与路由：[`skills/README_CN.md`](skills/README_CN.md) · [`.agents/SKILLS.md`](.agents/SKILLS.md)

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

## Splash 日常请求性能

`collect_agent_speed.py --runtime splash` 沿用本项目逐请求性能口径，读取 crouter 管理的 Splash 实例状态和指标日志。它采集实际输入／输出、前缀缓存、Prefill、服务端 TTFT、Decode、输出速度变化与资源样本；不会启动推理、修改模型参数或停止正在使用的模型。

记录按模型与服务实例隔离，保留缺失字段及指标来源。日常 Agent 观察和固定提示词测速分别保存，实际用法、输出与指标边界见 [Splash 采集说明](docs/splash-observed-speed.md)。显式提供 `--mactop-bin` 可附加实际功率与温度采样；`--resume` 恢复同一 run，`--stop` 只停止已核实的观察器及其自有采样进程。原有 MLX 日志采集入口保持兼容。
