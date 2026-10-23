# DeepSeek V4 Flash 0731 Q8 · DSpark ON/OFF

## 结论

这台 M2 Ultra 192GB 可以运行 DSpark，但不适合默认启用。Q8 主模型占用已经很高，10.9GB drafter 全量放入 Metal 会触发 `kIOGPUCommandBufferCallbackErrorOutOfMemory`；把 drafter 的 3 层 MoE 专家放到 CPU 后可以稳定运行，但两轮 n=3 对照平均只提升约 2.7%。

OOM 的直接原因是：**全 GPU 工作集与瞬时 Metal 驻留预算超限**。运行时同时需要主模型、drafter、两套 KV cache、计算图、中间张量和瞬时命令缓冲；日志先给出工作集超过建议上限，随后由 Metal 命令缓冲返回 OOM。

## 固定条件

- llama.cpp：b10280 (`61881b1f7`)
- 主模型：现有 Ollama DeepSeek-V4-Flash-0731 UD-Q8_K_XL blob
- drafter：`dspark-DeepSeek-V4-Flash-0731-Q8_0.gguf`，10.9GB
- 上下文：8,192
- 输出：固定 512 tokens
- 单并发、temperature 0、seed 20260825、Flash Attention ON
- 主模型全部 Metal；可用配置将 drafter 3 层 MoE 专家放到 CPU

## 结果

| 轮次 | 模式 | n-max | Decode tok/s | 相对同轮 OFF | 接受率 | 输出 |
|---|---|---:|---:|---:|---:|---|
| 1 | OFF | — | 22.8598 | 1.000× | — | 512 tokens |
| 1 | ON，CPU drafter MoE | 3 | 23.5908 | 1.032× | 61.52% | 与 OFF 逐字一致 |
| 2 | OFF | — | 22.8711 | 1.000× | — | 512 tokens |
| 2 | ON，CPU drafter MoE | 3 | 23.3953 | 1.023× | 61.52% | 与 OFF 逐字一致 |
| 追加 | ON，CPU drafter MoE | 2 | 22.7304 | 约 0.994× | 72.25% | 512 tokens |

n=3 两轮平均 speedup：`1.0274×`，即约 `+2.74%`。n=2 虽然接受率更高，但减少了每轮可接受 token 数，最终略慢于 OFF。

## 失败边界

最初严格按全 Metal 方式运行：

```text
--spec-type draft-dspark
--spec-draft-n-max 3
--gpu-layers-draft 99
```

drafter 正确初始化后，Metal 首先报告：

```text
Insufficient Memory (kIOGPUCommandBufferCallbackErrorOutOfMemory)
```

加入下面这项后可稳定运行：

```text
--spec-draft-n-cpu-moe 3
```

## 社区对照（2026-08-25）

以下公开结果展示不同硬件和后端的运行速度：

| 社区证据 | 观察 | 与本机结果的关系 |
|---|---|---|
| M3 Ultra 512GB 社区自报 | DSpark 约 39.8 tok/s；另有 oMLX 用户自报约 40 tok/s | 更大统一内存与不同运行时带来更高速度 |
| M2 Ultra 192GB / oMLX 公共 benchmark | 4-bit MLX、16K、Lightning MTP：35.7 TG tok/s；MLX 活跃峰值 157.12GB，系统使用峰值 184.31GB | 更小量化和 MLX 路径提高了同容量设备的速度 |
| llama.cpp / Metal 社区讨论 | 一名参与者在 Metal 上没有获得约 25% 的 MTP/投机增益 | 与本机 +2.7% 的方向相近 |
| Strix Halo 128GB / Vulkan 社区实测 | 98GB 主模型 + 11GB BF16 drafter 约占 109GB，留下约 19GB 给 KV/计算；ubatch 2048 可用、4096 OOM，持续解码 26.76 tok/s | KV 与计算缓冲余量决定运行边界 |
| llama.cpp issue #27155（Windows/CUDA） | 报告 DeepSeek V4 Flash 0731 + DSpark 每轮 PP+TG 后 draft KV 约增长 10MB，数百轮后 OOM | 展示 DSpark 的额外缓存与驻留压力 |
| 1× B200 180GB / llama.cpp Q4 | 62.6→119.7 tok/s，1.91×；4×B200 为61.0→112.4，1.84× | 成对数据说明目标和drafter完整驻留高带宽HBM时，DSpark才可能接近宣传增益 |
| 2× H200 SXM / vLLM | 45K→1K单路125.7→375.1，2.98×；并发30聚合1039.2→1041.1，仅1.00× | DSpark可显著降低单请求延迟，但GPU已经饱和时未必提高整机吞吐 |
| 4× RTX 4090 SM89 / 定制vLLM | 8K→1K约82→366.95 tok/s | 社区48GB改卡、定制FlashInfer和CUDA栈 |
| 8× RTX PRO 6000 96GB / 生产自报 | vLLM+DSpark约204 tok/s单路、946.6 tok/s整机聚合 | 大显存多卡生产栈释放出明显收益 |

本机结果采用 `M2 Ultra 192GB + 0731 UD-Q8_K_XL + 官方 Q8 drafter + llama.cpp Metal` 的 OFF/ON 成对数据；社区数据作为不同设备的速度参考。

社区来源：

- https://www.reddit.com/r/MacStudio/comments/1vji6vg/deepseekv4flash0731_at_398_toks_on_my_m3_ultra/
- https://omlx.ai/benchmarks/zrm0i3py
- https://www.reddit.com/r/LocalLLaMA/comments/1vc4b8u/dsv4_flash_0731_and_mtp_in_llamacpp/
- https://www.reddit.com/r/LocalLLaMA/comments/1vlmh0b/deepseek_v4_flash_0731_at_27_ts_decode_on_strix/
- https://github.com/ggml-org/llama.cpp/issues/27155
- https://huggingface.co/unsloth/DeepSeek-V4-Flash-0731-GGUF/blob/main/dspark/README.md
- https://github.com/kaitakuai/experiments/tree/main/2026-08/deepseek-v4-flash-0731-2xh200
- https://github.com/yhfgyyf/vllm-deepseek-v4-sm89
- https://helix.ml/blog/running-ds4-on-rtx-pro-6000

## 最终配置决定

本机不推荐启用 DSpark，也不修改 Ollama 或 crouter 默认配置。现有 Ollama 直接解码基线更简单、内存余量更大；DSpark 只有约 2–3% Decode 增益，Warm Prefill 还从约 95.38 降至 76.65 tok/s（约 −19.6%）。

用于启用 DSpark 的 10.9GB 辅助权重和下载缓存已于 2026-08-25 从 `models/dspark/` 删除。该操作不影响 0731 Q8 主模型。测试脚本、日志和结果保留，以便复核这次结论，但脚本默认依赖的 drafter 已不存在，无法误启用。

DSpark 更适合主模型、drafter 与 KV 能完整驻留 GPU，并拥有匹配原生内核的 B200、H200 或多张大显存 NVIDIA 卡。本机 Q8 需要把 drafter 回退到 CPU，因此保持关闭。

## 结果目录

- `runs/dspark-8k-512-20260825/`：OFF 基线与全 Metal OOM
- `runs/dspark-8k-512-cpu-draft-20260825/`：首轮可用 DSpark
- `runs/dspark-8k-512-repeat-20260825/`：完整 warm OFF/ON 复测
- `runs/dspark-8k-512-n2-20260825/`：n=2 追加测试
