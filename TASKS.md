# Qwen3.8-27B 本地工程评测任务清单

## 一、Qwen3.8-27B Q8 完整单模型评测状态

- [x] **长上下文能力**：8K–192K 检索、输出衰减、Prefix Cache 与多信息聚合已完成并封存。
- [x] **256K 极限分配**：256K context 分配、237K 实际输入检索、约 250K 输入 + 2K 输出完成。
- [x] **YaRN 上下文扩展**：
  - [x] 原生 256K 与 YaRN 2× (512K) 质量与时间矩阵测试完成。
  - [x] 8K 配对（原生 vs YaRN2）综合质量 100/100 验证完成。
  - [x] YaRN 4× (1M)：在约 32% Prefill 遇到 Metal `Impacting Interactivity` 中断（非 OOM），已明确停测并关闭重试。
- [x] **MTP 与 DFlash2 草稿加速**：
  - [x] Q8 8K MTP 开关配对测试完成（端到端 18.34→16.03 tok/s，接受率 49.8%，属于负优化）。
  - [x] DFlash2 长上下文（8K–64K）配对完成，Decode 加速达 1.7x–2.2x。
- [x] **多模态与原生视频理解**：
  - [x] 基础多模态（OCR、空间、图表、多图）与高难多模态（整题 2/4、分项 13/16）完成。
  - [x] 原生视频理解（直接提交 9 秒 MP4 到 `video_url`）补测完成（2/3 题目通过）。
- [x] **前端 Coding Agent**：
  - [x] 7 个高难度复杂单文件前端成品全部完成，已通过 1080P 录屏验证与自动化抽帧检查。
- [x] **工程 Agent**：两道题虽已完成，但因难度与输出规模不足，已排除在正式展示包外。

## 二、Qwen3.8 多量化版本对比评测状态

- [x] **速度基准（8K / 16K / 32K / 64K 折线）**：
  - [x] Bonsai (2-bit)、Q2、Q4 (OptiQ)、Q8 四个模型在默认 Metal 配置下全部完成测试与独立核验（128K 取消）。
- [x] **量化 MTP 开关对比**：
  - [x] Q4 OptiQ 8K MTP 配对完成（Decode 14.88→19.47 tok/s，加速 +30.8%）。
  - [x] Q8 8K MTP 配对完成（Decode 18.34→16.03 tok/s，减速 -12.6%）。
- [x] **DFlash 跨量化对比**：
  - [x] Bonsai (2-bit) 投机采样加速 +24.7%（33.64→41.95 tok/s，接受率 82.2%）。
  - [x] Q2 与 Q4 OptiQ 在当前草稿头下呈现负优化，已记录边界结论。
- [x] **Q2 短题格式退化诊断**：
  - [x] 完成同权重下 MLX-LM 与 MLX-VLM 对照，复现并记录了思考格式失败与算术错答。
- [x] **硬件分立与超长上下文实测（2026-11-08）**：
  - [x] Mac Studio (M2 Ultra 192GB, Batch 256) 历史基准归档为 `mac_studio_m2ultra_benchmark.json`。
  - [x] Mac mini (M5 Pro 64GB, Batch 512) 生产实测归档为 `mac_mini_m5pro_production.json`，补齐 128K、192K 及 256K 极限档。
  - [x] 生成硬件分立对比图表，验证了 KV 前缀缓存（>98.7% 命中率）带来的 140x~400x 首字延迟优化。

## 三、离线契约与故障注入测试（2026-12-23）

- [x] 新增 `tests/test_bonsai_queue_cache_contracts.py` 与 `tests/test_optiq_speedbench_multimodal_contracts.py`，覆盖原子写入、PID/会话边界与超时/错误恢复。

