# 准备状态

更新时间：2026-08-23（Asia/Shanghai）

## 已完成

- 三个一句话前端任务及隔离 Starter。
- 三份任务专属、冻结的机器评分规则。
- 本地模型全局互斥锁，任何时刻最多一个 DeepSeek Agent。
- 三项目顺序队列；第一项异常时停止，避免重复产生无效运行。
- 每次生成全新工作区，运行产物与工作区分离。
- Claude Code 显式 `max` effort、Ollama Thinking Enabled、固定工具权限、365K 上下文、不设置 Agent 超时。
- Three.js 任务固定提示词：`用three.js+html生成海洋风景画，越真实越好。`
- 完整录屏、资源采样、可选 powermetrics、Ollama server 日志增量。
- Agent 有效性硬门槛：精确模型、真实助手消息、工具调用、终止事件、无 API 错误、文件修改。
- 独立生产构建、桌面/手机截图、浏览器控制台和功能评分。

## 已验证

- `scripts/run_project.zsh`、`scripts/run_queue.zsh` 语法通过。
- Python 工具编译通过。
- 三个 Starter 均可由 Vite 8.2.1 构建。
- 全队列 `--dry-run` 通过且没有加载模型（配置改动后需重新验证）。
- 历史零 token/零工具调用的失败记录被新验证器正确拒绝，退出码为 2。

## 正式运行前状态

- 正式执行前确认 Ollama HTTP 服务可用且没有其他本地模型任务。
- 正式队列会检查 Ollama、模型安装、已有模型占用和录屏权限。
- 无免密 sudo 时仅跳过功耗，不影响其他正式证据；需要功耗时应在运行前准备 sudo 凭据。
