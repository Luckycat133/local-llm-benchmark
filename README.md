# 本地大模型评测项目 (local-llm-benchmark)

这里集中保存 Apple Silicon 平台（Mac Studio / Mac mini）本地运行大模型（Qwen4、Qwen3.8-27B 与 DeepSeek-V4-Flash）及其多量化版本的评测代码、原始数据、整理后图表、前端 Agent 成品与项目级评测 skills。

## Qwen4 复现和排障（0.4.13）

[复现指南](docs/qwen4-reproduction.md) · [公开数据与 21 份可交互作品](https://drive.google.com/drive/folders/1vOUepTMmOVCYQiKkUcda58YMRNwg073-) · [逐请求数据](artifacts/Qwen4本机评测/数据与复现/量化与游戏逐请求.csv)

建议先检查权重和原生客户端身份，再按同一计划串行执行。新工具覆盖分片续传、退出事件接力、四种量化和两份草稿对照、整卷四档、办公题复核及脱敏目录导出。报告从仓库内的脱敏记录重建，保留失败样例和缺失计数。

0.4.11 的 Agent 流采集先确认原始证据可写，初始化或写盘失败会回收本次子进程；正常任务仍不设总时限。

## Qwen4 原生评测工具（0.4.11）

本轮成果入口：[Qwen4 本机评测报告](artifacts/Qwen4本机评测/评测报告.html)、[数据索引](DATA_INDEX_CN.md#qwen4-本机评测0411)与[复现说明](artifacts/Qwen4本机评测/数据与复现/复现说明.md)。

模型身份、运行状态和证据以每次新建的 `runs/<run-id>/` 为准。Qwen4 使用官方基模的 MLX Community Q4 转换，不能称为 Qwen 作者直接发布的 MLX 权重。含 MTP 的转换包若没有 `tokenizer.json`，Splash 使用单独、可追溯的官方 `tokenizer-compat` 加载视图，原权重包保持不变。

```sh
# 仅查看配置，不加载模型。MODEL_LIBRARY_ROOT 应包含已校验的权重与草稿。
export MODEL_LIBRARY_ROOT=/path/to/models
python3 scripts/benchmark/context_speed_sweep.py --profile qwen4-splash-q4 --run-id example-context --plan
python3 scripts/benchmark/speculative_compare.py --profile qwen4-splash-q4 --run-dir runs/example-pair --plan
python3 scripts/benchmark/native_frontend_eval.py --run-id example-frontend \
  --base-url http://127.0.0.1:11571 --model local/qwen4-35b-a3b-q4 --plan
```

`context_speed_sweep.py` 用运行时 tokenizer 校准输入长度，以独立 `cache_salt` 和实际缓存计数确认冷 KV，分别保留原生计数、Prefill/Decode、首字延迟、资源与原始流。`speculative_compare.py` 使用独立 oMLX 0.8.6rc1 进程配对 AR、DFlash2 和新版原生 MTP，保持 32K、Prefill256、相同采样与主权重。`native_frontend_eval.py` 默认运行此前的七个前端项目（01、02、04–08），只发送原始单句提示词，使用原生 Claude Code 的 safe mode、私有配置目录、空 MCP 和内建工具；Agent 没有整题总超时，构建与浏览器评分独立进行，视觉和交互仍需逐项复核。

原生工作区默认位于仓外 `~/.cache/local-llm-benchmark/native-evals/<run-id>/<project>`，`runs/<run-id>/workspaces/<project>` 仅为链接；`--workspace-root` 可另选仓外路径，检测到任何父级 Git 仓库会拒绝运行。Claude Code 2.1.339 的 `--safe-mode` 保留原生 builtin 插件与 skills 目录；空设置来源和空外接 MCP 不代表删除原生能力。六核心工具 Bash/Read/Write/Edit/Glob/Grep 只在启动请求执行门禁，后续原生 helper 请求可省略工具。effort 使用 `max`，本轮服务映射为 `xhigh`，因此本轮时延不代表客户端默认 effort。

0.4.12 为 `native_frontend_eval.py` 新增可选 `--full-context-output`（默认关闭，不改变旧 run 与 `--resume` 配置兼容）：启用后代理从本地 `/status` 读取 `capabilities.max_context_tokens`，将原生 Messages 请求的 `max_tokens`（默认 `32000`）替换为真实模型上下文窗口，由本地 Splash 后端按当前 prompt 长度夹至剩余上下文，不另设人为输出上限，同时落盘 `*.client-request.json`、`*.request.json` 与 `*.output-policy.json`；若无法取得有效上下文能力则直接返回 HTTP `502` 拒绝转发。Agent 仍无整题时限与轮数限制。海洋与火车题 `thinking=low` 单轮补测已完成（正式 run `qwen4-native-unsloth-engram8-low-ocean-train-20261212-isolated`，见[对照报告](artifacts/Qwen4本机评测/海洋火车Low补测/对照报告.md)）：使用 Unsloth 混合 Q4 主干 + 8bit Engram、无 LoRA 及完整剩余上下文输出，海洋达 `137.72 tok/s`、`26.9 s`、`0.455 Wh`、**部分**（独立 HTML 可运行，默认工程入口未接入），火车达 `144.43 tok/s`、`122.0 s`、`2.124 Wh`、**完整（原型）**；因权重量化、Engram 及输出策略与旧 `oQ4e` `max`/`xhigh` 基线不同，结果单列且不可直接作为纯 `low` 因果对照。


完整Q8海洋同题补测已完成（`qwen4-native-fullq8-low-ocean-20261212`）：[对照报告](artifacts/Qwen4本机评测/海洋Q8对照/对照报告.md)、[截图对照](artifacts/Qwen4本机评测/海洋Q8对照/对照页面.html)。固定 MLX Community 完整 affine8/group64 主干及 Engram，12片59.883GB权重全部SHA256通过；同一原生客户端与后端low、无LoRA、不加额外输出/思考/轮数/整题时限。2次请求实测 Decode **84.36 tok/s**、Prefill **2439.83 tok/s**、Agent **68.9s / 1.124Wh**，输出4696/思考148 tokens（3.15%），GPU在用峰值38.99GiB。独立页面能运行，但水面白斑、多边形和低角度黑白条带明显，WebGL有贴图类型警告，手机pointercancel使完整拖动未通过；本轮没有改善前轮Q4效果。Q8从外置SSD读取，Q4基线为内置SSD，来源和Engram分组亦不同，速度差包含这些条件。前轮Q4海洋独立HTML已按用户标准接受，默认首页问题单列，原严格评分和旧run保留。

实际运行须使用装有 Playwright 与匹配 Chromium 的评测虚拟环境；调用其 `bin/python` 时保留符号链接路径，不要 `.resolve()` 到基础解释器。脚本在生成前预检依赖，浏览器使用 `channel="chromium"` 的新 headless，保存版本与实际 WebGL renderer，GPU 后端以记录为准。命令和验收边界见[脚本说明](scripts/README_CN.md#qwen4-通用评测入口0411)。

新工具的整机功耗以无需 sudo 的 macmon DC 输入传感器按约 1Hz 采集，并记录时间加权积分、采样覆盖与缺失区间；这不是墙插电表实测。旧 mactop total 曾出现双计，保留作兼容证据，不能与 macmon DC 输入混用。Apple Silicon 的 GPU 使用内存、驱动预留内存、进程 RSS 与整机已用内存分别报告。早期 1M 排期估算与后来的 1M 单次冷启动实测分列。

恢复时使用原 run-id 和 `--resume`，配置必须一致；原始流按尝试保留，不覆盖历史。耗时与能量按各次独立运行区间累计，排除中断空档，分别报告 Agent、完整流水线与浏览器复验阶段。`--mtp-depth` 可设 MTP 自适应深度上限；默认实际为 3，补测上限 4/7 已完成，结果单列且不替换原九次配对。既有 DFlash2 +35.8% 仅对应默认上限 3 的配对设置。

七题共 332 次请求、137.8719 分钟 Agent 用时；独立复验为 **5 完整、2 部分、0 无法运行**，部分为机械生命博物馆与梦境星球。“完整”表示本轮可运行原型的主要要求通过，不等于商用品质。七题均通过构建、隔离和独立桌面/手机截图检查；具体证据见[独立验收汇总](artifacts/Qwen4本机评测/数据与复现/原生前端汇总.json)。

## 从哪里开始

- 查看项目地图：[`PROJECT_MAP_CN.md`](PROJECT_MAP_CN.md)
- 查看数据总入口：[`DATA_INDEX_CN.md`](DATA_INDEX_CN.md)
- 长 KV 分块注意力优化适用于半精度输入。float32 使用 MLX 原生运算，以保持与参考路径相同的数值结果。
- 要严格核验历史多模态样本，可把 `LOCAL_LLM_MULTIMODAL_FIXTURE_ROOT` 指向含原始 `manifest.json` 和 `media/` 的目录，再运行 `tests/test_quantization_multimodal_preflight.py`。设置该变量后，缺失视频也会报错。
- 上下文分配测试中断后，用原 run-id 和 `--resume` 继续。粗测和细测均按已保存的成功或失败结果选择下一个候选值。
- 前端 Agent 的终端预览独立读取原始流日志；预览进程卡住时不会阻塞原始记录或 Agent。Agent 结束后预览最多等待 1 秒补读，未读完会停止预览并提示查看完整原始日志；Agent 本身没有新增超时限制。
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

## 当前依赖环境（0.4.7）

完整 VLM/报表环境使用 Apple Silicon、macOS 26 与 Python 3.12+；当前已锁定的 NumPy 2.5.3、SciPy 1.18.1 已要求 Python 3.12。使用独立虚拟环境安装：

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
```

`requirements-security.txt` 集中维护两个环境共用的安全修复版本。VLM 0.6.8 需要 Transformers >=5.14，OptiQ 0.5.19 需要 <5.13，不能装入同一环境。OptiQ 的独立离线测试环境按 CI 的约束安装：

```sh
python3.12 -m venv .venv-optiq
.venv-optiq/bin/python -m pip install -c requirements-security.txt \
  'pytest==9.2.0' 'mlx==0.32.2' 'mlx-lm==0.31.3' 'mlx-optiq==0.5.19'
.venv-optiq/bin/python -m pip check
```

上述命令只安装软件依赖，不下载模型或恢复实验。历史 `runs/`、`artifacts/`、`frontend-comparison/` 和复现目录内的环境记录保持原值；安全更新不能反写历史成绩或用重生成的视频替换缺失原件。

## 运行原则

1. 先执行 `python3 scripts/benchmark/benchmark.py doctor`，确认模型、服务和磁盘状态。
2. 每次正式运行使用新的 `run-id`；恢复旧实验时明确传入原 `run-id` 和 `--resume`。
3. 一次只运行一个本地大模型任务，运行期间不要改配置文件。
4. 结论以 `results.jsonl`、`state.json`、独立评分和资源日志为准，不以模型自述为准。
5. 当前数据入口与硬件分立说明以 [`DATA_INDEX_CN.md`](DATA_INDEX_CN.md) 为准。

在仓库根目录运行 `python -m pytest` 验证维护中的评测工具。crouter 集成测试默认查找同级的 `crouter/`，独立工作树可用 `CROUTER_ROOT` 指向其检出路径。历史 run 和评分夹具中的测试由各自的复现流程调用。

预览渲染在 Agent 结束后按连续 5 秒无写入进展判断卡死；仍在读取的慢速预览可以继续排空，原始流始终单独保存。
