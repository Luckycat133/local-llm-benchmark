# DeepSeek V4 Flash 0731 Q8：能源仪表盘

## 结论

- 运行状态：完成
- Agent 外壳：Claude Code
- 本地模型：`deepseek-v4-flash:q8`（0731）
- 请求档位：`max`
- Ollama 实际上下文：262,144 tokens
- Agent 用时：66 分 56 秒
- Agent 轮数：46
- 工具调用：45 次
- 修改文件：`index.html`、`src/main.js`、`src/style.css`
- 独立功能评分：12/12（100%）
- 构建：通过

## 资源数据

- mactop 样本：3,065
- 平均整机功耗：135.53 W
- 峰值整机功耗：160.45 W
- Agent 阶段耗电：151.31 Wh
- 平均 GPU 利用率：98.63%
- 平均 GPU 功耗：47.20 W
- 最大内存：174.79 GiB
- 最大 Swap：0.32 GiB
- 最高 SoC 温度：72.87°C
- 按 68,622 输出 token 估算：7.94 J/token

## 性能观察

- 初始 decode 约 21.2 tok/s；长上下文末段约 17.8 tok/s。
- prefill 从约 250 tok/s 逐步下降到约 140–190 tok/s。
- 第一次有效文件修改发生在启动后约 27 分 50 秒。
- 首个主思考段触及 32K 输出上限，随后 Claude Code 自动续接并成功写入文件。

## Thinking 配置

Claude Code 按 `--effort max` 发出请求，本地 Ollama 实际执行 thinking-enabled 模式。

## 可用素材

- `desktop-1440x900.png`：桌面成品图
- `mobile-390x844.png`：手机端成品图
- `run-summary.json`：时间、token、功耗与内存数据
- `scorecard.json`：12 项独立功能评分
- `agent-validation.json`：模型、工具调用和文件修改真实性验证
