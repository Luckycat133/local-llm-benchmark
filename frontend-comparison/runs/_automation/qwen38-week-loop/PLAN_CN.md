# Qwen3.8-27B Q8 MTP 五日无人值守评测计划

## 2026-09-04 精简续跑决定

本节覆盖下方旧的 YaRN 完整矩阵计划。下次运行前先读取
`runs/qwen38-yarn-compact-20260904/state.json` 和 `results.jsonl`，不得重复成功项目。

1. 当前 `yarn2-507904` 必须自然结束、完整落盘后停止并卸载模型。
2. 下一次只补 `yarn4-245760`：与已完成的 `native-245760`、`yarn2-245760`
   使用相同提示词和评分，判断开启 1M 配置是否使正常 245K 上下文退化。
3. 随后只补 `yarn4-983040`：验证接近 1M 时的注意力、推理、输出完整性和性能。
4. 不运行 `yarn4-507904`，也不增加其他上下文档位。
5. 两项分别落盘；任何一项仍在运行时不得重启或并发。完成后生成合并报告。

最终有效对照为：

- `native-245760`
- `yarn2-245760`
- `yarn2-507904`
- `yarn4-245760`
- `yarn4-983040`

运行周期：2026-08-31 至 2026-09-04，Asia/Shanghai。

## 每日窗口

- 10:00–17:00：检查状态；空闲时启动或恢复当前阶段。
- 18:00：不再启动新阶段。创意前端设置 `stop-after-current`；长阶段允许当前进程继续保存进度。
- 21:00：向本评测的精确进程发送 `TERM`，等待脚本写入中断状态、停止采样并卸载模型。
- 21:00 后：不得保留 Qwen、llama-server、Claude Code、mactop 或资源采样负载。

## 状态机

### A. 创意展示组

固定顺序：

1. `04-one-take-worlds`
2. `05-mechanical-life-museum`
3. `06-digital-life-lab`
4. `07-droplet-city`
5. `08-dreaming-planet`

每题只有同时具备 terminal success、构建结果、桌面/移动截图、独立 scorecard 才算完成。已完成项目禁止重跑。

### B. 综合压力与质量

固定运行编号：`qwen38-mtp-q8-20260827`。

入口：

```bash
./scripts/benchmark/run_qwen38_remaining_core.zsh
```

只补尚未完成的：长输出、组合输入输出、推理、纯模型 repo 修复、最高档稳定性。脚本使用 `--resume --retry-failed`，不会重跑已经成功的上下文、缓存、聚合与 Agent 数据。

### C. YaRN 完整矩阵

固定运行编号：`qwen38-yarn-full-20260901`。

首次启动：

```bash
./scripts/benchmark/run_qwen38_yarn_suite.zsh full qwen38-yarn-full-20260901
```

恢复：

```bash
caffeinate -dimsu python3 scripts/benchmark/yarn_context_eval.py run \
  --matrix full --run-id qwen38-yarn-full-20260901 --resume
```

完整矩阵共 16 个组合请求，覆盖原生 256K、YaRN 512K 和 YaRN 1M。每个请求同时记录注意力、推理、聚合、时间顺序、抗注入、证据、128 行输出、Prefill、TTFT、Decode、RAM、Swap、功耗、温度和 J/token。

### D. 自动收尾

三个阶段全部完成后：

1. 重新生成综合报告与 YaRN 报告。
2. 汇总五个创意项目的耗时、token、Prefill、Decode、TTFT、RAM、Swap、功耗、功能分和视觉分。
3. 写入 `FINAL_SUMMARY_CN.md` 和 `final-summary.json`。
4. 校验关键结果文件存在且 JSON 可解析。
5. 卸载模型并暂停 `qwen3-8` 自动任务。

## 固定身份

- Claude Code / crouter 模型字符串：`qwen3.8-27b`
- Ollama 标签：`qwen3.8-27b:latest` 或同 digest 的 `qwen3.8:27b-mtp-q8_0`
- SHA-256 digest：`8a15828773037bdbb79b103ca20344c67a05251521b918a534c135ca76f1f04d`
- 禁止下载、换模型、并发两个本地模型阶段或把启动/PID当成完成。
