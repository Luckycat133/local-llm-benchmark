# DeepSeek Frontend Comparison

结果说明见 [`docs/FRONTEND_RESULTS_CN.md`](docs/FRONTEND_RESULTS_CN.md)，可直接剪辑的视频见 [`../artifacts/video-materials/VIDEO_INDEX_CN.md`](../artifacts/video-materials/VIDEO_INDEX_CN.md)。`runs/` 只保留有效 Preview/云端证据和 0731 的最后可追溯运行；失败、被替代与早期试验已清理。

基础组三个前端任务使用相同的一句话提示词、干净 Starter、工具权限、无人工超时、独立构建与评分。历史 Preview Q8 使用 `high` effort；官方云端 Flash、0731 Q8 与 Qwen3.8 Q8 MTP 使用 `max` effort。

创意展示组额外加入五道开放式视觉题，统一使用 Vite 8.2.1 + Three.js 0.185.1 Starter。它们不替代基础组，主要观察模型的原创视觉、空间叙事、动效、交互和移动端完成度。

## 任务

1. `01-threejs-ocean`：Three.js + HTML 海洋风景画，主要比较真实感、完成度与运行性能。
2. `02-product-landing`：无线耳机产品页，覆盖视觉设计、响应式与交互。
3. `03-energy-dashboard`：能源监控仪表盘，覆盖信息密度、图表与响应式。

### 创意展示组

4. `04-one-take-worlds`：一镜到底的微缩列车世界。
5. `05-mechanical-life-museum`：不存在的机械生命博物馆。
6. `06-digital-life-lab`：可培育数字生物的生命实验室。
7. `07-droplet-city`：透明水滴中的可生长未来城市。
8. `08-dreaming-planet`：会根据用户行为做梦的星球。

## 只做准备检查（不会调用模型）

```bash
./scripts/run_queue.zsh --dry-run
```

## 正式运行

本节及“无人值守日间循环”描述历史 DeepSeek/Qwen3.8 队列；Qwen4 使用下方独立的原生入口。

```bash
open -a Ollama
./scripts/run_queue.zsh
```

DeepSeek 官方云端 Flash 对照使用相同任务、Starter、工具权限、构建与评分，
但主模型和所有 Claude Code tier 都固定为 `deepseek-v4-flash`，effort 使用官方
配置的 `max`：

```bash
./scripts/run_queue.zsh --dry-run --backend deepseek
./scripts/run_queue.zsh --backend deepseek
```

队列会依次运行三个 DeepSeek 任务。独占锁保证任何时刻只有一个前端 Agent；本地后端还会检查 Ollama 是否被其他模型占用。每次运行的工作区位于 `workspaces/`，证据位于 `runs/`，二者互不嵌套。

正式运行不会设置 Agent 超时。模型没有产生有效回复、出现 API 错误、没有工具调用或没有修改文件时，运行会标记为 `invalid_agent_run`，不会被误计为有效模型成绩。

正式运行使用本机官方 Claude Code，并保留正常 session persistence。Qwen 运行传给 Claude Code/crouter 的模型字符串固定为 `qwen3.8-27b`，以匹配 Vibe Usage 的计费名称；Ollama 实际加载本地 `qwen3.8-27b:latest`，并在启动前校验完整 digest `8a15828773037bdbb79b103ca20344c67a05251521b918a534c135ca76f1f04d`。两者指向同一份已下载的 Q8 MTP 权重。

每次运行会写入唯一的 `claude-session-id.txt`、`claude-session-name.txt`、`claude-session-path.txt`、`model.txt`、`ollama-model-tag.txt` 和 `model-digest.txt`；Vibe Usage 可以从 `~/.claude/projects` 的同一份 Claude Code 会话记录读取用量。评测仍同时保存独立的 `claude.stream.jsonl` 与 Ollama 服务器指标。

正式队列采用 fail-closed：Ollama 未启动、已有模型占用、录屏无法启动或第一题无效时，后续项目不会继续提交。

也可以从指定任务开始：

```bash
./scripts/run_queue.zsh 02-product-landing 03-energy-dashboard
```

创意展示组准备检查与正式运行：

```bash
./scripts/run_showcase_queue.zsh --dry-run --backend qwen
./scripts/run_showcase_queue.zsh --backend qwen
```

展示组除首屏与手机截图外，还会自动保存桌面中段、桌面结尾和手机中段画面，供视觉评分与视频剪辑使用。

## 无人值守日间循环

Qwen Agent 评测默认使用 `SCREEN_RECORDING_MODE=off`，不再录制 Claude Code 的具体运行过程，只保存 Claude Code 流、持久化会话、Vibe Usage 模型名、mactop、Ollama 指标、桌面/移动端网页截图、构建结果和独立评分。确实需要过程录像时可显式设置 `SCREEN_RECORDING_MODE=screen`。

在 `runs/_queue/stop-after-current` 存在时，队列不会提交下一项。当前项目结束后会安全退出，便于日间运行窗口收尾；移除该文件后可从第一个未完成项目继续。


## Qwen4 原生七题入口（0.4.11）

从仓库根目录使用 [`native_frontend_eval.py`](../scripts/benchmark/native_frontend_eval.py)，默认运行 01、02、04–08，发送各题原始 `prompt.txt`，仅复制干净 Starter。工作区默认位于 `~/.cache/local-llm-benchmark/native-evals/<run-id>/<project>`，`runs/<run-id>/workspaces/<project>` 是链接；`--workspace-root` 可改为其他仓外路径，所有父级 Git 仓库均会被拒绝，防止父仓库状态进入模型上下文。

Claude Code 2.1.339 使用 `--safe-mode`、私有配置目录、空设置来源与空外接 MCP；原生 builtin 插件及 skills 目录保留。Bash/Read/Write/Edit/Glob/Grep 六工具只检查启动请求，后续原生 helper 可省略工具。effort 固定 `max`，本轮服务映射为 `xhigh`，时延应按该设置解释。

正式运行使用已装 Playwright 与匹配 Chromium 的评测虚拟环境 Python，保留 `bin/python` 符号链接路径；生成前预检缺失依赖。命令示例见[脚本说明](../scripts/README_CN.md#qwen4-通用评测入口0411)。浏览器采用 `channel="chromium"` 的新 headless，保存 browser version 和实际 WebGL renderer，不预设 GPU 后端。模型退出后仅清理精确匹配本题工作区 CWD、且重复 PID 身份核验一致的遗留 Vite 进程，身份不符不发送信号。

本轮采集 macmon 约 1Hz DC 输入功耗，无需 sudo，非墙插实测；旧 mactop total 双计口径不可混用。恢复运行按各次 Agent/流水线区间累计耗时与能量，排除中断空档；后补浏览器验收另记阶段与功耗。

CLI 退出成功、构建成功、独立视觉和交互验收是不同证据。控制器误将虚拟环境 Python 符号链接解析到基础解释器会导致缺 Playwright；由此产生的缺图规则分是验收工具失败，不能作为模型质量结论。实际环境补验收后，七题为 5 完整、2 部分（机械生命博物馆、梦境星球）、0 无法运行；“完整”仅指原型主要要求，不等于商用品质。源码、截图和具体行为证据见 [Qwen4 独立验收汇总](../artifacts/Qwen4本机评测/数据与复现/原生前端汇总.json)。

## 公平性规则

- 本地和云端必须从相同 Starter SHA-256 清单开始。
- 不人工修改模型产物。
- 每个任务固定从任务目录 `prompt.txt` 发送同一句纯文本提示词（工作区不再附带 `TASK.md`）。
- 构建、浏览器检查和评分在 Agent 退出后独立执行。
- 功耗采样仅在无其他重型任务时有效；历史需 sudo 的采集器无权限时记录为未采集，Qwen4 的 macmon DC 输入采集无需 sudo。
- `ollama ps` 的 GPU 百分比仅表示模型 offload，不能当作实时 GPU 利用率。
