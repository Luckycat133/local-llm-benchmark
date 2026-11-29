# DeepSeek V4 Flash 本地能力边界评测

中文文件夹导航见 [`PROJECT_MAP_CN.md`](../PROJECT_MAP_CN.md)。DeepSeek 旧视频未复制到本仓库（历史归档记录）；三个前端 Agent 项目的汇总见 [`frontend-comparison/docs/FRONTEND_RESULTS_CN.md`](../frontend-comparison/docs/FRONTEND_RESULTS_CN.md)。

这套脚本用于测量本机 Ollama 模型的实际能力边界。它把以下结果分开记录：

- KV Cache 最大可分配上下文
- 最大可用真实输入
- 长上下文检索正确率
- 冷缓存和热缓存速度
- 最大连续输出及 decode 衰减
- 大输入加大输出的组合压力
- 逻辑、找 Bug、六文件代码库和 Agent 表现
- 最高稳定档复测与受控失败后的恢复

旧版 `ctx_scan.py` 和 `resume_160k.py` 仅作为探索性记录，不会混入汇总报告。

## 环境

- macOS
- 当前完整依赖环境：Python 3.12 或更高版本（NumPy 2.5.3 与 SciPy 1.18.1 的既有要求）；独立 VLM/OptiQ 安装方式见[项目 README](../README.md#当前依赖环境047)。
- Ollama 运行在 `127.0.0.1:11434`
- 默认模型：`deepseek-v4-flash:q8`

需要修改模型或安全阈值时，编辑 `configs/benchmark_config.json`。实际运行开始后不要修改配置；续跑会检查配置哈希与模型 digest。

## 三步运行

```bash
cd ~/deepseek-v4-benchmark
python3 scripts/benchmark/benchmark.py doctor
python3 scripts/benchmark/benchmark.py plan
python3 scripts/benchmark/benchmark.py run
```

整个边界评测预计需要 2–4 天。按 `Ctrl-C` 会先保存当前状态；之后继续：

```bash
python3 scripts/benchmark/benchmark.py run --resume
```

也可以分阶段运行：

```bash
python3 scripts/benchmark/benchmark.py run --phase baseline,allocation
python3 scripts/benchmark/benchmark.py run --phase context,cache --resume
python3 scripts/benchmark/benchmark.py run --phase depth_decode,aggregation --resume
python3 scripts/benchmark/benchmark.py run --phase output,combined --resume
python3 scripts/benchmark/benchmark.py run --phase reasoning,repo,stability --resume
```

注意：`--resume` 会打开最近一次 run。需要指定时使用 `--run-id YYYYMMDD-HHMMSS`。

## 测试脚本而不跑大模型

只走状态机和报告路径：

```bash
python3 scripts/benchmark/benchmark.py run --dry-run --run-id dry-run
```

低成本调用 Ollama：

```bash
python3 scripts/benchmark/benchmark.py run --smoke --run-id smoke-test
```

Smoke test 只使用 2K–32K 上下文和几十个输出 token，不能作为评测结果。

## 生成报告

```bash
python3 -m pip install -r requirements.txt
python3 scripts/benchmark/report.py
```

产物位于：

```text
runs/<run-id>/REPORT.md
runs/<run-id>/VIDEO_NOTES.md
runs/<run-id>/charts/
```

## 录制证据

评测默认保存完整终端输出、JSONL、资源采样、压缩 prompt 和完整响应，但不会默认截图整个屏幕。

只有确认屏幕没有隐私内容后，才能显式启用周期截图：

```bash
python3 scripts/benchmark/benchmark.py run --capture-screen
```

长达几天的测试不建议录制成一个连续视频。报告会列出最后成功、首次失败和稳定性测试的时间点，适合之后补录关键画面。

## Claude Code 实战

Repo 阶段会生成：

```text
runs/<run-id>/raw/agent_workspace/
```

打开其中的 `AGENT_TASK.md`，让 Agent 修复项目，然后运行：

```bash
cd runs/<run-id>/raw/agent_workspace
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

该结果属于模型、代理层、工具协议和 Agent 客户端的整体表现，不等同于纯模型能力。

Agent 完成修改后可自动评分并写回报告数据：

```bash
python3 scripts/benchmark/agent_score.py --run-id <run-id>
python3 scripts/benchmark/report.py --run-id <run-id>
```

新的中档工程矩阵、1M 不限输出、五个 Agent 任务和功耗采集的完整执行顺序见 `TASKS.md`。Agent 五题使用 `agent_tasks.py`，可选功耗使用 `power_probe.py`。

## 安全规则

测试会主动增加内存和 swap 压力，但会在以下情况受控停止：

- Ollama OOM、runner 退出或 API 断开
- Ollama 实际分配低于请求值
- macOS 内存压力持续 critical 60 秒
- 剩余磁盘低于 30 GiB 或卷容量的 10%，取更大者

脚本不会重启 Mac、杀死无关进程或修改全局 Ollama 设置。

## 测试 1M 真实输入与不限输出边界

这项测试固定 1M 上下文并使用 `num_predict=-1`。它先直接尝试接近 1M 的真实输入，首个输出 chunk 作为输入处理成功的证据，随后继续生成直到模型自行停止、上下文耗尽或发生资源失败。若首 token 前发生 OOM，再以已经通过的 256K 为下界做二分：

```bash
python3 scripts/benchmark/input_memory_boundary.py --dry-run --run-id boundary-dry
python3 scripts/benchmark/input_memory_boundary.py --run-id input-boundary-1m-20260809
```

中断后继续：

```bash
python3 scripts/benchmark/input_memory_boundary.py --resume --run-id input-boundary-1m-20260809
```

结果写入 `runs/<run-id>/INPUT_MEMORY_BOUNDARY.md`。如果接近 1M 的首次测试通过，就说明在模型支持的上下文范围内没有观察到输入 OOM，不需要继续二分。
