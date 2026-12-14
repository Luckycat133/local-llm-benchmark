# 脚本

- `report_generator.py`：从已确认的评测数据生成报告、图表、CSV 和离线 HTML。
- `report/build_standalone_demos.mjs`：把九个 Vite 前端成品的 CSS/JS 内联为可直接双击打开的 `standalone.html`。
- `report/validate_presentation.mjs`：用 1920×1080 浏览器逐个验证九个 Demo 和 23 页视频演示，输出截图与结构检查报告。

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

- `benchmark_io.py` / `benchmark_memory.py` / `benchmark_telemetry.py`：原子落盘（独立暂存目录 + `fsync` + `os.replace`）、macOS 内存/Swap 探针、后台资源与 `mactop` 功耗采样。
- `mlx_profile_runner.py` / `benchmark_prompts.py`：模型配置模板展开、Ollama Modelfile 渲染、子进程组无泄漏启停与确定性评测提示词生成。
- `ollama_client.py` / `benchmark_phases_scaling.py` / `benchmark_phases_tasks.py` / `report_charts.py`：`benchmark.py` 与 `report.py` 拆出的客户端、上下文缩放、任务评测与图表绘制模块。
- `speedbench_backends.py` / `speedbench_metrics.py`：SPEED-Bench 三后端流式客户端与分层抽样/汇总报表模块。
- `yarn_composite.py` / `yarn_llama_client.py` / `yarn_report.py`：YaRN 综合题构造/独立评分、`llama-server` 生命周期控制与对比汇总模块。
- `dflash_common.py` / `scripts/report/chart_theme.py`：DFlash2 / MTP 投机解码配对评分公共层与 Matplotlib 报告图表公共主题层。

## SPEED-Bench v1.1 统一测速套件

用同一 run-id 续跑时，须保留原模型、后端地址、数据选样、采样和运行参数；改用不同
配置请给新 run-id。新 run 还记录实际有序选题及其文本的 SHA-256，不接受同一路径下
已换内容的语料。发现不一致会先拒绝，既不连接后端，也不改原记录。旧配置若没有
选题 SHA-256 或 keep_alive 记录，只核对已记录字段，不会回写或补造原配置。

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
