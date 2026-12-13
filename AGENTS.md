# 本地大模型评测
先看 README.md 相关说明和[技能路由](.agents/SKILLS.md)，只完整读匹配的技能。数据或报告看 DATA_INDEX_CN.md，执行、恢复或解释实验再读目标 run 的 state.json。单独维护文档无需 run。

## 运行
- Ollama、llama-server、mlx_vlm 同时只跑一个大模型任务。启动前核实进程与 ollama ps。用户禁止加载或只改脚本配置时，先用 ollama stop 清理确认是前序遗留的 Forever 空闲模型。先核对名称、digest，不自动下载、替换或删除模型。
- $MODEL_LIBRARY_ROOT、$MODEL_HF_ROOT 只放权重和模型缓存。数据集及专用 .hf_cache 放 Git 忽略的 data/。模型和缓存路径用环境变量，不硬编码用户或卷路径。
- 调优和 SPEED-Bench 复用 scripts/benchmark/tune_mlx_model.py 与 configs/mlx_speedbench_profiles.json，禁止按模型复制。改测速 CLI 须检索并同步队列和驱动（含 quantization_speed_queue.py）。
- 新实验用新 run-id，恢复用原 ID 与 --resume，禁覆盖 results.jsonl。完成必须有终态、实际 token、日志和独立评分。报告从 raw/run 派生，保留原始证据。
- Coding Agent 在隔离区按固定测试评分，禁止人工代修。前端只向干净 Starter 发送 prompt.txt 单句，禁加 TASK.md 或指令脚手架。
- 接续 Qwen4 或复用本轮工具先读 [复现与故障清单](docs/qwen4-reproduction.md)。接力优先使用 serial_handoff，按退出事件、凭据和原始请求区分已交卷、程序退出与独立验收。

## 数据保护
- 禁写密钥、Keychain 内容、用户名、浏览器数据和个人配置。禁提交权重、音视频、缓存、node_modules 或运行时 blobs。
- 未经用户明确同意，不初始化 Git、不提交、不推送、不清理源目录。
- [SessionStart](.codex/hooks/README.md) 仅作短提示，配置自检不证明客户端加载或任务通过。
