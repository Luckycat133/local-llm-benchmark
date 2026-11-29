# 项目级 Agent 规则

本项目用于复现和整理本地大模型评测。先阅读 `README.md` 的相关项目说明；涉及评测数据或报告时阅读 `DATA_INDEX_CN.md`，执行、恢复或解释某次实验时再读取目标 run 的 `state.json`。独立规则或文档维护不要求存在目标 run。

## 工作规则

- 一次只允许一个 Ollama / llama-server / mlx_vlm 大模型任务，启动前检查精确进程和 `ollama ps`；在“不要加载模型”或仅改脚本/配置阶段，发现前序遗留的 `Forever` 空闲模型应先 `ollama stop` 清理。
- 外置模型库目录（`$MODEL_LIBRARY_ROOT` / `$MODEL_HF_ROOT`）仅存放模型权重与大模型缓存；SPEED-Bench 等评测数据集与专用 `.hf_cache` 放入仓库 `data/`（已 gitignore），不在模型库目录新建数据集目录。
- 重构 `scripts/benchmark/` 核心测速 CLI 参数后，须检索并同步更新队列/驱动调用方（如 `quantization_speed_queue.py`）的传参。
- 新增模型调优或 SPEED-Bench 跑批时，优先复用统一配置驱动入口（`scripts/benchmark/tune_mlx_model.py` + `configs/mlx_speedbench_profiles.json`），严禁按模型复制粘贴独立脚本；所有本机模型库与缓存路径须通过环境变量参数化，禁止硬编码 `/Users/...` 或 `/Volumes/...`。
- 不自动下载、替换或删除模型；先核对模型名称和 digest。
- 新实验使用新 run-id；恢复实验必须使用原 run-id 与 `--resume`，不得覆盖 `results.jsonl`。
- 请求发出不等于完成。只有终态、实际 token、日志和独立评分同时存在时才报告完成。
- Coding Agent 在隔离工作区运行，由固定测试评分；不要人工替模型修题。
- 保留原始证据。整理报告时从 raw/run 数据派生，不反向修改历史记录。
- 不把 API key、Keychain 内容、用户名、浏览器数据或个人配置写入项目。
- 不提交模型权重、视频、音频、缓存、`node_modules` 或大模型运行时 blobs。
- 未经用户明确同意，不初始化 Git、不提交、不推送、不清理源目录。

## Skills 路由

- 下载、断点续传、合并、校验、导入：`skills/local-model-acquisition/`
- 本地性能、边界、长上下文、Agent 评测：`skills/local-llm-benchmark/`
- 对账、清洗、计算、制图、打包：`skills/benchmark-data-curation/`
- 官方资料与社区设备数据：`skills/model-community-research/`
- 中文视频讲解页、PPT、图表与脚本：`skills/benchmark-video-deck/`
- HTTP 工具调用、流式终态、图片/视频与缓存身份：`skills/benchmark-runtime-contracts/`
- MLX/Bonsai 缓存续写变慢、KV 复制与恢复判定：`skills/mlx-cache-diagnostics/`
- Darkbloom 接单、模型需求、驻留与收益证据、暂停恢复和采集器：`skills/darkbloom-serving-audit/`
- Python 环境、依赖新增与锁文件变更：`skills/managing-python-dependencies/`

执行相关任务时必须先完整阅读对应 `SKILL.md`。

## 项目接续钩子（2026-10-03）

本项目配置仅用于 SessionStart 的短提示；行为、边界和客户端信任说明见 [.codex/hooks/README.md](.codex/hooks/README.md)。配置自检不等于原生客户端已加载，也不替代当前任务验证。
