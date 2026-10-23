# Mac Studio 本地 DeepSeek V4 Flash Q8 评测总结

## Executive Summary

这台 M2 Ultra 192GB Mac Studio 能完整驻留本地 DeepSeek V4 Flash Q8，并在常规 Agent 工作中维持约 **21 tok/s** 的生成速度。随着冷 Prompt 从约 1K 增长到 256K，Decode 从 19.61 降至 13.41 tok/s，Prefill 从 262.55 降至 40.90 tok/s；Prefill 与首 token 等待是长上下文的主要耗时。

冷输入边界结果：**355,325 tokens 已成功并进入不限 token 输出；393,216 目标档失败**。crouter 日常配置采用 **365K**，位于成功档与失败档之间。

真实 Coding Agent 五题最终 **5/5 通过**。三项一句话前端任务揭示了更直观的差异：本地 Q8 的结构化 UI 很强，但 Three.js 写实海洋明显落后；云端 Flash 在海洋与仪表盘上更精致，却在落地页留下默认展开菜单的运行态 Bug。

## 关键发现

### 1. 上下文越长，先慢在“读”，再慢在“写”

![Decode 曲线](../charts/01-context-decode.png)

![Prefill 曲线](../charts/02-context-prefill.png)

从 64K 以后，Prefill 和 TTFT 增长非常明显。255,873-token 档的首 chunk 等待约 104.4 分钟，生成速度仍有 13.41 tok/s；长上下文的主要体验瓶颈在读入和首 token 等待。

### 2. 128K 后 Swap 开始成为重要变量

![Swap 曲线](../charts/03-context-swap.png)

128K、192K、256K 档峰值 Swap 分别约 6.32、9.33、11.70GiB，显示 128K 以后内存压力持续上升。

### 3. 输入边界：355K 成功，393K 失败

![输入边界](../charts/04-input-boundary.png)

- 323,231 tokens：冷输入成功并进入不限输出。
- 355,325 tokens：冷输入成功并进入不限输出。
- 393,216 目标档：运行 11,504 秒后流结束但无 terminal done，判定失败。
- 365K：crouter 日常配置值，位于成功档与失败档之间。

### 4. Agent 任务完成率高，但耗时差异很大

五项独立评分任务全部通过。四个小中型任务耗时 105–211 秒；大型跨文件改动用 898 秒完成并通过测试。

### 5. 前端成品：功能与视觉一起看

![前端复核](../charts/05-frontend-review.png)

三项本地成品自动功能均通过，视觉分从 4.0 到 8.7；云端落地页功能 100%，但默认展开菜单遮挡首屏。截图复核补充了最终成品的视觉与运行状态。

| 项目 | 本地时间 | 云端时间 | 本地输出 | 云端输出 | 本地复核 | 云端复核 |
|---|---:|---:|---:|---:|---:|---:|
| Three.js 海洋 | 19m52s | 33m03s | 18,718 | 184,101 | 4.0 | 8.3 |
| 无线耳机落地页 | 18m25s | 6m21s | 16,497 | 54,787 | 8.5 | 5.8 |
| 能源监控仪表盘 | 19m15s | 11m01s | 14,758 | 72,758 | 8.7 | 9.2 |

### 6. 本地电费很低，硬件成本才是大头

![成本对比](../charts/06-cost-comparison.png)

三项本地任务实测能耗 108.914Wh。按深圳居民第一档平期 ¥0.66286875/kWh，电费约 **¥0.0722**。按本次账单对应的单价（缓存命中 ¥0.05/百万、未命中 ¥1.5/百万、输出 ¥4.5/百万），本地 token 的 API 价格折算为 **¥0.3583**；云端三项逐类计算为 ¥3.1236，账户实扣 **¥3.12**。设备折旧在讲解页单独计算。

## 建议的视频结论

1. M2 Ultra 192GB 跑 Q8 的短中上下文 Decode 很稳定，真实 Agent 约 21 tok/s。
2. 128K 以后，Prefill、TTFT 和 Swap 才是主要体验瓶颈；256K 可跑但等待很长。
3. 355,325 tokens 已成功，393,216 目标档失败，日常配置取 365K。
4. 本地模型做落地页、仪表盘已经接近可交付；写实 Three.js 场景更能暴露质量损失。
5. Agent 成功率、功能分和运行态截图共同说明真实交付能力。

## 数据来源

- `runs/evening-useful-20260810/results.jsonl`
- `runs/medium-tail-20260814/results.jsonl`
- `runs/medium-after-192k-20260814/results.jsonl`
- `runs/boundary-320k-cold-20260813/`
- `runs/boundary-352k-cold-20260813/`
- `runs/boundary-384k-cold-retry3-20260811/`
- `runs/coding-agent-20260810/raw/agent_tasks/scorecard.json`
- `runs/coding-agent-large-unlimited-20260811/raw/agent_tasks/scorecard.json`
- `frontend-comparison/docs/FRONTEND_RESULTS_CN.md`
