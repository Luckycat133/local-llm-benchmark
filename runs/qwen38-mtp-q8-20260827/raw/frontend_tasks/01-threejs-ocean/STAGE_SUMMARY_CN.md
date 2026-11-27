# Qwen3.8 一句话前端阶段摘要

更新时间：2026-08-28 20:49 CST

## 本次完成

- 任务：`01-threejs-ocean`
- 前端运行：`01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524`
- 状态：`completed`
- Agent / 构建退出码：`0 / 0`
- 独立功能评分：`10/10`（100%）
- 独立视觉评分：`8.6/10`
- Agent：83 turns、82 tool calls、194 assistant messages、0 parse errors
- 耗时：6294.942 秒（约 104 分 55 秒）
- Claude 累计上下文输入 / 输出：4,721,399 / 104,612 tokens
- Ollama 正式 Agent 请求：84 个；增量 Prefill 48,700 tokens / 281.85153 秒 / 172.786 tok/s；Decode 104,612 tokens / 5222.86957 秒 / 20.0296 tok/s
- 视觉请求：14 个 image chunks，共 11,200 image tokens
- 资源：4,477 个 mactop 样本；平均总功耗 206.8755 W，峰值 297.2974 W；最大内存 115.0638 GiB，最大 Swap 0.2180 GiB；能耗 361.7414 Wh

## 主要证据

- 完整 Agent 流：`frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/claude.stream.jsonl`
- Ollama 原始日志：`frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/ollama-server-delta.log`
- 请求指标：`frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/ollama-request-metrics.json`
- 桌面截图：`frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/desktop-1440x900.png`
- 移动截图：`frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/mobile-390x844.png`
- 全程录像：`frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/full-run-screen.mov`
- 功能评分：`frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/scorecard.json`
- 视觉复核：`frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/visual-review.json`
- 资源摘要：`frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/run-summary.json`
- 原始资源采样：`frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/resources.jsonl`
- 原始功耗采样：`frontend-comparison/runs/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524/mactop.json`
- 成品工作区：`frontend-comparison/workspaces/01-threejs-ocean-local-qwen38-27b-mtp-q8-max-20260828-184524`

## 停止点

- `02-product-landing`：deferred，未启动。
- `03-energy-dashboard`：deferred，未启动。
- 长输出、组合负载、推理、repo、稳定性：deferred。
- YaRN 原生 256K / 512K / 1M：deferred。
- 本评测 Qwen 请求已卸载；20:42:57 CST 的收尾核验中 Ollama `/api/ps` 为空，本地 runner、预览服务、采样器和 llama-server 均已退出。
- 20:46:09 CST 后另有 guest `10.211.55.3` 经 `ollama-vm-relay` 发起 `qwen3.8-27b:latest` 请求；其时间、源标签与连接链路均独立于本评测，未终止或触碰。
