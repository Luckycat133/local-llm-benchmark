# Qwen 3.8 27B 硬件分立评测与超长上下文补充报告

**记录日期**：2026-11-08  
**数据归属**：`artifacts/Qwen3.8量化对比/数据与复现/`  
**硬件分立说明**：鉴于历史基准与本次生产实测基于完全不同的硬件平台与显存容量，本项目严格**拆分为两份独立数据集**进行对比与制图，避免混淆不同硬件架构的性能特征。

---

## 1. 双硬件平台与独立数据集对照

| 维度 | 数据集 1: 历史基准 (Mac Studio) | 数据集 2: 生产实测与补充 (Mac mini) |
|---|---|---|
| **设备型号** | **Mac Studio** | **Mac mini (Mac17,16)** |
| **SoC 芯片** | **Apple M2 Ultra** (76-core GPU, 24-core CPU) | **Apple M5 Pro** (18-core: 6 Super + 12 Perf) |
| **统一内存** | **192 GB** 统一内存 (UMA) | **64 GB** 统一内存 (UMA, Wired 上限 51.3 GiB) |
| **批处理设置** | `-b 256 -ub 256` | `-b 512 -ub 512` |
| **覆盖区间** | 8K, 16K, 32K, 64K（**128K 历史未启动**） | 8K, 32K, 64K, 128K, 192K, 256K 极限（**全量补齐**） |
| **模型量化** | Bonsai, Q2, Q4 OptiQ, Q8 MLX | Qwen 3.8 27B (Q4_K_M GGUF) + DFlash2 Q8_0 GGUF |
| **样本量** | 16 个终态基准点 (冷启动单流) | 1,639 次真实长程 Agent 推理任务 |
| **独立数据文件** | [`mac_studio_m2ultra_benchmark.json`](./数据/mac_studio_m2ultra_benchmark.json) | [`mac_mini_m5pro_production.json`](./数据/mac_mini_m5pro_production.json) |

---

## 2. 硬件分立对比与交叉验证 (8K / 32K / 64K)

将两份数据集在相同上下文深度下进行对照分析：

| 上下文深度 | Mac Studio (M2 Ultra 192GB)<br/>Q4 OptiQ (b256) | Mac Studio (M2 Ultra 192GB)<br/>Q8 DFlash (b256) | Mac mini (M5 Pro 64GB)<br/>Q4 DFlash (b512) | 跨硬件与跨批次方差分析 |
|---|---|---|---|---|
| **8,192 (8K)** | Prefill: 215.8 tok/s<br/>Decode: 12.89 tok/s | Prefill: 252.1 tok/s<br/>Decode: 41.36 tok/s | **Prefill: 363.4 tok/s**<br/>**Decode: 30.87 tok/s** | • **Prefill 提升 +68.4% (vs Q4) / +44.1% (vs Q8)**：M5 Pro 新架构单核算力强劲，结合 `-b 512` 更好填满内存总线带宽。<br/>• **Decode 加速**：DFlash 草稿使 Q4 从 AR 原生 12.89 提速至 30.87 tok/s（2.39倍加速）。 |
| **32,768 (32K)** | Prefill: 224.4 tok/s<br/>Decode: 21.78 tok/s | Prefill: 217.8 tok/s<br/>Decode: 33.78 tok/s | **Prefill: 287.3 tok/s**<br/>**Decode: 19.13 tok/s** | • **Prefill 提升 +28.0% (vs Q4) / +31.9% (vs Q8)**。<br/>• **Decode 表现**：Mac mini 上真实代码任务思维链混合生成，接受率 35%~42%，Decode 稳定在 19.1 tok/s。 |
| **65,536 (64K)** | Prefill: 168.7 tok/s<br/>Decode: 15.24 tok/s | Prefill: 186.9 tok/s<br/>Decode: 26.70 tok/s | **Prefill: 231.2 tok/s**<br/>**Decode: 16.11 tok/s** | • **Prefill 提升 +37.0% (vs Q4) / +23.7% (vs Q8)**。<br/>• **TTFT 压制**：Mac Studio 冷测试 TTFT 为 350~388s；Mac mini 在 97.7% 前缀缓存命中下，**多轮实际平均 TTFT 仅为 9.99 秒**。 |

---

## 3. Mac mini M5 Pro 超长上下文补充指标 (128K / 192K / 256K 极限)

Mac Studio 历史基准在此区间为“128K未启动”，现由 Mac mini M5 Pro 生产数据集全量补充：

| 上下文区间 | 目标 Token 档位 | 样本量 (Runs) | 实测 Prefill 速度 | 实测 Decode 速度 | KV 缓存平均命中率 | 投机草稿接受率 (平均接受长度) | 平均首字延迟 (TTFT) |
|---|---|---|---|---|---|---|---|
| **100K - 150K** | **128K** (131,072) | 357 | **171.7 tok/s** | **12.49 tok/s** | **98.7%** | 38.2% (3.69 tokens) | **11.81 秒** (冷启动预估 ~763s) |
| **150K - 200K** | **192K** (196,608) | 429 | **133.8 tok/s** | **10.16 tok/s** | **98.9%** | 41.6% (3.88 tokens) | **17.10 秒** (冷启动预估 ~1,469s) |
| **> 200K (极限)** | **256K 极限** (213K~251.6K) | 612 | **126.8 tok/s** | **8.12 tok/s** | **99.1%** | 42.1% (3.28 tokens) | **20.97 秒** (冷启动实测 1,698s / ~28.3m) |

### 64GB 统一内存边界观测
- 在 Mac mini 64GB 架构下，达到 251,464 tokens 时，有线内存（Wired Memory）逼近 51.3 GiB，瞬态注意力计算缓冲区接近物理极限；
- 建议 Mac mini 64GB 单会话上限控制在 240K tokens 以内；若需继续长程任务，在新会话携带摘要继续。

---

## 4. 关键工程发现与增益

1. **KV Cache 前缀缓存对超长上下文的决定性价值**：
   - 21.5 万 token 冷启动（Cold Prefill）耗时高达 **1,698 秒（约 28.3 分钟）**；
   - 在多轮高前缀命中（Warm Cache 99.1%~99.9%）下，TTFT 骤降至 **4.3 秒 ~ 12.2 秒**，加速比达 **140x ~ 400x**；
   - 累计复用 **6,642,938 tokens**，直接节省 **12.3 小时** 的 GPU 预填充算力。
2. **DFlash 投机采样在超长上下文中保持强劲**：
   - 即使在 200K+ 极限上下文下，草稿接受率仍维持在 41.6%~42.1%（平均每次验证生成 3.28~3.88 tokens），将生成速度稳定在 8.12 tok/s。

---

## 5. 独立生成的对比图表

基于两份独立硬件数据集，已生成三张高分辨率专业图表：
1. **Prefill 吞吐跨设备对比图**：
   - [MacStudio_vs_MacMini_Prefill吞吐对比.png](../图表/MacStudio_vs_MacMini_Prefill吞吐对比.png)
   - 清晰标识 Mac Studio（M2 Ultra 192GB，Max 64K）与 Mac mini（M5 Pro 64GB，延伸至 256K）的曲线分立及 +68.4% / +37.0% 提升。
2. **Decode 生成速度跨设备对比图**：
   - [MacStudio_vs_MacMini_Decode生成速度对比.png](../图表/MacStudio_vs_MacMini_Decode生成速度对比.png)
   - 对比 AR 原生基准与 DFlash 投机加速在不同上下文深度下的表现。
3. **Mac mini 超长衰减与 KV Cache 加速图**：
   - [MacMini_M5Pro_超长上下文衰减与KVCache加速.png](../图表/MacMini_M5Pro_超长上下文衰减与KVCache加速.png)
   - 左图展示 2K 至 251.6K 全程衰减曲线，右图对数刻度对比冷启动（~28.3m）与热缓存（4.3~20.97s）的极限制动效果。
4. **制图脚本**：
   - [generate_split_hardware_charts.py](../../../scripts/report/generate_split_hardware_charts.py)
