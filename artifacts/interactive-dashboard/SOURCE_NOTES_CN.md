# 数据来源

## 上下文与成本

- 上下文曲线：`../deepseek-v4-evaluation-20260821/data/context-performance.csv`
- 成本：`../deepseek-v4-evaluation-20260821/data/costs.csv`
- 边界结论：`../deepseek-v4-evaluation-20260821/report/report_cn.md`

这些数据来自 Preview Q8，用于描述 M2 Ultra 192GB 上同一 Q8 规模的容量与速度。

## Coding Agent A/B

- Preview：`../../runs/coding-agent-20260810/raw/agent_tasks/scorecard.json`
- Preview 大型仓库无超时补跑：`../../runs/coding-agent-large-unlimited-20260811/raw/agent_tasks/scorecard.json`
- 0731 原题重跑：`../../runs/coding-agent-0731-ab-20260822/raw/agent_tasks/scorecard.json`

两版最终均为 5/5。Preview 大型仓库题采用完成并通过独立测试的记录。

## 三项前端任务

- Preview 与云端时间、tokens、视觉复核：`../../frontend-comparison/docs/FRONTEND_RESULTS_CN.md`
- 0731 产品页恢复验收：`../frontend-results/0731-product-salvage/RECOVERY_REPORT_CN.md`
- 0731 仪表盘正式结果：`../frontend-results/0731-dashboard/REPORT_CN.md`
- 页面截图：本机旧归档 `/Users/jack/deepseek-v4-benchmark/artifacts/video-materials/stills/`（未复制进本项目）

三项任务都保留最终网页并完成视觉评分。0731 海洋的完整墙钟、Token 与能耗没有保存；已有首段记录为 45m39s、50,953 输出 token 和约 93.6Wh。

视频讲解页展示三道题的全部九份成品。`demos/` 下每个任务和版本目录都是原始 `dist` 构建产物的可点击副本，仅把绝对 `/assets/` 路径改为相对路径，方便随讲解页一起离线演示。

## 视觉评分与成本

- 九份视觉分来自成品截图和实际网页复核；功能分由任务验收脚本给出。
- Preview 三题实测 108.914 Wh，深圳电费 ¥0.0722；0731 现有记录合计 345.919 Wh、电费 ¥0.2293。
- 云端三题按本次账单对应的单价计算：`30.802688×0.05 + 0.120731×1.5 + 0.311646×4.5 = ¥3.1236379`，账户显示 ¥3.12。
- Preview 本地同量按 API 单价折算 ¥0.35833055；0731 现有记录折算 ¥0.95381015。

## DSpark、折旧与碳排

- 原 Ollama 0.32.15 记录为直接解码基线。
- 后补 llama.cpp b10280 ON/OFF：8K、512 tokens、单并发。全 Metal drafter 触发 `kIOGPUCommandBufferCallbackErrorOutOfMemory`；加入 `--spec-draft-n-cpu-moe 3` 后可运行。主模型、draft KV、计算图和瞬时张量共同超过 Metal 驻留预算。
- n=3 两轮 OFF 为 22.8598/22.8711 tok/s，ON 为 23.5908/23.3953 tok/s，平均加速 1.0274×；接受率 61.52%，输出逐字一致。n=2 为 22.7304 tok/s，低于 OFF。
- Warm Prefill 为 OFF 95.38、ON 76.65 tok/s，下降约 19.6%。本机 Decode 仅提升 2–3%，不推荐默认开启 DSpark。
- 10.9GB DSpark 辅助权重与下载缓存已删除；主模型、测试脚本和结果保留。详情见 `../dspark-benchmark-20260825/REPORT_CN.md`。
- 社区参考：M2 Ultra 192GB 的 oMLX 4-bit + Lightning MTP 在 16K 达到 35.7 TG tok/s；M3 Ultra 512GB 的 DSpark 记录约 39.8 tok/s；Unsloth 1×B200 为 62.6→119.7 tok/s；2×H200 为 125.7→375.1 tok/s；4×48GB RTX 4090 为约 82→366.95 tok/s；8×RTX PRO 6000 为约 204 tok/s 单路、946.6 tok/s 整机聚合。
- 折旧情景：设备计价 ¥58,199、5 年、25% 成本归因给 AI、每年 1,000 AI 小时。计价来自 Apple 中国大陆 M2 Ultra 192GB / 1TB 官方翻新页。
- 默认情景下 AI 年折旧 ¥2,909.95、每 AI 小时 ¥2.90995；Preview 三题约 0.959 小时，折旧约 ¥2.790，加实测电费约 ¥2.863。按本次 API 费用计算，回本门槛约 954 组三题包/年。
- 生态环境部公布的 2023 年南方区域电力平均排放因子为 0.4042 kgCO₂/kWh。Preview 三题 108.914Wh 对应约 44.02g CO₂；0731 已保存片段 345.919Wh 对应约 139.82g CO₂。
- Apple 报告 M2 Ultra 1TB Mac Studio 生命周期碳足迹 346kg CO₂e，其中生产 50%、运输 11%、使用 39%、报废不足 1%；页面把非使用阶段约 61% 用于情景分摊。

## 2026-08-25 演示页真实截图

- Hugging Face 0731 Q8 五分片原网页：`research/assets/hf-q8-files.png`，来源为 `https://huggingface.co/unsloth/DeepSeek-V4-Flash-0731-GGUF/tree/main/UD-Q8_K_XL`。页面显示 5 个 GGUF 分片，合计约 162GB。
- DSpark 社区原帖：`research/assets/hf-dspark-community.png`；原始信息图：`research/assets/hf-dspark-original-infographic.png`，来源为 Hugging Face Discussion #36。
- crouter GitHub 原网页：`research/assets/crouter-github.png`，来源为 `https://github.com/Luckycat133/crouter`。
- DeepSeek 官方定价原网页：`research/assets/deepseek-pricing.png`，来源为 `https://api-docs.deepseek.com/quick_start/pricing/`。
- Apple 中国大陆官方翻新页：`research/assets/apple-refurb.png`，页面在 2026-08-25 显示 M2 Ultra 192GB / 1TB 为 ¥58,199。
- 九个前端 Demo 同时保留 Vite 原始 `index.html` 与可直接通过 `file://` 双击打开的 `standalone.html`。后者由 `scripts/report/build_standalone_demos.mjs` 内联本地 CSS/JS 生成，不改变成品代码逻辑。
- 云端未披露本次三次调用的实际能耗、PUE 和电力结构，因此不做本地与云端碳排对比。

### 沉浸式翻译 1080p 中文截图

- `research/assets/translated-1920x1080/` 保留中文网页截图。第五页使用 2026-08-26 重新打开 Hugging Face Discussion #36、触发沉浸式翻译后保存的 `hf-dspark-community-live-focus-zh.png`；页面右侧的 B200 与本机数字分别来自社区 DSpark README 和本地 `dspark-benchmark-20260825/REPORT_CN.md`。
- 三张图均在原始网页中触发沉浸式翻译后截图，保留原网站结构和来源。
- DSpark 工作方式使用中文流程图；下载页展示“仓库来源 → 合并文件 → Ollama 导入”；crouter 页展示问题与路由结构。

## 页面内的空值

页面用 `—` 表示该项没有保存数值。
