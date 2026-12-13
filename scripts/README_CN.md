# 脚本

- `report_generator.py`：从已确认的评测数据生成报告、图表、CSV 和离线 HTML。
- `report/build_standalone_demos.mjs`：把九个 Vite 前端成品的 CSS/JS 内联为可直接双击打开的 `standalone.html`。
- `report/validate_presentation.mjs`：用 1920×1080 浏览器逐个验证九个 Demo 和 23 页视频演示，输出截图与结构检查报告。

## Qwen4 评测工具（0.4.13）

[从这里开始](../docs/qwen4-reproduction.md)。运行前查 [verified_shards](../docs/verified-shards.md)，串行任务用 [serial_handoff](../docs/serial-handoff.md)。前端、整卷和逐请求计数见 [native_campaign](../docs/native-campaign.md)，实际工作见 [office_review](../docs/office-review.md)。离线报告由 `report/build_qwen4_report.py` 重建，课件、游戏验收与目录导出工具在 `report/qwen4/`。

## Qwen3.8 交付复现

以下命令只读取现有原始证据，不启动模型：

```bash
.venv/bin/python scripts/report/qwen38_mlx_comparison_charts.py
.venv/bin/python scripts/report/qwen38_yarn_quality_charts.py
.venv/bin/python scripts/report/quantization_comparison_charts.py
python3 scripts/report/update_qwen38_q8_manifest.py
```

输出按用途分层：

- `artifacts/Qwen3.8-Q8完整评测/图表/`：Q8单模型图表。
- `artifacts/Qwen3.8-Q8完整评测/前端成品/`：7个独立HTML。
- `artifacts/Qwen3.8-Q8完整评测/数据与复现/`：工作簿、CSV/JSON、来源清单和SHA256。
- `artifacts/Qwen3.8量化对比/图表/`：四模型对比图表。
- `artifacts/Qwen3.8量化对比/数据与复现/`：对比工作簿、规范化JSON/CSV、来源清单和SHA256。

具体证据边界和校验命令见两个交付目录中的`数据与复现/复现说明.md`。旧互动页面的九个 Demo 和23页演示仍由本节上方原脚本维护，与Qwen3.8的7个正式前端成品不是同一套产物。

评测运行时脚本集中在 `scripts/benchmark/`；`runs/` 里的历史命令和复现流程统一从这里调用。公共底座按职责分层：

- `benchmark_io.py` / `benchmark_memory.py` / `benchmark_telemetry.py`：原子落盘（独立暂存目录 + `fsync` + `os.replace`）、macOS 内存/Swap 探针、后台资源与 macmon DC 输入功耗采样；保留 `mactop` 以兼容旧运行。
- `mlx_profile_runner.py` / `benchmark_prompts.py`：模型配置模板展开、Ollama Modelfile 渲染、子进程组无泄漏启停与确定性评测提示词生成。
- `ollama_client.py` / `benchmark_phases_scaling.py` / `benchmark_phases_tasks.py` / `report_charts.py`：`benchmark.py` 与 `report.py` 拆出的客户端、上下文缩放、任务评测与图表绘制模块。
- `speedbench_backends.py` / `speedbench_metrics.py`：SPEED-Bench 三后端流式客户端与分层抽样/汇总报表模块。
- `yarn_composite.py` / `yarn_llama_client.py` / `yarn_report.py`：YaRN 综合题构造/独立评分、`llama-server` 生命周期控制与对比汇总模块。
- `dflash_common.py` / `scripts/report/chart_theme.py`：DFlash2 / MTP 投机解码配对评分公共层与 Matplotlib 报告图表公共主题层。

## SPEED-Bench v1.1 统一测速套件

已按 NVIDIA `SPEED-Bench` v1.1 协议重构核心测速脚本（`speedbench.py`、`prepare_speedbench.py`、`bonsai_speed.py`、`q4_optiq_speed.py`、`ollama_dflash_pair.py`、`quantization_speed_queue.py`），统一支持 **Ollama**（`/api/chat` + `server.log` speculative stats，覆盖 `qwen3.8*` 与 `inkling-2-mini:latest`）、**PrismML / llama.cpp `llama-server`** 以及 **`mlx_vlm.server`**（`/v1/chat/completions` SSE `timings`）：

```bash
# 1. 准备数据集（存入仓库 data/speed-bench/，已配置 gitignore）
python3 scripts/benchmark/prepare_speedbench.py --config qualitative --num-samples 44

# 2. Ollama 模型测速（如 inkling-2-mini:latest / qwen3.8-abliterated:27b-dflash）
python3 scripts/benchmark/q4_optiq_speed.py --run-id inkling-sb-qual --model inkling-2-mini:latest --config qualitative --quick

# 3. Bonsai 2.5 llama-server 测速（需先在 Bonsai-demo 启动服务）
python3 scripts/benchmark/bonsai_speed.py --run-id bonsai25-sb-8k --config throughput_8k --quick

# 4. 四臂 OFF/ON 配对 SPEED-Bench 测试（可带 --server-pid 校验证据）
python3 scripts/benchmark/ollama_dflash_pair.py --dataset speedbench --plan

# 5. 串行队列调度计划检查（离线无副作用）
python3 scripts/benchmark/quantization_speed_queue.py --plan --config throughput_8k
```

输出统一写入 `runs/<run-id>/`：`configuration.json`、`timing.json`、`acceptance_rate.json`、`specbench.json`、`specbench_responses.jsonl`、`summary.csv` 与 `REPORT_CN.md`。

## Qwen3.8 MLX 多模态紧凑测试

`qwen38_mlx_multimodal_eval.py` 使用本地 `mlx-vlm 0.6.8`，加载同一份
Qwen3.8-27B 8-bit 权重，依次测试 OCR、空间关系、图表读取和多图比较。
测试结果保存在固定 run-id 的追加式 `results.jsonl`、`state.json`、
`scorecard.json` 和原始回答中。

```bash
.venv/bin/python scripts/benchmark/qwen38_mlx_multimodal_eval.py --self-test
scripts/benchmark/run_qwen38_mlx_multimodal.zsh
```

外层脚本只允许 09:00–21:00 启动，运行前临时卸载文本版 MLX 服务以避免重复
加载模型，并在退出时恢复服务。完成后运行
`.venv/bin/python scripts/report/qwen38_mlx_comparison_charts.py` 生成多模态图表。

## Qwen3.8 YaRN 综合评测

`yarn_context_eval.py` 使用同一个 Q8/MTP 模型文件，直接调用 Ollama 随附的
`llama-server`，显式对比原生 256K、YaRN 2×/512K 和 YaRN 4×/1M。
它不是每次只测一个小项目：每个上下文档位的一次请求会同时得到位置注意力、
多跳推理、聚合、时间排序、抗提示注入、证据、持续输出、Prefill、TTFT、Decode、
RAM、Swap、功耗、温度和能耗。

只查看计划或验证生成器/评分器，不加载模型：

```bash
python3 scripts/benchmark/yarn_context_eval.py plan --matrix full
python3 scripts/benchmark/yarn_context_eval.py self-test
```

完整测试共 16 次综合请求；快速测试共 9 次：

```bash
./scripts/benchmark/run_qwen38_yarn_suite.zsh full
./scripts/benchmark/run_qwen38_yarn_suite.zsh quick
```

脚本不会给模型请求设置运行超时。中断后使用原运行 ID 恢复：

```bash
python3 scripts/benchmark/yarn_context_eval.py run \
  --matrix full --run-id <原运行ID> --resume
```

输出位于 `runs/<运行ID>/`：`results.jsonl`、`state.json`、`summary.csv`、
`comparisons.csv`、`scorecard.json`、`REPORT_CN.md`，以及压缩的提示词/回答、
llama-server 日志、资源和 mactop 原始采样。若检测到另一个 Ollama 模型任务或
`llama-server`，脚本会拒绝并发启动。


## Qwen4 通用评测入口（0.4.11）

- `benchmark/context_speed_sweep.py`：配置来自 `configs/mlx_speedbench_profiles.json`；支持 `--contexts`、`--repeats`、`--output-tokens`、`--start-server`、`--server-overrides-json`、`--resume` 和只读 `--plan`。额外服务参数以 JSON 字符串数组传入并写入配置快照，不修改共享 crouter 设置。
- `benchmark/speculative_compare.py`：在支持新版 Qwen4 的独立 oMLX 环境运行；每个 AR/DFlash2/MTP 臂使用新进程，保留实际终态、采样、输出 token、原生推理日志、内存及功耗。与此前 Qwen3.8 的 32K / Prefill256 / 思考采样口径对齐。MTP 使用 target 权重内嵌预测头，不另找 sidecar；`--mtp-depth` 设置自适应深度上限，不传时使用运行时默认值。本轮默认实际上限为 3，中位 106.1709 tok/s；已完成上限 4（n=1，108.3824 tok/s）与上限 7（n=3，中位 108.6478 tok/s）补测，上限 7 贪心输出 1203 tokens 与原 AR/DFlash2/MTP 完全一致。补测是顺序调优，单列于 [MTP 深度补测](../artifacts/Qwen4本机评测/数据与复现/MTP深度补测.json)，不替换原九次交错配对。DFlash2 +35.8% 仅对应默认上限 3，不能称为最终性能上限。
- `benchmark/native_frontend_eval.py`：默认七题为 01、02、04–08；依赖 Claude Code、npm、Playwright 和 macmon。仅原始 `prompt.txt` 与干净 Starter，不注入项目脚手架或个人 MCP/规则。`--resume` 保留工作区与 Claude session；生成结束后再构建和截图，不能把源码规则分当成完整交互或视觉验收。可选 `--full-context-output`（0.4.12，默认关闭）：在 `/v1/messages` 转发前读取本地 `/status` 的 `capabilities.max_context_tokens`，将原生客户端默认 `max_tokens`（如 `32000`）放宽为真实模型上下文窗口，由 Splash 后端按已分词 prompt 夹至剩余上下文；同时保存 `request-*.client-request.json`、`request-*.request.json` 与 `request-*.output-policy.json`，并将 `output_policy: "full_remaining_model_context"` 写入 `config.json`。若 `/status` 缺少有效正整数上下文能力，代理返回 HTTP `502` 拒绝转发而不回退旧上限；默认关闭时与旧 run/`--resume` 完全兼容，且 Agent 仍不设总超时或轮数限制。海洋与火车题 `thinking=low` 单轮补测已完成（正式 run `qwen4-native-unsloth-engram8-low-ocean-train-20261212-isolated`，见[对照报告](../artifacts/Qwen4本机评测/海洋火车Low补测/对照报告.md)）：采用 Unsloth 混合 Q4 主干 + 8bit Engram、无 LoRA 及完整剩余上下文输出，海洋达 `137.72 tok/s`、`26.9 s`、`0.455 Wh`、**部分**（独立 HTML 可运行，默认工程入口未接入），火车达 `144.43 tok/s`、`122.0 s`、`2.124 Wh`、**完整（原型）**；因权重量化、Engram 及输出策略与旧 `oQ4e` `max`/`xhigh` 基线不同，结果单列且不可直接作为纯 `low` 因果对照。


完整Q8海洋同题补测已完成（`qwen4-native-fullq8-low-ocean-20261212`）：[对照报告](../artifacts/Qwen4本机评测/海洋Q8对照/对照报告.md)、[截图对照](../artifacts/Qwen4本机评测/海洋Q8对照/对照页面.html)。固定 MLX Community 完整 affine8/group64 主干及 Engram，12片59.883GB权重全部SHA256通过；同一原生客户端与后端low、无LoRA、不加额外输出/思考/轮数/整题时限。2次请求实测 Decode **84.36 tok/s**、Prefill **2439.83 tok/s**、Agent **68.9s / 1.124Wh**，输出4696/思考148 tokens（3.15%），GPU在用峰值38.99GiB。独立页面能运行，但水面白斑、多边形和低角度黑白条带明显，WebGL有贴图类型警告，手机pointercancel使完整拖动未通过；本轮没有改善前轮Q4效果。Q8从外置SSD读取，Q4基线为内置SSD，来源和Engram分组亦不同，速度差包含这些条件。前轮Q4海洋独立HTML已按用户标准接受，默认首页问题单列，原严格评分和旧run保留。
- 新运行以无需 sudo 的 macmon DC 输入传感器按约 1Hz 记录整机功耗，属于 DC 输入而非墙插实测。mactop 兼容采集器仍保留，其 total 曾出现双计，不能与 macmon DC 口径混用。原始文件、功率来源、时间加权积分覆盖和缺失区间可追溯。
- 模型下载、散列校验、服务加载、推理完成、独立评分分别记录；不要从 `--plan` 或脚本存在推断评测成功。所有权重路径通过 `MODEL_LIBRARY_ROOT` 配置。
- [benchmark/export_native_frontend_eval.py](benchmark/export_native_frontend_eval.py)：必传 `--run-dir` 与 `--output-dir`，从正式七题原始 run 导出逐请求 CSV 与性能 JSON；性能导出不生成视觉质量结论。
- [report/build_qwen4_report.py](report/build_qwen4_report.py)：默认读取 `artifacts/Qwen4本机评测/`，可用 `--artifact-root` 指定其他成果根目录；从入库数据和 `数据与复现/视频选题方案.json` 重建报告，不依赖 scratch 文件。[实际重建命令](../artifacts/Qwen4本机评测/数据与复现/复现说明.md#从已保存数据重建性能与报告)不调用模型。

原生工作区默认是 `~/.cache/local-llm-benchmark/native-evals/<run-id>/<project>`，证据目录 `runs/<run-id>/workspaces/<project>` 为链接。`--workspace-root` 也必须位于所有 Git 仓库之外，避免 Claude Code 注入父仓库状态。`--safe-mode`、私有配置、空 `--setting-sources` 和空外接 MCP 隔离个人规则；Claude Code 2.1.339 仍保留 builtin 插件与 skills 目录。Bash/Read/Write/Edit/Glob/Grep 六工具仅作启动门禁，后续原生 helper/压缩请求允许省略工具并保留记录。effort 为 `max`，本轮后端映射为 `xhigh`。

实际执行前，脚本在当前 Python 环境预检 Playwright 导入与 Chromium 可执行文件。请直接调用虚拟环境 `bin/python`，不要先用 `Path(...).resolve()` 或 `realpath` 取基础解释器。以下从仓库根目录运行，路径须替换为各自环境；每次正式运行使用新的 run-id：

```sh
export MODEL_LIBRARY_ROOT=/path/to/models
export EVAL_PYTHON=/path/to/evaluation-venv/bin/python
export PAIRED_PYTHON=/path/to/omlx-venv/bin/python
"$EVAL_PYTHON" -m playwright install chromium
"$EVAL_PYTHON" scripts/benchmark/native_frontend_eval.py \
  --run-id example-native-new --base-url http://127.0.0.1:11571 \
  --model local/qwen4-35b-a3b-q4
# 需要按本地 /status 上下文窗口放开原生 32K 输出上限时，显式追加 --full-context-output（可先加 --plan 核对）
"$PAIRED_PYTHON" scripts/benchmark/speculative_compare.py \
  --profile qwen4-splash-q4 --run-dir runs/example-mtp-depth4-new --mtp-depth 4
```

浏览器使用 `channel="chromium"` 的完整 Chromium 新 headless；`browser-runtime.json` 记录版本，页面事实记录实际 WebGL renderer，不能据 headless 模式推断硬件或软件 GPU 后端。原生模型退出后，只对 Vite 命令且 CWD 精确匹配本题工作区的遗留进程重复核验 PID/启动时间/命令身份，再发送 SIGTERM；身份变化或无法确认则保留，记录 `preview-cleanup.json`。

`--resume` 的 Agent 与流水线区间分别保留，汇总耗时和能量只累计各次运行区间，排除中断空档。生成/构建成功与浏览器验收分开判断；若控制器误用基础 Python 导致缺 Playwright，缺图规则分属于验收工具失败，不能解释为模型质量。后补独立视觉与交互复验需单独记录浏览器环境、结果及功耗。

本轮实际配对环境为 Python 3.12.15、MLX 0.32.5、mlx-lm `0.32.3.dev8+g0d4d3d04f`、Neywa-Labs mlx-vlm fork **0.8.1**（`36494b42c7676081aa3c14878b3175b90c2fedf4`）、oMLX 0.8.6rc1、Transformers **5.25.1**；验收环境为 Playwright 1.65.3。获取权重时的环境不能代替实际推理环境，完整记录见[运行环境](../artifacts/Qwen4本机评测/数据与复现/运行环境.json)。
