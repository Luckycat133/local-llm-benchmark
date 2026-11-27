# 无线耳机落地页视频素材

- 正式状态：完成；Claude Code 退出码 0，独立 Vite 构建通过。
- Claude Code 画面耗时：15 分 52 秒；完整 CLI 录像 17 分 31.5 秒。
- 本地模型：`deepseek-v4-flash:q8`，Ollama 实际上下文 262144，Claude Code `high` effort。
- 13 次 Ollama 请求；生成 16497 tokens；加权 Decode 21.38 tok/s；加权 Prefill 193.2 tok/s。
- 长工具调用：CSS 一轮持续 5 分 22 秒，证明心跳兼容层解决了原先 5 分钟误取消。
- 功耗：平均整机 127.02W，峰值 164.6W；平均 GPU 48.31W；无 Swap；最高 SoC 77.46°C；全程热状态正常。
- 质量：功能检查 12/12；人工视觉 8.5/10；桌面与手机均通过；颜色切换、手机菜单、购买 Toast 实际点击通过。
- 推荐镜头：`claude-code-cli.mov`（完整生成）、`mactop-power.mov`（功耗）、`browser-final-tour.mov`（30 秒成品演示）。
