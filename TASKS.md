# DeepSeek V4 Flash 中档工程评测任务

## Qwen3.8-27B Q8 MTP：2026-08-28 当前状态

- [x] 8K–192K 检索、输出衰减、Prefix Cache 与多信息聚合。
- [x] 256K context 分配、237K 实际输入检索、约 250K 输入 + 2K 输出。
- [x] 晚间恢复请求完成并封存 1,168 个功耗样本；该请求无 Prefix KV 命中，作为重新预填充记录。
- [x] `aggregation-253952`：实际输入 247,427、输出 539，全部聚合项正确，功耗采样已封存。
- [ ] 完成五个 Coding Agent、三个前端、长输出/组合、推理/repo/稳定性。
- [ ] 完成原生 256K、YaRN 512K、YaRN 1M 质量与时间矩阵。

精确续跑状态与命令见：`runs/_qwen38-automation/CURRENT_STATE_CN.md`。

## Qwen3.8-27B Q8 MTP：YaRN 质量与时间配对测试（已准备）

- [x] 原生 256K、YaRN 2×/512K、YaRN 4×/1M 三种明确配置。
- [x] 完整 16 档与快速 9 档矩阵；相同长度使用同一提示词、种子、MTP 和 8K 输出上限。
- [x] 一次请求同时测头/中/尾注意力、四跳关联、聚合、时间顺序、缺失项、抗注入、证据和 128 行输出。
- [x] 同时记录 Prefill、TTFT、Decode、总时间、RAM、Swap、GPU/整机功耗、温度与 J/token。
- [x] 独立程序评分、append-only `results.jsonl`、可续跑状态、CSV/JSON/中文报告。
- [x] 已完成不加载模型的生成器、评分器和命令自检。
- [ ] 当前 Qwen 256K 聚合与主套件完成后，再启动 YaRN 正式测试。

正式入口：

```bash
./scripts/benchmark/run_qwen38_yarn_suite.zsh full
```

脚本检测到其他 `llama-server` 或评测进程时会直接拒绝启动，不会并发抢内存。

更新时间：2026-08-25 18:48 CST

## 当前视频交付状态

- [x] 22 页 16:9 中文讲解页，含部署、crouter、上下文、Agent A/B、三版前端、成本、折旧、碳排、产业叙事和 DSpark。
- [x] 22 页按 1920×1080 逐页渲染验收；九个成品网页入口均可加载。
- [x] Preview / 云端 Flash / 0731 的三道前端题全部保留成品与视觉评分，过程证据单独标注。
- [x] 15 段视频统一为 H.264、1920×1080、30fps，并通过 SHA-256 完整性检查。
- [x] Token、API 分时价格、深圳电费、碳排和折旧公式独立复算。
- [x] DSpark OFF/ON、Metal OOM、CPU MoE 放置、Warm Prefill 和跨硬件社区数据已入页；本机辅助权重已删除。
- [x] 当前数据包已生成：`artifacts/package/deepseek-v4-benchmark-data-20260825.tar.gz`，不含视频。

视频按现有成品和实测数据讲解即可；个别缺口采用页面中的近似值或简短脚注，不再追加重跑任务。

下面内容是 2026-08-10 的历史运行手册，用于复现实验，不代表当前仍有任务正在运行。

## 历史运行：上下文边界

- [x] 8K–256K 实际输入与七位置检索。
- [x] 1M KV-cache 分配。
- [x] 8K、32K、64K 长输出。
- [ ] 1,040K 输入 + 多针聚合 + `num_predict=-1`。

当时运行命令：

```bash
caffeinate -dimsu python3 scripts/benchmark/input_memory_boundary.py \
  --run-id input-boundary-1m-20260810
```

查看状态：

```bash
python3 - <<'PY'
import json
from pathlib import Path
p = Path('runs/input-boundary-1m-20260810/state.json')
print(json.dumps(json.loads(p.read_text()), ensure_ascii=False, indent=2))
PY

tail -n 5 runs/input-boundary-1m-20260810/results.jsonl
curl -s http://localhost:11434/api/ps
```

中断时先找到精确 PID，再发送 `SIGINT`；不要杀死其他 Ollama 或 Python 进程：

```bash
ps -axo pid=,command= | grep '[i]nput_memory_boundary.py'
kill -INT <exact-python-pid>
```

恢复：

```bash
caffeinate -dimsu python3 scripts/benchmark/input_memory_boundary.py \
  --resume --run-id input-boundary-1m-20260810
```

长档位运行时另启保守保护器（PID 必须先用 `ps` 精确确认）：

```bash
python3 scripts/benchmark/boundary_guard.py \
  --run-id input-boundary-1m-20260810 \
  --case-id <current-case-id> --pid <exact-python-pid> \
  --interval-seconds 15 --free-percent-floor 7 \
  --pressure-floor 2 --consecutive 3 \
  --first-token-timeout-seconds 28800
```

它每 15 秒记录内存、Swap、压力和系统探针延迟；连续三次越界时保存安全停止记录并卸载指定模型。

## 下一阶段：工程性能曲线

1M 任务终结并确认模型已卸载后执行。不得与 1M 请求并发：

```bash
python3 scripts/benchmark/benchmark.py doctor
python3 scripts/benchmark/benchmark.py run \
  --phase allocation,depth_decode,cache,aggregation \
  --run-id medium-engineering-20260810
```

内容：

- [ ] Context→Decode：1K、8K、32K、64K、128K、192K、256K，各输出 2K。
- [ ] Cold/Warm TTFT：8K、128K，各输出 512。
- [ ] 多针聚合：32K、128K、256K，各输出最多 1K。
- [ ] 关键最高档复测一次；其他点不做三次重复。

预计机器时间：5–8 小时。

中断后恢复：

```bash
python3 scripts/benchmark/benchmark.py run \
  --phase allocation,depth_decode,cache,aggregation \
  --resume --run-id medium-engineering-20260810
```

## Coding Agent 五题

准备互相隔离的工作区：

```bash
python3 scripts/benchmark/agent_tasks.py --run-id medium-engineering-20260810 prepare
```

任务：

- [ ] `failing_test_fix`
- [ ] `rest_endpoint`
- [ ] `cross_file_flow`
- [ ] `sql_injection`
- [ ] `large_repo_change`（prepare 时生成约 820KB 参考树）

运行任意支持“在指定目录读取 TASK.md 并修改代码”的 Agent CLI：

```bash
python3 scripts/benchmark/agent_tasks.py --run-id medium-engineering-20260810 run \
  --task failing_test_fix \
  --command-template 'YOUR_AGENT_COMMAND --workspace {workspace} --task-file {task}'
```

全部评分：

```bash
python3 scripts/benchmark/agent_tasks.py --run-id medium-engineering-20260810 score
```

脚本只以固定测试是否通过判定 solved，不相信 Agent 自述。客户端不能提供的 tool calls、tokens 或重试数保持 `null`。

预计时间：1–3 小时，取决于 Agent CLI。

## 可选功耗

先检查：

```bash
python3 scripts/benchmark/power_probe.py --run-id medium-engineering-20260810 check
```

采样必须由用户在终端明确使用 sudo，脚本不会保存或代输密码：

```bash
sudo python3 scripts/benchmark/power_probe.py --run-id medium-engineering-20260810 sample \
  --case-id decode-8k-power --seconds 60 \
  --result-case-id depth-decode-8192
```

代表场景：8K Decode、128K Prefill/Decode、持续输出。没有权限时标记 skipped，不阻塞主报告。

## 验证与报告

快速验证：

```bash
python3 -m py_compile \
  scripts/benchmark/benchmark.py scripts/benchmark/input_memory_boundary.py scripts/benchmark/agent_tasks.py scripts/benchmark/power_probe.py scripts/benchmark/report.py
python3 -m unittest discover -s tests -v
python3 scripts/benchmark/benchmark.py run --phase depth_decode,aggregation \
  --dry-run --run-id verify-medium-dry
```

生成单次运行报告：

```bash
python3 scripts/benchmark/report.py --run-id medium-engineering-20260810 \
  --include-run formal-20260809 \
  --include-run input-boundary-1m-20260810
```

报告应包含：检索/聚合、Prefill、Context→Decode、Cold/Warm TTFT、内存/Swap、持续输出、Agent solved/5 和可用时的功耗。

## 暂不纳入本轮

- [ ] 新模型版本：先核验来源与 digest，再建独立 run。
- [ ] Q8 vs Q4：需要额外模型下载，单独成片。
- [x] DSpark ON/OFF：llama.cpp b10280 已完成成对补测；本机 Decode 仅 +2.7%、Warm Prefill 约 −19.6%，全 Metal OOM，结论为不推荐。辅助权重已删除，证据保留。
- [ ] 每点三次、MMLU/GSM8K、20 题大型 Agent Benchmark。
