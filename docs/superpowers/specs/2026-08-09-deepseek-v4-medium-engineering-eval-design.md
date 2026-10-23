# DeepSeek V4 Flash Mac Studio 中档工程评测设计

日期：2026-08-09

## 1. 目标与已确认约束

本轮在现有 `deepseek-v4-flash:q8` 正式数据基础上，补齐适合科技视频、别人容易复现、同时具有工程参考价值的评测。重点回答：上下文增长如何影响 Prefill、Decode、TTFT、内存和 Swap；模型在超长输入后是否还能正确检索、持续输出并执行真实代码任务。

已确认约束：

- 采用中档规模，不做论文级完整 Benchmark。
- 普通测试点默认只跑一次；最高实际可用档最多追加一次复测。
- 1M 边界测试必须使用 `num_predict=-1`，不能只输入 1 token 输出。
- 当前 Q8 模型作为同一主报告的唯一模型；Q4、新模型版本和 DSpark 留作独立对比项目。
- 所有自动测试必须可恢复、追加写结果并受现有资源保护机制约束。
- 不自动启动屏幕录制；数据、终端日志、图表和单独演示镜头足以支持视频。

## 2. 方案比较与选择

### 方案 A：最小补充

只增加 Context→Decode、Cold/Warm TTFT 和 1M 边界。预计时间最短，但无法回答长上下文正确率和 Coding Agent 是否可用。

### 方案 B：中档工程评测（采用）

增加 Context→Decode、Cold/Warm TTFT、多针聚合、5 个 Agent 任务、代表场景功耗，以及 1M 输入加不限输出。它能覆盖视频需要的六个核心问题，又避免完整跑 20 个 Agent 任务和每点三次。

### 方案 C：完整研究矩阵

所有点三次，并增加 Q4/Q8、DSpark 开关、新旧模型和跨硬件比较。数据最全面，但需要额外下载数百 GB 模型并占用多日，不符合本轮“简单、可复现、中档”的要求。

## 3. 统一数据口径

每个自动案例必须写入：

- 模型名称、digest、量化、Ollama 版本和完整配置 hash。
- 目标输入 tokens 与 Ollama 返回的实际 `prompt_eval_count`。
- 请求输出上限与实际 `eval_count`；`-1` 明确表示未人工设上限。
- Load、Prefill、TTFT、Decode、总墙钟时间和停止原因。
- 最低空闲内存比例、最高内存压力等级、Swap 起点/峰值/终点和最低磁盘空间。
- 完整压缩 Prompt/Response、SHA-256、事件日志和可恢复状态。

报告不得把 KV 分配成功、输入处理成功、首 token 成功、输出跑满和内容质量通过合并成一个“支持某上下文”的结论。

## 4. 模块 A：Context Depth → Decode

新增 `depth_decode` 阶段，固定短而机械可检查的输出任务，关闭 thinking、固定温度和 seed，每档冷启动。

| 目标输入 | 请求输出 |
|---:|---:|
| 1K | 2K |
| 8K | 2K |
| 32K | 2K |
| 64K | 2K |
| 128K | 2K |
| 192K | 2K |
| 256K | 2K |

`num_ctx` 为实际输入目标加 4K 输出余量后向上取整，且不得超过已验证分配上限。记录整体 Decode tok/s、256-token 窗口速度、首末窗口衰减、编号完整性和 EOS/length 原因。

主要产物为 `Actual context tokens → Decode tok/s` 曲线。已有 Context 阶段约 100-token 输出不再被当作可靠 Decode 曲线数据。

## 5. 模块 B：Cold/Warm TTFT 与 Prefix Cache

将 `cache` 阶段精简为 8K 和 128K 两个代表点，每点输出 512 tokens：

- Cold：先卸载模型，再发送完整文档和问题。
- Warm：保留同一模型实例与完全相同的长前缀，只改变末尾复核指令。

比较指标：Load、TTFT、Prompt eval 时间、Prefill tok/s、总墙钟时间，以及 Warm/Cold 加速倍数。两次请求必须使用同一 `num_ctx`。不得宣称 Ollama 一定命中了某种内部缓存，只报告可观察到的时间差。

## 6. 模块 C：多针聚合正确率

新增 `aggregation` 阶段，目标输入为 32K、128K、256K；1M 档合并进边界脚本，避免重复一次极慢 Prefill。

每份文档在头、中前、中后、尾部放置：

- A = 193
- B = 827
- C = 441
- D = 629

同时放置一个明确标记为 obsolete 的旧值和一个不存在字段。要求模型返回结构化 JSON：四个值、各自证据、总和 2090、不存在字段为 `NOT_FOUND`。评分包含单值精确率、干扰值拒绝、负例、总和和完整通过。

1M 边界 Prompt 在不显著改变目标长度的前提下嵌入同一组针。第一行仍必须返回边界 canary，随后进入不限 token 的编号输出。这样一次长跑同时得到输入处理、正确率、TTFT、持续 Decode、输出完整性和最终停止原因。

## 7. 模块 D：1M 输入加不限输出边界

`input_memory_boundary.py` 固定：

- `num_ctx=1,048,576`
- 首次目标输入约 1,040,384 tokens
- `num_predict=-1`
- 冷启动
- 48 小时请求超时

首个输出 chunk 是输入阶段成功的持久证据。首 token 前 OOM/runner 退出/API 中断算输入失败，并从已验证 256K 下界按 16K 分辨率二分；首 token 后失败算生成或总上下文失败，不能冒充输入 OOM。

报告同时给出：最大输入成功目标/实际值、首 token 时间、多针聚合结果、实际输出 tokens、Decode 曲线、质量开始退化的位置、总 tokens、峰值资源和停止原因。若接近 1M 成功，结论是“模型上下文上限内未观察到输入 OOM”，而不是推测更高边界。

## 8. 模块 E：5 个 Coding Agent 任务

新增五个彼此隔离、可复制重置的 fixture：

1. `failing_test_fix`：根据失败测试修复单文件边界错误。
2. `rest_endpoint`：增加 REST endpoint 并补回归测试。
3. `cross_file_flow`：修复跨 3–6 文件的数据流错误。
4. `sql_injection`：参数化查询且保持现有行为。
5. `large_repo_change`：在填充到至少 100K tokens 的代码库快照中完成跨文件功能修改。

`agent_tasks.py` 提供：

- `prepare`：从只读 fixture 复制干净工作区并写任务清单。
- `run --command-template ...`：调用用户指定的 Agent CLI；不绑定 Claude Code、Codex 或某个私有客户端。
- `score`：运行每题固定测试，收集成功、用时、命令/工具调用、失败命令、重试、输入/输出 tokens（客户端可提供时）和最终 tests passed。
- `reset`：只重建指定生成工作区，不删除原始 fixture 或其他 run。

无法从客户端获得的指标写 `null/unknown`，不得猜测。主指标为 solved/5 和中位完成时间。纯模型生成补丁与 Agent 工具闭环分开报告。

## 9. 模块 F：功耗与 J/token

新增可选 `power_probe.py`，包装以下三个代表案例：

- 8K 上下文 Decode。
- 128K Prefill 加 2K Decode。
- 已完成的 64K 持续输出，若不重跑则只报告缺少功耗；需要 J/token 时单独复现代表窗口。

优先使用 macOS `powermetrics` 的 CPU/GPU/ANE 或 package power 字段。脚本只检查权限并给出可复制命令，不保存或自动输入 sudo 密码。无权限或系统不提供目标字段时，案例标记 skipped，不影响其他阶段。

计算：`J/token = 平均功率 W / 实际 tok/s`。同时保留采样区间、样本数和功率字段来源，避免把整机墙上功耗与芯片 package power 混为一谈。

## 10. 配置、脚本与任务文件

计划新增或修改：

- `benchmark_config.json`：新增 depth decode、cache、aggregation 和 agent 配置。
- `benchmark.py`：新增 `depth_decode`、`aggregation` 阶段及自动评分。
- `input_memory_boundary.py`：加入多针评分和不限输出边界字段。
- `agent_tasks.py` 与 `fixtures/agent_tasks/*`：5 题准备、运行和评分。
- `power_probe.py`：可选功耗采集。
- `report.py`：新增 Decode 曲线、TTFT、内存/Swap、聚合、Agent 和功耗图表/表格。
- `TASKS.md`：中文执行顺序、复选框、预计时间、恢复和停止命令。
- `tests/`：Prompt 生成、评分、配置矩阵、Agent fixture、功耗解析和 dry-run 测试。

所有运行仍写入 `runs/<run-id>/`，不把不同模型 digest 或配置的结果追加进同一个正式 run。

## 11. 执行顺序与预计耗时

建议分三天执行：

1. 快速准备与短测试：doctor、dry-run、1K/8K Decode、8K Cold/Warm，约 30–60 分钟。
2. 中档曲线与质量：32K–256K Decode、多针聚合、128K Cache，约 5–8 小时。
3. 1M 输入加不限输出，单次预计 15–18 小时；若首 token 前失败，二分将延续到下一天。

Agent 5 题单独安排 1–3 小时。功耗只在代表案例采集，不重复整个矩阵。总机器时间预估 22–30 小时，按可恢复阶段拆分，不需要连续占用。

## 12. 报告与视频产物

报告至少输出：

1. Context retrieval/aggregation accuracy。
2. Context→Prefill tok/s。
3. Context→Decode tok/s。
4. Cold/Warm TTFT 与 prompt eval 时间。
5. Context→最低空闲内存、Swap 峰值。
6. 持续输出窗口速度和质量退化点。
7. Agent solved/5、每题耗时和失败原因。
8. 可用时的功耗与 J/token。

`VIDEO_NOTES.md` 给出环境卡、镜头清单、可直接念的关键结论、与公开数据比较时必须匹配的版本/量化/后端条件，以及“能分配、能处理、能正确回答、能持续输出、能做 Agent”五层边界。

## 13. 错误处理与停止规则

沿用现有保护：持续 critical memory pressure、runner 消失、API 中断、磁盘余量不足和人工停止都先写终态。Agent 脚本不得执行原始 fixture 之外的删除；功耗脚本不得绕过 sudo；边界脚本 finally 卸载模型。

中断后必须能够使用相同 run ID `--resume`，完成案例不重复，只有未终结案例可重新执行。任何失败报告必须包含发生阶段（load/prefill/首 token 后 decode/评分/外部 Agent）。

## 14. 验收标准

- 新阶段的 `--dry-run` 不调用模型即可覆盖全部案例和报告路径。
- 单元测试覆盖多针评分、Context→Decode 配置、首 token 持久证据、Agent 五题验收和功耗解析。
- Smoke run 能生成有效 JSONL、状态、压缩证据、中文报告和图表。
- 1M 边界明确使用 `num_predict=-1`，并区分首 token 前后失败。
- Agent 结果能由固定测试自动评分，不能仅靠模型自述成功。
- Q4/Q8、DSpark、新模型版本和公开对照数据不混入当前模型主结果。
- `TASKS.md` 能让其他用户按顺序执行并在中断后恢复。
