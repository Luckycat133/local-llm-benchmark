# DeepSeek V4 Flash 本地化上层主题研究底稿

- 受众：中文科技视频观众
- 日期：2026-08-25
- 范围：开放权重、开放生态、本地部署工程、本地推理数据边界、Mac 统一内存、MoE/DSpark、模型到 Agent 的工程分层、API 新定价、折旧与碳排情景、产业叙事
- 排除：通用 AI 伦理史、无关模型横评、没有供应商数据支持的云端碳排估算

## 直接结论

本地化把部署选择权、推理数据边界和离线可用性带回用户设备。它依赖开放权重、足够大的可寻址内存和成熟的本地运行时，同时需要承担硬件成本、下载体积、等待时间和工程复杂度。视频使用“开放权重”描述模型发布方式，并分别计算电费与设备占用成本。

## 关键分析

### 开放权重不自动等同完整开源

DeepSeek-V4-Flash-0731 官方模型页将仓库与权重标为 MIT 许可，支持本地运行。OSI 的 Open Source AI Definition 1.0 进一步要求参数、训练代码和足够的数据资料。因此视频可以确认 MIT 开放权重带来的使用、修改和再分发空间，但不应仅凭权重可下载就替整个系统下“完整开源”结论。

### 开放生态的价值来自分层协作

开放权重只是起点。Hugging Face Hub 把模型作为支持版本历史与协作的 Git 仓库分发；Unsloth 等量化项目把官方权重转换为更适合消费级硬件的 GGUF 量化；llama.cpp 提供跨后端推理、GGUF 与 Apple Metal 支持；Ollama在此基础上提供模型管理和本地 API；crouter再处理 Claude Code 所需的协议与长连接适配。不同项目可以独立升级，使模型更快进入新硬件和新应用，但也让来源仓库、量化方法、运行时版本和本地别名成为必须记录的供应链信息。

### 本地部署是一组工程决策

部署至少包含版本、量化、格式与运行时、内存与上下文预算、应用协议五个决策。Ollama 官方文档说明 GGUF 可以通过 Modelfile 导入，量化能以准确率损失换取速度和内存。llama.cpp 官方说明 Apple silicon 是一等支持平台，并通过 Metal 加速，同时支持从 1.5-bit 到 8-bit 的多档量化。对本机而言，192GB 总容量减去约 162GB Q8 权重，名义余量只有约 30GB，macOS、运行时和随上下文增长的 KV cache 都要争用这部分空间。

### 本地推理的数据边界

Ollama 官方说明，本地运行时不会把用户提示词或数据发送给 Ollama，并允许通过 `OLLAMA_NO_CLOUD=1` 关闭云功能。Agent 工作流中的浏览器搜索、远程 MCP 或其他联网工具仍会按各自服务的规则处理任务数据。

### 为什么 M2 Ultra 能运行 162GB 级权重

Apple 官方给出的 M2 Ultra 上限是 192GB 统一内存与 800GB/s 内存带宽。统一内存容量让 GPU 工作负载可以访问远大于常见独立显存的单一内存池。本项目的 162GB Q8 权重能装入这台机器，主要依靠内存容量，并由带宽和运行时效率共同决定最终速度。

DeepSeek V4 Flash 是 MoE 模型。官方模型资料给出的 Flash 规模约为 285B 总参数、每 token 激活约 13B。全部专家权重仍需驻留内存，所以容量压力按总参数计算；每步生成只调度部分专家，因此实际计算量远低于同规模稠密模型。这也解释了 162GB 权重在本机仍能达到十几至二十多 tok/s，具体速度继续受到内存带宽、运行时实现和上下文状态影响。

### DSpark 没有进入本次 Ollama 数据

本机 `ollama --version` 为 0.32.15。服务日志反复出现 `no implementations specified for speculative decoding`，prompt state 同时显示 `draft: 0.000 MiB`，因此原有性能曲线是主模型直接解码基线。

后补实验使用 llama.cpp b10280、官方 10.9GB Q8 DSpark drafter、8K context、512-token 固定输出和单并发。主模型与 drafter 全部进入 Metal 时触发 `kIOGPUCommandBufferCallbackErrorOutOfMemory`。运行时还要为主模型与 draft KV cache、计算图、中间张量和瞬时命令缓冲留出空间；日志显示全 GPU 工作集超过 Metal 建议上限后由命令缓冲返回 OOM。

将 drafter 的 3 层 MoE 专家放到 CPU 后成功：两轮 OFF 为 22.8598/22.8711 tok/s，n=3 ON 为 23.5908/23.3953 tok/s，平均 speedup 1.0274×，接受率 61.52%，输出逐字一致；n=2 虽有 72.25% 接受率，但只有 22.7304 tok/s。结论是本机支持 DSpark，但 Q8 + 192GB 的可用放置方式只带来约 2–3% 增益，不应作为默认配置。

同一补测的 Warm Prefill 由约 95.38 降到 76.65 tok/s，下降约 19.6%。因此不推荐在本机 Q8 默认使用 DSpark。项目内 10.9GB drafter 与下载缓存已在 2026-08-25 删除；Ollama/crouter 默认配置从未启用 DSpark。测试日志、结果和脚本继续保留。

社区数据也呈现了不同硬件与运行时的 DSpark 表现：同为 M2 Ultra 192GB 的 oMLX 公共 benchmark 使用 4-bit MLX 与 Lightning MTP，在 16K 报告 35.7 TG tok/s、157.12GB MLX 活跃峰值和 184.31GB 系统使用峰值；M3 Ultra 512GB 用户自报 DSpark 约 39.8 tok/s；另一名参与 llama.cpp/DS4 讨论的用户称自己在 Metal 上没有获得约 25% 的投机增益；Strix Halo 128GB/Vulkan 案例报告 98GB 主模型和 11GB BF16 drafter 约占 109GB，余下约 19GB 给 KV 与计算，ubatch 2048 可用而 4096 OOM；llama.cpp issue #27155 则报告 Windows/CUDA 下 DeepSeek V4 Flash 0731 + DSpark 的 draft KV 每轮增长并最终 OOM。截至 2026-08-25，社区尚无与本机 `M2 Ultra 192GB + 0731 UD-Q8_K_XL + 官方 Q8 drafter + llama.cpp Metal` 完全一致的公开 OFF/ON 成对测试。

更强 NVIDIA 设备显示 DSpark 的真正适用区间。Unsloth 在 Q4 + llama.cpp 上报告 1×B200 从 62.6 提升至119.7 tok/s（1.91×），4×B200 从61.0提升至112.4（1.84×）。2×H200 可复现仓库在45K输入、1K输出、单路条件下从125.7提升至375.1（2.98×），但并发30时聚合吞吐只从1039.2到1041.1（1.00×），说明GPU已饱和时DSpark主要降低单请求延迟，不一定增加整机吞吐。定制SM89 vLLM/FlashInfer仓库在社区4×48GB RTX 4090环境报告8K→1K约82到366.95 tok/s；Helix的8×RTX PRO 6000生产栈自报约204 tok/s单路、946.6 tok/s整机聚合。只有当目标模型、drafter和KV完整驻留高带宽显存，后端有匹配架构的原生内核，而且负载具有较高接受率时，这些数量级才可能出现。

### 模型标称上下文与本机实测

DeepSeek-V4 论文报告模型架构支持 1M 上下文，并通过压缩注意力降低长上下文推理和 KV cache 成本。本项目在 M2 Ultra 192GB 上实测的冷输入成功下界是 355,325 tokens；量化、运行时、内存、客户端和输出共同决定了这台机器的实际边界。

### API 成本按本次账单计算

2026-08-20 云端三题账户实扣 ¥3.12。本次账单对应缓存命中、未命中和输出三类单价分别为 ¥0.05、¥1.5、¥4.5/百万 token。把 30.802688M 命中输入、0.120731M 未命中输入和 0.311646M 输出代入，结果为 ¥3.1236379，与账户按分显示一致。

### 折旧、回本与碳排情景

页面使用 Apple 中国大陆在 2026-08-25 显示的官方翻新 M2 Ultra 192GB / 1TB 价格 ¥58,199 作为设备计价基准。默认假设为 5 年直线折旧、25% 设备成本归因给 AI、每年 1,000 AI 使用小时，对应 AI 年折旧 ¥2,909.95、每 AI 小时 ¥2.90995。Preview 三题运行约 0.959 小时，分摊折旧约 ¥2.790，加实测电费约 ¥2.863；本次云端三题约 ¥3.1236，对应回本门槛约 954 组三题包/年。

生态环境部公布的 2023 年南方区域电力平均排放因子为 0.4042kgCO₂/kWh。Preview 三题的 108.914Wh 对应约 44.02g CO₂；0731 已保存片段的 345.919Wh 对应约 139.82g CO₂。Apple 对 M2 Ultra 1TB Mac Studio 报告 346kg CO₂e 生命周期碳足迹，其中生产 50%、运输 11%、使用 39%。页面取其中约 61% 的生产与运输碳足迹进行分摊，得到设备折旧与碳排的量级估算。

### 宏观产业叙事：从模型榜单到落地闭环

开放权重把模型能力从单一云服务中解耦，使其可以沿 Hugging Face、量化工具、GGUF、llama.cpp/Ollama、适配层和 Agent 应用迁移。产业竞争随之扩展到权重分发、低成本推理、硬件适配、开发者工具和真实应用的完整闭环。API 按量付费扩大云端可及性，本地运行强化数据边界与控制权，混合路由把二者组合成产品能力；内存、芯片、工具链和社区维护则决定最后一公里。

## 视频表达建议

1. 先讲开放权重带来的部署选择权，再讲本地隐私和离线能力。
2. 用 DeepSeek → Hugging Face → Unsloth → llama.cpp/Ollama → crouter → Claude Code 讲清生态链。
3. 说明本地推理与 Agent 联网工具各自处理哪些数据。
4. 用 192GB、800GB/s、162GB 和 355K 四个数字解释这次实验。
5. 用版本、量化、运行时、上下文、协议五个决策解释部署工程。
6. 用权重、运行时、适配层、Agent 四层框架解释故障归属。
7. 把 1M 写成架构标称，把 355,325 写成本机已证实下界。
8. 明确主评测未启用 DSpark；后补实验兼容但只有约 2.7% 平均收益。
9. 展示三类 Token 的数量、单价和 ¥3.12 实际扣费计算过程。
10. 用可调参数讲折旧与回本；碳排只比较有可靠数据的一侧。
11. 宏观叙事聚焦“能力落地闭环”，避免把技术视频讲成没有证据的国别口号。

## Claim-to-source ledger

| 论点 | 来源 | 发布者 / 日期 | URL | 访问说明 |
|---|---|---|---|---|
| 0731 权重为 MIT 许可；支持本地运行；0731 取代 Preview | DeepSeek-V4-Flash-0731 model card | DeepSeek-AI / 2026 | https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-0731 | 2026-08-25 访问 |
| 1M 上下文与压缩注意力、KV cache 效率 | DeepSeek-V4 paper | DeepSeek-AI / 2026-04-26 | https://arxiv.org/abs/2606.19348 | 2026-08-25 访问 |
| 完整开源 AI 还需要代码和数据资料 | Open Source AI Definition 1.0 | Open Source Initiative / 2024 | https://opensource.org/ai/open-source-ai-definition | 2026-08-25 访问 |
| M2 Ultra 支持 192GB 统一内存与 800GB/s 带宽 | Apple introduces M2 Ultra | Apple / 2023-06-05 | https://www.apple.com/newsroom/2023/06/apple-introduces-m2-ultra/ | 2026-08-25 访问 |
| 本地提示词不回传；可禁用 Ollama Cloud；默认绑定本机地址 | Ollama FAQ | Ollama / 持续更新 | https://docs.ollama.com/faq | 2026-08-25 访问 |
| 模型仓库提供版本历史、协作和大文件分发 | Repositories | Hugging Face / 持续更新 | https://huggingface.co/docs/hub/repositories | 2026-08-25 访问 |
| GGUF、多档量化、Metal 与 Apple silicon 支持 | llama.cpp README | ggml-org / 持续更新 | https://github.com/ggml-org/llama.cpp | 2026-08-25 访问 |
| GGUF 可通过 Modelfile 导入；量化以精度换速度与内存 | Importing a Model | Ollama / 持续更新 | https://docs.ollama.com/import | 2026-08-25 访问 |
| 0731 Q8 为 162GB；Q4 为 155GB | DeepSeek-V4-Flash-0731-GGUF | Unsloth / 2026 | https://huggingface.co/unsloth/DeepSeek-V4-Flash-0731-GGUF | 2026-08-25 访问 |
| 本地 Claude Code 的心跳、上下文与 thinking 适配 | crouter README | Luckycat133 / 持续更新 | https://github.com/Luckycat133/crouter | 2026-08-25 访问 |
| Flash 约 285B 总参数、每 token 约 13B 激活 | DeepSeek V4 Model Card | DeepSeek / 2026 | https://fe-static.deepseek.com/chat/transparency/deepseek-V4-model-card-EN.pdf | 2026-08-25 访问 |
| llama.cpp 的 DSpark 路径需要 draft model 与 speculative 参数 | llama.cpp DSpark support | ggml-org / 2026 | https://github.com/ggml-org/llama.cpp/discussions/25167 | 2026-08-25 访问；本机是否启用以本地日志为准 |
| M2 Ultra 192GB、4-bit MLX、Lightning MTP 公开运行数据 | oMLX Benchmark | oMLX 社区 / 2026-08-10 | https://omlx.ai/benchmarks/zrm0i3py | 不同量化和运行时，不替代本机 Q8 llama.cpp A/B |
| 512GB M3 Ultra 社区自报 DSpark 约 39.8 tok/s | Reddit r/MacStudio | 社区用户 / 2026 | https://www.reddit.com/r/MacStudio/comments/1vji6vg/deepseekv4flash0731_at_398_toks_on_my_m3_ultra/ | 社区自报，量化与运行时未形成统一基准 |
| 社区参与者称 Metal 上未获得约 25% 投机增益 | Reddit r/LocalLLaMA | 社区用户 / 2026 | https://www.reddit.com/r/LocalLLaMA/comments/1vc4b8u/dsv4_flash_0731_and_mtp_in_llamacpp/ | Metal 社区实测 |
| 128GB Strix Halo 的 DSpark 驻留与 ubatch OOM 边界 | Reddit r/LocalLLaMA | 社区用户 / 2026 | https://www.reddit.com/r/LocalLLaMA/comments/1vlmh0b/deepseek_v4_flash_0731_at_27_ts_decode_on_strix/ | Vulkan 与不同量化配置 |
| DeepSeek V4 Flash 0731 + DSpark draft KV 增长报告 | llama.cpp issue #27155 | 社区用户 / 2026-08-16 | https://github.com/ggml-org/llama.cpp/issues/27155 | Windows/CUDA 的 draft KV 问题 |
| M3 Ultra 60 GPU 的 oMLX MTP ON/OFF | Reddit r/oMLX | 社区用户 / 2026 | https://www.reddit.com/r/oMLX/comments/1vl0vkl/updated_deepseekv4flash0731_benchmarks_on_omlx/ | 4K小幅提升，8K出现回退 |
| 1×/4× B200 的 llama.cpp DSpark 成对数据 | Unsloth DSpark README | Unsloth / 2026 | https://huggingface.co/unsloth/DeepSeek-V4-Flash-0731-GGUF/blob/main/dspark/README.md | Q4、greedy、长输出；1×1.91、4×1.84 |
| 2×H200 的 DSpark 单路与高并发成对数据 | kaitakuai experiments | 社区可复现仓库 / 2026-07-31 | https://github.com/kaitakuai/experiments/tree/main/2026-08/deepseek-v4-flash-0731-2xh200 | 单路最高2.98×；并发30聚合1.00× |
| 4×RTX 4090 SM89 定制 vLLM/FlashInfer DSpark 数据 | yhfgyyf/vllm-deepseek-v4-sm89 | 社区可复现仓库 / 2026 | https://github.com/yhfgyyf/vllm-deepseek-v4-sm89 | 社区48GB改卡与定制运行栈 |
| 8×RTX PRO 6000 vLLM+DSpark 生产自报 | HelixML engineering blog | HelixML / 2026-08-14 | https://helix.ml/blog/running-ds4-on-rtx-pro-6000 | 单路和整机聚合数据 |
| 本次账单单价：缓存命中0.05、未命中1.5、输出4.5元/百万 | 模型与价格 | DeepSeek API Docs | https://api-docs.deepseek.com/zh-cn/quick_start/pricing | 2026-08-20 运行计算 |
| M2 Ultra 192GB / 1TB 官方翻新价 ¥58,199 | Apple 官方翻新商店 | Apple 中国大陆 / 动态价格 | https://www.apple.com.cn/shop/product/G180KCH/A | 2026-08-25 实时复核；价格可能变化 |
| 2023 南方区域电力平均排放因子 0.4042kgCO₂/kWh | 2023年电力二氧化碳排放因子 | 生态环境部、国家统计局 / 2025-12-31 | https://www.mee.gov.cn/xxgk2018/xxgk/xxgk01/202512/t20251231_1139517.html | 2026-08-25 访问 |
| M2 Ultra 1TB Mac Studio 生命周期 346kgCO₂e | Mac Studio Product Environmental Report | Apple / 2023 | https://www.apple.com/lae/environment/pdf/products/desktops/Mac_Studio_PER_June2023.pdf | 2026-08-25 访问；非192GB专属值 |
