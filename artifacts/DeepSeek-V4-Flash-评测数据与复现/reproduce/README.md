# 复现方法

## 环境

- macOS 或 Linux
- Python 3.10+
- Ollama
- 已导入的 DeepSeek V4 Flash GGUF
- 可选：`mactop`，用于 Apple Silicon 功耗与资源采样

Windows 建议使用 WSL2；如果只想运行 Ollama，也可以在 PowerShell 中调用相同的 HTTP API。模型下载、分片合并和导入见上级目录的《下载与部署教程》。

## 1. 安装依赖

```bash
cd reproduce
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

Windows PowerShell 激活虚拟环境：

```powershell
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## 2. 修改模型名

打开 `configs/benchmark_config.json`，确认模型名与你的 `ollama list` 一致。默认值：

```text
deepseek-v4-flash:q8
```

## 3. 先看执行计划

下面的命令不会加载模型：

```bash
python3 scripts/benchmark/benchmark.py plan
```

## 4. 分阶段运行

一次只跑一个阶段，便于中断后恢复：

```bash
python3 scripts/benchmark/benchmark.py run --phase context --run-id context-test
python3 scripts/benchmark/benchmark.py run --phase depth-decode --run-id decode-test
python3 scripts/benchmark/benchmark.py run --phase cold --run-id cold-load-test
```

查看全部参数：

```bash
python3 scripts/benchmark/benchmark.py run --help
```

如需继续同一批次：

```bash
python3 scripts/benchmark/benchmark.py run --phase context --run-id context-test --resume --retry-failed
```

## 5. 输入边界

边界测试会消耗大量内存和时间，先从机器明确可承受的目标开始：

```bash
python3 scripts/benchmark/input_memory_boundary.py \
  --run-id boundary-test \
  --single-target 327680
```

继续搜索：

```bash
python3 scripts/benchmark/input_memory_boundary.py \
  --run-id boundary-test \
  --high-target 393216 \
  --resolution 8192 \
  --resume
```

判断成功必须使用服务端实际 `prompt_eval_count` 和正常结束状态，不能只看请求是否发出。

## 6. 五道 Coding Agent 题

先复制固定题目到隔离目录：

```bash
python3 scripts/benchmark/agent_tasks.py --run-id agent-test prepare
```

然后使用你的 Agent CLI 运行单题。`{workspace}` 与 `{prompt_file}` 会由脚本替换：

```bash
python3 scripts/benchmark/agent_tasks.py --run-id agent-test run \
  --task failing_test_fix \
  --command-template 'YOUR_AGENT_COMMAND --workspace {workspace} --prompt-file {prompt_file}' \
  --timeout-seconds 0
```

完成后独立评分：

```bash
python3 scripts/benchmark/agent_tasks.py --run-id agent-test score
```

其余题目名称：`rest_endpoint`、`cross_file_flow`、`sql_injection`、`large_repo_change`。

## 7. 结果位置

默认结果写入 `runs/<run-id>/`。公开分享前请先删除或清理原始日志中的绝对路径、主机名、提示词和环境变量。默认不要加 `--capture-screen`，除非你确实需要录屏并已关闭通知。

## 8. 生成图表

在资料包根目录执行：

```bash
python3 reproduce/scripts/make_charts.py
```

图表会输出到 `charts/`。

