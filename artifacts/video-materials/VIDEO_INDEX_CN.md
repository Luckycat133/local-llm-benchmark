# 1080p 视频素材索引

这里的 15 段视频已经统一为：

- 1920×1080
- H.264 MP4
- 30fps
- 无音轨
- 保持原始画面比例，必要时加黑边，不拉伸

## Preview 本地 Q8

| 文件 | 时长 | 内容 | 使用建议 |
|---|---:|---|---|
| `preview-q8-01-ocean-browser-1080p.mp4` | 1:08 | Three.js 海洋成品动画 | 展示本地模型的视觉上限 |
| `preview-q8-01-ocean-claude-code-1080p.mp4` | 18:38 | Claude Code 工作过程 | 展示读写、思考和工具调用 |
| `preview-q8-02-product-browser-1080p.mp4` | 0:30 | 无线耳机页面浏览 | 本地成品 B-roll |
| `preview-q8-02-product-claude-code-1080p.mp4` | 17:32 | Claude Code 工作过程 | 与云端完成速度对比 |
| `preview-q8-02-product-mactop-1080p.mp4` | 17:26 | mactop 资源监控 | 展示 GPU、功耗和内存 |
| `preview-q8-03-dashboard-browser-1080p.mp4` | 2:24 | 能源仪表盘页面浏览 | 本地结构化 UI 成品 |
| `preview-q8-03-dashboard-claude-code-1080p.mp4` | 12:39 | Claude Code 工作过程 | 展示 Agent 执行过程 |
| `preview-q8-03-dashboard-mactop-1080p.mp4` | 12:29 | mactop 资源监控 | 展示持续负载 |

海洋任务原来的 mactop 录像为黑屏，已经清理。

## 官方云端 Flash

| 文件 | 时长 | 内容 | 使用建议 |
|---|---:|---|---|
| `cloud-flash-01-ocean-full-run-1080p.mp4` | 6:50 | 海洋题屏幕片段 | 从 33:03 的任务中选取 |
| `cloud-flash-02-product-full-run-1080p.mp4` | 6:03 | 落地页屏幕片段 | 接近完整，任务总时长 6:21 |
| `cloud-flash-03-dashboard-full-run-1080p.mp4` | 6:07 | 仪表盘屏幕片段 | 从 11:01 的任务中选取 |

三题 Agent 墙钟时间分别为 33:03、6:21 和 11:01。

## 0731 本地 Q8

| 文件 | 时长 | 内容 | 使用建议 |
|---|---:|---|---|
| `0731-q8-01-ocean-browser-1080p.mp4` | 1:00 | 已有海洋成品的动态水面、日光反射和参数面板 | 0731 海洋成品 B-roll |
| `0731-q8-02-product-browser-1080p.mp4` | 0:52 | 已有产品页的配色、滚动、购买区和交互反馈 | 0731 产品页成品 B-roll |
| `0731-q8-02-product-waiting-power-1080p.mp4` | 37:35 | Claude Code 等待与 mactop 画面 | 只用于解释异常等待、功耗和运行问题 |
| `0731-q8-03-dashboard-full-run-1080p.mp4` | 1:08:48 | Claude Code + mactop 完整运行 | 0731 Q8 的完整 Agent 素材 |

0731 产品页成品后来独立构建并完成评分：功能 12/12、视觉 84/100，记录在 `../../frontend-results/0731-product-salvage/`。

0731 海洋和产品页提供成品 B-roll；0731 仪表盘提供完整 Agent 录像和功能评分 12/12。

## 其他素材

- `../stills/`：按模型分组的桌面、手机和交互截图。
- `../thumbnails/`：每段视频的快速预览图。
- `../../deepseek-v4-evaluation-20260821/charts/`：6 张性能、边界、前端和成本图。
- `../../deepseek-v4-evaluation-20260821/report/video_notes.md`：剪辑结构与 B-roll 清单。
- `../SHA256SUMS.txt`：15 段视频的完整性校验值。
