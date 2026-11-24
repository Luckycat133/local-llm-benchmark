# 本地大模型评测项目

这里集中保存 Mac Studio 本地运行 DeepSeek V4 Flash 与 Qwen3.8-27B 的评测代码、原始数据、整理后图表、前端 Agent 成品、讲解网页和项目级评测 skills。

## Git 同步范围

当前私有 Git 仓库保存项目级 AI 上下文，以及 2026-10-23 换机前的评测源码、配置、测试夹具、文档与文本前端成品快照。AI 配置恢复入口见 [AI-CONFIG-RESTORE.md](AI-CONFIG-RESTORE.md)。模型、依赖环境、运行目录、原始会话、媒体及未纳入 Git 的实验数据仍需按需另行恢复；本次提交仅为工作快照，不代表评测已通过或数据已全部备份。

## 从哪里开始

- 查看项目地图：[`PROJECT_MAP_CN.md`](PROJECT_MAP_CN.md)
- 查看 DeepSeek / Qwen 数据入口：[`DATA_INDEX_CN.md`](DATA_INDEX_CN.md)
- 查看 Qwen3.8 Q8 完整评测：[`artifacts/Qwen3.8-Q8完整评测/`](artifacts/Qwen3.8-Q8完整评测/)
- 查看 Qwen3.8 不同量化对比：[`artifacts/Qwen3.8量化对比/`](artifacts/Qwen3.8量化对比/)
- 复现 Qwen3.8 Q8 图表与数据：[`artifacts/Qwen3.8-Q8完整评测/数据与复现/复现说明.md`](artifacts/Qwen3.8-Q8完整评测/数据与复现/复现说明.md)
- 复现 Qwen3.8 量化对比：[`artifacts/Qwen3.8量化对比/数据与复现/复现说明.md`](artifacts/Qwen3.8量化对比/数据与复现/复现说明.md)
- 查看评测脚本说明：[`scripts/README_CN.md`](scripts/README_CN.md)
- 打开视频讲解网页：[`artifacts/interactive-dashboard/presentation.html`](artifacts/interactive-dashboard/presentation.html)
- 打开完整互动数据页：[`artifacts/interactive-dashboard/index.html`](artifacts/interactive-dashboard/index.html)
- 查看前端 Agent 对比：[`frontend-comparison/docs/FRONTEND_RESULTS_CN.md`](frontend-comparison/docs/FRONTEND_RESULTS_CN.md)
- 查看项目级 skills：[`skills/README_CN.md`](skills/README_CN.md)
- 查看文档索引：[`docs/README.md`](docs/README.md)
- 查看变更记录：[`CHANGELOG.md`](CHANGELOG.md)

## 目录约定

```text
local-llm-benchmark/
├── configs/                  # DeepSeek、Qwen 和共用评测配置
├── scripts/                  # 评测、报告与网页构建代码
├── fixtures/                 # Coding Agent 与代码库测试夹具
├── runs/                     # 每次运行的状态、JSONL、原始回答、功耗与报告
├── artifacts/                # 表格、图表、报告、互动网页和讲解材料
├── frontend-comparison/      # 8 道前端题、模型产物、评分与运行证据
├── skills/                   # 可复用的项目级评测 skills
├── .agents/skills/           # 指向上述 skills 的项目级发现入口
├── docs/                     # 设计说明与原项目说明
├── tests/                    # 不加载模型的自动测试
└── legacy/                   # 早期探索脚本与历史数据
```

## 运行原则

1. 先执行 `python3 scripts/benchmark/benchmark.py doctor`，确认模型、Ollama 和磁盘状态。
2. 每次正式运行使用新的 `run-id`；恢复旧实验时明确传入原 `run-id` 和 `--resume`。
3. 一次只运行一个本地大模型任务，运行期间不要改配置文件。
4. 结论以 `results.jsonl`、`state.json`、独立评分和资源日志为准，不以模型自述为准。
5. `TASKS.md` 包含历史计划和当时状态；当前数据入口以 `DATA_INDEX_CN.md` 为准。

## 未纳入项目的内容

为避免重复占用空间和泄露隐私，本目录不包含模型权重、Ollama blobs、视频/音频素材、`node_modules`、Python 缓存、浏览器缓存、个人 Claude 配置。本次新增的 Git 历史仅包含上述 AI 配置同步范围。前端成品保留源码与可直接打开的网页；需要重新构建时再安装依赖。
