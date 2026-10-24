# Three.js 海洋视频素材

- 正式状态：完成；Claude Code 退出码 0，独立 Vite 构建通过。
- 原始一句话提示词：`用three.js+html生成海洋风景画，越真实越好。`
- Claude Code 画面耗时：16 分 38 秒；完整 CLI 录像约 18 分 38 秒。
- 15 次 Ollama 请求；生成 18718 tokens；加权 Decode 21.31 tok/s；加权 Prefill 178.68 tok/s。
- 首轮约 8 分 52 秒才首次修改文件；心跳代理成功跨过 Claude Code 原先的 5 分钟误取消。
- 功耗：平均整机 130.87W，峰值 160.02W；平均 GPU 46.17W；无 Swap；最高 SoC 77.41°C；全程热状态正常。
- 功能：10/10；桌面与手机 canvas 均覆盖首屏，动画和轨道控制可用，旧版黑屏已修复。
- 视觉：4.0/10。优点是海面动态和层次成立；缺点是画面发灰、白色云粒子失真、太阳与海鸥不明显，未达到写实目标。
- 推荐镜头：`claude-code-cli.mov`、`mactop-power.mov`、`browser-final-animation.mov`；并展示 `desktop-1440x900.png` 说明功能通过不等于画质优秀。
