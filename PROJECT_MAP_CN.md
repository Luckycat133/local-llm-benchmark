# 项目地图

## 最常用入口

- `README.md`：项目总入口与运行原则。
- `DATA_INDEX_CN.md`：DeepSeek / Qwen 数据和结果入口。
- `TASKS.md`：历史评测计划与当时状态，不作为当前完成清单。
- `scripts/benchmark/benchmark.py`：主评测入口。
- `configs/benchmark_config.json`：当前主配置。
- `runs/`：上下文、边界、吞吐、Agent 等历史运行数据。
- `artifacts/interactive-dashboard/presentation.html`：适合 1920×1080 录屏的视频讲解页，含 23 个可翻页分镜。
- `artifacts/SCRIPT_CUES_CN.md`：23 页逐页提词，只列讨论重点、关键数字和转场。
- `artifacts/SCRIPT_FULL_CN.md`：23 页自然口语逐字稿，预计讲解 15–18 分钟。
- `artifacts/interactive-dashboard/index.html`：可离线打开的完整中文互动数据页，含动态图表和三版本前端成品对比。
- `artifacts/deepseek-v4-evaluation-20260821/`：中文报告、6 张图和 CSV 数据。
- `artifacts/DeepSeek-V4-Flash-评测数据与复现/`：可公开分享的脱敏数据、图表、教程和复现代码。
- `frontend-comparison/docs/FRONTEND_RESULTS_CN.md`：三个前端 Agent 项目的中文汇总。
- `frontend-comparison/runs/`：原始运行数据，不再存放剪辑视频。
- `skills/`：下载、评测、数据整理、社区调研与视频讲解五套项目级 skills。

## 目录结构

```text
local-llm-benchmark/
├── README.md / TASKS.md          # 使用说明与计划
├── scripts/benchmark/            # 评测执行、边界、Agent、功耗和报告脚本
├── configs/                      # 主配置、推理题数据和运行档案
├── artifacts/                    # 互动网页、报告、图表、数据和视频入口
├── fixtures/                     # Agent/代码库测试夹具
├── tests/                        # 自动测试
├── docs/                         # 设计文档
├── legacy/                       # 早期 ctx_scan 探索性脚本与数据
├── runs/                         # 主评测的所有运行
├── skills/                       # 可复用于其他模型的项目级 skills
└── frontend-comparison/
    ├── 01/02/03-*                # 三个任务定义与 Starter
    ├── scripts/                  # 运行、录屏、评分和验证脚本
    ├── docs/                     # 前端结果与准备说明
    ├── runs/                     # Preview、云端和 0731 运行证据
    └── workspaces/               # 保留的模型产物
```

## 网页与讲解素材

- `artifacts/interactive-dashboard/presentation.html`：视频讲解页。
- `artifacts/interactive-dashboard/index.html`：互动数据页。
- `artifacts/interactive-dashboard/review-1920x1080/`：逐页校验截图。
- `frontend-comparison/workspaces/`：模型生成的网页源码和构建成品，不含 `node_modules`。

视频、音频和模型权重没有复制到本项目；它们体积大且不属于评测代码与数据。

## 缓存清理

可重新生成的 `node_modules`、Playwright/Python 缓存、`.DS_Store`、过期 PID、失败归档和被 1080p 版本替代的源片已移到废纸篓。它们不属于正式结果；需要依赖时脚本会通过 `npm ci` 重新安装。
