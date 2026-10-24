# 能源监控仪表盘视频素材

- 正式状态：完成；Claude Code 退出码 0，独立 Vite 构建通过，控制台 0 错误、0 警告。
- Claude Code 报告工作时间：15 分 6 秒；整轮墙钟时间 19 分 15 秒。
- 本地模型：`deepseek-v4-flash:q8`，Ollama 实际上下文 262144，Claude Code `high` effort。
- 13 次 Ollama 请求；生成 14758 tokens；加权 Decode 21.26 tok/s；加权 Prefill 147.14 tok/s；最大单次提示 29066 tokens。
- 冷加载约 8.07 秒；多次响应超过 5 分钟，透明 SSE 心跳避免 Claude Code 误取消。
- 功耗：基线 19.28W；平均整机 117.43W，峰值 160.14W；平均 GPU 44.66W；无 Swap；最高 SoC 74.51°C；全程热状态正常。
- 能耗：模型阶段 34.147Wh，总能耗 8.33 J/generated token；扣除基线后约 6.947 J/generated token。
- 质量：功能检查 12/12；人工视觉 8.7/10；桌面与手机均通过；实时更新、7D 切换、指标反馈、告警关闭和手机菜单实际操作通过。
- 推荐镜头：`claude-code-cli.mov`（主体生成）、`mactop-power.mov`（功耗）、`browser-final-tour.mov`（实时图表与交互）、`desktop-1440x900.png` 和 `mobile-390x844.png`（清晰定帧）。
- 录屏说明：两段窗口主录屏各约 12.5 分钟，覆盖主体生成但在 Claude 最终回复前停止；最终回复已另存 `/tmp/dashboard-cli-final.png`，成品浏览器录像为 143.9 秒。
