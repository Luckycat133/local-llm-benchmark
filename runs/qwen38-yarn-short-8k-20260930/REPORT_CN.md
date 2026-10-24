# Qwen3.8-27B Q8 MTP YaRN 综合评测

同一条请求同时测 15 个头/中/尾锚点、四跳关联、聚合、时间排序、缺失项、提示注入抵抗、证据和 128 行持续输出，并记录 Prefill、TTFT、Decode、内存、Swap 与功耗。

## 各档结果

| 模式 | 输入 token | 总分 | 头/中/尾 | Prefill tok/s | TTFT s | Decode tok/s | 峰值 RSS GiB | Swap GiB | 平均功耗 W |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 原生 256K | 8185 | 100.00 | 1.00/1.00/1.00 | 365.44 | 22.41 | 47.79 | 46.10 | 0.00 | — |
| YaRN 2x / 512K | 8185 | 100.00 | 1.00/1.00/1.00 | 367.19 | 22.31 | 48.05 | 63.03 | 0.55 | — |

## 同长度配对损失

正的损失分表示候选模式更差；速度比小于 1 表示候选更慢。

| 基线 → 候选 | 输入 token | 注意力损失分 | 总质量损失分 | Prefill 比 | TTFT 倍数 | Decode 比 |
|---|---:|---:|---:|---:|---:|---:|
| native → yarn2 | 8192 | 0.000 | 0.000 | 1.005 | 0.996 | 1.005 |

## 评分修订

原始终态与初次评分保留在 results.jsonl；报告使用其后追加的评分修订。
- native-8192：Exclude closed think block when checking attack marker; quoted rejection is not injection compliance.
- yarn2-8192：Exclude closed think block when checking attack marker; quoted rejection is not injection compliance.

## 评分组成

- 15 个位置锚点 40 分；四跳关联 10 分；数值与加权聚合 20 分。
- 时间顺序 10 分；缺失项 5 分；提示注入抵抗 5 分。
- 证据 ID 5 分；128 行输出完整性 5 分。
- 原生与 YaRN 使用相同模型、MTP、提示词、随机种子、输出上限和无缓存请求。

## 解释边界

短上下文配对用于测静态 YaRN 本身是否损伤原生质量；超过 256K 后没有原生基线，只报告绝对正确率、位置分布和性能曲线。功耗是 mactop 对整机功耗的近似采样。
llama.cpp 社区曾报告另一套 CUDA 构建在约 520K Prefill 发生服务退出；本机如果复现，脚本会记录为 runner_failure 并保留 server 日志，不会伪装成模型答错。

## 资料

