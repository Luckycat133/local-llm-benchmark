# Three.js 海洋场景 Agent 对比评测设计

## 目标

用 Claude Code 作为统一 Agent 外壳，先让本地 Ollama `deepseek-v4-flash:q8` 从干净前端项目完成一个 Three.js 海洋场景；后续云端模型复用完全相同的起始快照、单句提示词、工具权限和验收规则。保存可复现日志、浏览器画面、资源与功耗数据，并录制适合视频剪辑的完整过程。

## 工作目录与隔离

- 统一项目根目录：`/Users/jack/deepseek-v4-benchmark`
- 前端评测目录：`frontend-comparison`
- 本地模型任务：`01-threejs-ocean/deepseek-local`
- 原始模板：`01-threejs-ocean/starter`
- 产物目录：`01-threejs-ocean/artifacts/deepseek-local`
- Starter 使用最小 Vite + Three.js 项目；运行前复制到独立目录，模型不得看到评分脚本和云端结果。
- Agent 只能修改自己的任务目录，不人工替模型修改代码。

## 唯一提示词

> 用three.js+html生成海洋风景画，越真实越好。

除 Claude Code 必需的启动参数外，不提供追加解释、追问答案、失败提示或人工修复。

## Agent 条件

- 外壳：Claude Code
- 本地后端：Ollama `deepseek-v4-flash:q8`
- Claude Code 思考等级：显式 `--effort high`；经 Ollama Anthropic 兼容接口记录为 Thinking Enabled，不宣称本地后端获得了原生 Max 档位。
- 工具：Read、Edit、Glob、Grep、Bash
- 不设人工超时；由系统托管，禁止并发启动第二个模型任务。
- 保存 Claude Code 标准输出、错误输出、退出状态、开始/结束时间及可获得的 token/usage 数据。

## 数据采集

- 每 5 秒采集：`/api/ps`、上下文长度、模型显存、macOS 内存空闲、内存压力、Swap、磁盘余量。
- 记录冷加载时间、Agent 总耗时、首次有效文件修改时间、命令失败次数、最终文件变更清单。
- 功耗优先由 `mactop` 逐秒 JSON 采集，并同步录制 mactop TUI；保存运行前空载基线、平均/峰值功耗和 Wh/任务。只有取得可靠输出 token 数时才报告 J/token。
- 不把 `ollama ps` 的 `100% GPU` 当作实时 GPU 利用率。

## 录屏

- 录制前关闭或隐藏无关窗口和通知，画面只保留干净 Terminal、浏览器和资源监控。
- 从执行 Claude Code 前开始，覆盖冷加载、代码修改、构建、浏览器预览和最终结果。
- 录屏保存到任务 artifacts；同时保存关键节点截图，供视频快速剪辑。
- 若 macOS 未授予屏幕录制权限，停止录屏步骤并报告，不伪造录制完成。

## 独立验收

Agent 退出后由外部脚本独立执行，不相信 Agent 自述：

1. 安装依赖并运行生产构建，记录退出码和耗时。
2. 启动本地预览，在 1440×900 和 390×844 两个视口截图。
3. 检查页面无未捕获异常、Canvas/WebGL 存在、窗口缩放后仍渲染。
4. 检查 Three.js/Canvas、海洋主题、动态渲染和窗口缩放；真实感与整体完成度通过隐藏模型名的截图/视频盲评。
5. 保存浏览器 Console、DOM 摘要、截图和评分 JSON。
6. 视觉评分与功能评分分开；后续云端结果隐藏模型名后并排盲评。

## 成功标准

- Claude Code 自主完成且生产构建通过。
- 提示词明确要求的功能有可验证证据，桌面和移动视口均可用，无阻断性 Console 错误。
- 日志、资源、功耗、录屏、截图、变更清单和评分产物齐全。
- 云端复测时不得修改提示词、Starter、验收或评分规则。

## 异常处理

- Ollama/Claude Code/录屏中断分别记录，不能当作模型能力失败。
- 模型主动结束但项目未完成，照原样评分，不追加提示。
- 构建或验收失败不人工修复；保存证据后结束该模型回合。
- 内存压力达到临界并持续时，优先保存状态并安全停止。
