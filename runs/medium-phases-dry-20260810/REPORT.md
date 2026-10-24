# DeepSeek V4 Flash 本地能力边界报告

运行编号：`medium-phases-dry-20260810`

合并证据来源：`formal-20260809`, `medium-phases-dry-20260810`

> **DRY-RUN：本报告只验证流程，所有档位均未实际调用模型，不能作为性能数据。**

## 结论卡片

- 最大成功 KV 分配：**未测得**
- 最小失败 KV 分配：**未测得**
- 最大完成处理的实际输入：**未测得 tokens**
- 最大完整检索通过输入：**未测得 tokens**
- 首个失败输入目标：**未测得**
- 最大成功连续输出：**未测得 tokens**
- 推理题正确率：**N/A%**
- 最高档稳定性通过率：**N/A%**

以上数字只代表本次运行。只有成功复测三次的档位才能称为“稳定通过”；单次成功不会自动升级为稳定边界。

## 环境

| 项目 | 值 |
|---|---|
| 芯片 | Apple M2 Ultra |
| 内存 | 192 GB |
| 模型 | deepseek-v4-flash:q8 |
| 参数量 | 284.3B |
| 量化 | MXFP4_MOE |
| 模型元数据上下文 | 1,024.0K |
| Ollama | 0.32.6 |
| 模型 digest | `3b69ec0648ca61f115e1f35fc7631e99d15f5f9acccbc0e9851ab805999ba548` |

## 各阶段状态

| 阶段 | 成功 | 失败 | 安全停止 | 跳过 |
|---|---:|---:|---:|---:|
| aggregation | 3 | 0 | 0 | 0 |
| allocation | 9 | 0 | 0 | 0 |
| baseline | 5 | 0 | 0 | 0 |
| context | 7 | 0 | 0 | 0 |
| depth_decode | 7 | 0 | 0 | 0 |
| output | 3 | 0 | 0 | 0 |

## 指标解释

- “KV 分配成功”只说明 Ollama 能为该 `num_ctx` 装载模型，不等于能填入同样长度的真实 prompt。
- “实际输入”使用 Ollama 返回的 `prompt_eval_count`，不是脚本估算值或档位标签。
- 连续输出使用实际 `eval_count`；请求上限不等于完成输出量。
- 第一次 OOM、连接断开或持续 critical 只定义失败上界，最大稳定档还需要复测。
- Claude Code 结果属于模型、适配层、工具协议和客户端的系统表现，不与纯模型结果混合。

## 图表

![01-context-retrieval](charts/01-context-retrieval.png)

![02-prefill](charts/02-prefill.png)

![03-decode](charts/03-decode.png)

![04-cache](charts/04-cache.png)

![05-output-decay](charts/05-output-decay.png)

![06-memory-swap](charts/06-memory-swap.png)

![07-summary](charts/07-summary.png)

![08-power](charts/08-power.png)

## 原始证据

完整事件流见 `results.jsonl`，资源采样、压缩 prompt 与完整响应见 `raw/`。
