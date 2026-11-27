# Qwen3.8-27B Q8 MTP 续跑状态

更新时间：2026-08-28 20:49 CST

## 当前机器状态

- 本轮前端 Agent、预览服务和采样器均已退出，`01-threejs-ocean` 于 20:31 完成；20:42:57 的收尾核验中 Ollama `/api/ps` 为空。
- 20:46:09 后另有 guest `10.211.55.3` 经 `ollama-vm-relay`（PID 21265）发起 `qwen3.8-27b:latest` 请求并拉起 llama-server PID 72567。该请求晚于本评测结束，且使用源标签而非本评测目标标签，不属于本评测；仅做只读核验，未终止或触碰。
- 模型标签：`qwen3.8:27b-mtp-q8_0`
- 模型 digest：`8a15828773037bdbb79b103ca20344c67a05251521b918a534c135ca76f1f04d`
- 本地源标签 `qwen3.8-27b:latest` 与目标标签 digest 一致。
- 主模型与 MTP blobs 均已存在；续跑禁止 `ollama pull`，无需重新下载或复制权重。

## 已完成

主运行 `qwen38-mtp-q8-20260827`：

- 1K、4K、8K 短输出速度。
- 8K、32K、64K、128K、192K 检索与输出衰减。
- 8K、128K 冷/热 Prefix Cache。
- 32K、128K、192K 多信息聚合。

256K 补充运行 `qwen38-mtp-q8-256k-20260827`：

- 262,144 context 分配成功。
- 237,205 实际输入 tokens，七个埋点、缺失项和关联信息全部正确。
- 249,913 输入 + 2,048 输出成功；Prefill 130.27 tok/s，Decode 5.79 tok/s。
- 237,145 输入的冷缓存请求成功。
- 2026-08-27 晚间恢复请求成功：237,153 输入、187 输出、Prefill 144.76 tok/s、Decode 8.74 tok/s、总耗时 1665.24 秒，检索 7/7 通过。
- 晚间恢复请求的 `n_prompt_tokens_cache=0`，已经作为“恢复后重新预填充”记录，不计入有效热缓存成绩。
- 功耗数据：`runs/qwen38-mtp-q8-256k-20260827/raw/power/mactop-retry-20260827T143800Z-salvaged.json.gz`，共 1,168 个样本。
- 253,952 目标档多信息聚合成功：实际输入 247,427、输出 539、Prefill 141.77 tok/s、Decode 7.67 tok/s、TTFT 1750.65 秒，总耗时 1826.33 秒。
- 聚合题 A/B/C/D、求和、缺失项、证据与旧值排除全部正确，`full_pass=true`。
- 聚合功耗数据：`runs/qwen38-mtp-q8-256k-20260827/raw/power/mactop-aggregation-20260828T000152Z.json.gz`，共 1,320 个样本。

## 256K 补充运行已完成

`aggregation-253952` 已于 2026-08-28 08:32 成功完成。运行状态为 `complete`，Ollama 已卸载。

合并报告：

```bash
python3 scripts/benchmark/report.py \
  --run-id qwen38-mtp-q8-20260827 \
  --include-run qwen38-mtp-q8-256k-20260827
```

## Coding Agent 已完成

2026-08-28 08:37–08:57 CST 串行完成五个隔离任务，且全部通过独立测试评分：

- `failing_test_fix`
- `rest_endpoint`
- `cross_file_flow`
- `sql_injection`
- `large_repo_change`

总评分为 5/5，`success_rate=1.0`；所有 Agent 的 `timeout_seconds=null`、`returncode=0`。证据路径：

- `runs/qwen38-mtp-q8-20260827/raw/agent_tasks/scorecard.json`
- `runs/qwen38-mtp-q8-20260827/raw/agent_tasks/suite_summary.json`
- `runs/qwen38-mtp-q8-20260827/raw/agent_tasks/suite.evidence.sha256`

模型已以 `done_reason=unload` 卸载。

## 一句话前端：第一题已完成

`01-threejs-ocean` 已于 2026-08-28 18:45–20:31 CST 完成，运行 ID：

`01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524`

- Agent / 构建退出码：`0 / 0`；Agent validation：`valid=true`。
- 独立功能评分：10/10（100%）；独立视觉评分：8.6/10。
- 83 turns、82 tool calls、194 assistant messages、0 parse errors。
- 总墙钟耗时 6294.942 秒（约 104 分 55 秒）。
- Claude 累计上下文输入 4,721,399 tokens，输出 104,612 tokens。
- Ollama 正式 Agent 请求共 84 个：增量 Prefill 48,700 tokens / 281.85153 秒 / 172.786 tok/s；Decode 104,612 tokens / 5222.86957 秒 / 20.0296 tok/s；无截断请求。
- 实际传入 14 个 image chunks，共 11,200 image tokens；桌面 1440×900 与移动端 390×844 canvas 均完整覆盖视口。
- 资源与功耗：4,477 个 mactop 样本；平均总功耗 206.8755 W、峰值 297.2974 W；最大内存 115.0638 GiB、最大 Swap 0.2180 GiB；能耗 361.7414 Wh。
- 模型：`qwen3.8:27b-mtp-q8_0`，digest `8a15828773037bdbb79b103ca20344c67a05251521b918a534c135ca76f1f04d`；全程复用本地模型，未下载。

阶段证据索引：

- `runs/qwen38-mtp-q8-20260827/raw/frontend_tasks/01-threejs-ocean/manifest.json`
- `runs/qwen38-mtp-q8-20260827/raw/frontend_tasks/01-threejs-ocean/STAGE_SUMMARY_CN.md`
- `runs/qwen38-mtp-q8-20260827/raw/frontend_tasks/01-threejs-ocean/FILE_INDEX_CN.md`
- `runs/qwen38-mtp-q8-20260827/raw/frontend_tasks/01-threejs-ocean/evidence.sha256`

原始运行证据：

- `frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/claude.stream.jsonl`
- `frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/ollama-server-delta.log`
- `frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/ollama-request-metrics.json`
- `frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/scorecard.json`
- `frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/desktop-1440x900.png`
- `frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/mobile-390x844.png`
- `frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/run-summary.json`
- `frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/mactop.json`

## 后续顺序

1. `02-product-landing`：deferred，未启动。
2. `03-energy-dashboard`：deferred，未启动。
3. 长输出、组合负载、推理、多文件代码库和稳定性：deferred。
4. 原生 256K、YaRN 512K、YaRN 1M 的质量与时间矩阵：deferred。

每次只运行一个本地大模型阶段；所有结果继续写入现有 append-only 日志。
