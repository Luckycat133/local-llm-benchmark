# qwen3.8:27b-mtp-q8_0 本地能力边界报告

运行编号：`qwen38-mtp-q8-20260827`

合并证据来源：`qwen38-mtp-q8-20260827`, `qwen38-mtp-q8-256k-20260827`

## 结论卡片

- 最大成功 KV 分配：**256.0K**
- 最小失败 KV 分配：**未测得**
- 最大完成处理的实际输入：**231.6K tokens**
- 最大完整检索通过输入：**231.6K tokens**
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
| 模型 | qwen3.8:27b-mtp-q8_0 |
| 参数量 | 27.3B |
| 量化 | Q8_0 |
| 模型元数据上下文 | 256.0K |
| Ollama | 0.33.0 |
| 模型 digest | `8a15828773037bdbb79b103ca20344c67a05251521b918a534c135ca76f1f04d` |

## 各阶段状态

| 阶段 | 成功 | 失败 | 安全停止 | 跳过 | 延后 |
|---|---:|---:|---:|---:|---:|
| aggregation | 4 | 0 | 0 | 0 | 0 |
| allocation | 2 | 0 | 0 | 0 | 0 |
| baseline | 5 | 0 | 0 | 0 | 0 |
| cache | 6 | 0 | 0 | 0 | 0 |
| context | 8 | 0 | 0 | 0 | 0 |
| depth_decode | 7 | 0 | 0 | 0 | 0 |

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

## 恢复后测量标记

- `cache-245760-warm`：恢复后重新预填充，`n_prompt_tokens_cache=0`；不计为有效 warm-cache 结果。
