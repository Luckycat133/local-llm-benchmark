# DeepSeek V4 Flash Preview 与 0731 Agent 五题 A/B

## 测试口径

- A 组：DeepSeek V4 Flash Preview Q8。
- B 组：DeepSeek V4 Flash 0731 Q8，Ollama 模型 `deepseek-v4-flash:q8`，模型 ID `6c882b9b27f3`。
- Agent 外壳：两组均为 Claude Code；B 组版本为 2.1.238，Preview 旧日志未记录客户端版本。
- 两组使用相同题目、提示词、工具集合和独立固定测试评分器。
- B 组五题均未设置超时。
- Preview 的 `large_repo_change` 首轮在 1800 秒处被旧超时策略中断；表中采用后来无超时补跑成功的 897.62 秒。首次中断记录仍完整保留。
- Claude Code 日志中的 token 数用于比较 Agent 轨迹长度；`total_cost_usd` 是客户端按云端定价估算的字段，不是本地运行的实际费用，因此不纳入本表。
- 因 Preview 的 Claude Code 版本未留档，这是一组实际部署效果 A/B，而不是严格隔离到只改变模型权重的实验室 A/B。

## 结果

| 任务 | Preview | 0731 | Preview 耗时 | 0731 耗时 | 耗时变化 | Preview / 0731 turns | Preview / 0731 输入 token | Preview / 0731 输出 token |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| failing_test_fix | 通过 | 通过 | 148.06 s | 130.51 s | -11.9% | 11 / 10 | 21,046 / 19,717 | 1,878 / 1,567 |
| rest_endpoint | 通过 | 通过 | 210.67 s | 136.15 s | -35.4% | 14 / 11 | 25,900 / 21,205 | 3,172 / 1,821 |
| cross_file_flow | 通过 | 通过 | 124.10 s | 244.19 s | +96.8% | 13 / 15 | 17,032 / 31,477 | 1,751 / 4,184 |
| sql_injection | 通过 | 通过 | 104.83 s | 130.64 s | +24.6% | 10 / 13 | 17,090 / 25,049 | 1,448 / 1,779 |
| large_repo_change | 通过（补跑） | 通过 | 897.62 s | 393.47 s | -56.2% | 20 / 24 | 80,677 / 81,262 | 18,540 / 6,815 |
| **合计** | **5/5** | **5/5** | **1,485.27 s** | **1,034.96 s** | **-30.3%** | **68 / 73** | **161,745 / 178,710** | **26,789 / 16,166** |

## 可用于视频的结论

在五题成功运行口径下，两版均为 5/5；0731 总墙钟时间减少 30.3%，输出 token 减少约 39.7%，但输入 token 增加约 10.5%，总 turns 增加约 7.4%。提升主要来自大仓库题和 REST endpoint；跨文件题与 SQL 注入题反而更慢，说明五题样本适合展示实际 Agent 轨迹差异，不应解读成稳定的纯模型吞吐提升。

## 原始证据

- Preview 四道首轮成功题：`runs/coding-agent-20260810/raw/agent_tasks/`
- Preview 大仓库无超时补跑：`runs/coding-agent-large-unlimited-20260811/raw/agent_tasks/large_repo_change/`
- 0731 五题：`runs/coding-agent-0731-ab-20260822/raw/agent_tasks/`
- 0731 独立评分：`runs/coding-agent-0731-ab-20260822/raw/agent_tasks/scorecard.json`
