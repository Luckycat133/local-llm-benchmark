# 视频制作入口

按下面顺序找素材即可：

1. `DeepSeek-V4-Flash-0731-下载与部署教程.md`：视频承诺的完整下载教程，覆盖 macOS、Windows、Linux，以及 Ollama、llama.cpp、LM Studio、HTTP API 和 Claude Code+crouter。
2. `interactive-dashboard/presentation.html`：视频讲解专用的 16:9 演示页，一屏一个结论，带翻页、全屏和安全框；不嵌入提词或逐字稿。
3. `SCRIPT_CUES_CN.md`：23 页提词卡；每页只有讨论内容、必说结论和转场，不是逐字稿。
4. `SCRIPT_FULL_CN.md`：与 23 页演示一一对应的自然口语逐字稿。
5. `interactive-dashboard/index.html`：完整中文互动数据报告，包含动态图表与 Preview / 云端 / 0731 三栏成品对比。
6. `package/deepseek-v4-benchmark-data-20260825.tar.gz`：当前数据、网页、截图、脚本和报告合集，不含视频。
7. DeepSeek 旧视频素材未重复复制到本仓库；本机归档位于 `/Users/jack/deepseek-v4-benchmark/artifacts/video-materials/`（约 1.3 GB），索引为该目录下的 `VIDEO_INDEX_CN.md`。
8. 旧归档中的 `1080p/` 是可直接导入剪辑软件的视频；`stills/` 是本地 Preview、云端 Flash、0731 Q8 的桌面和手机截图。
10. `deepseek-v4-evaluation-20260821/charts/`：6 张可直接使用的图表。
11. `deepseek-v4-evaluation-20260821/report/video_notes.md`：视频结构与 B-roll 清单。
12. `deepseek-v4-evaluation-20260821/report/report_cn.md`：完整中文数据报告。
13. `deepseek-v4-evaluation-20260821/data/`：上下文、Agent、前端和成本 CSV。
14. `dspark-benchmark-20260825/REPORT_CN.md`：本机 DSpark OFF/ON 与跨硬件参考。

`frontend-comparison/runs/` 保存原始运行数据。DeepSeek 旧视频只保留一份外置归档，避免在两个工程间复制 1.3 GB；Qwen 交付不依赖该归档。
