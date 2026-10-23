# Agent 模型配置与启动检查

复核：2026-10-01。统一配置真源是 `configs/agent_model_profiles.json`；`scripts/benchmark/agent_profile_check.py` 提供模型身份审计、请求参数、环境变量和启动计划。运行 ` .venv/bin/python scripts/benchmark/agent_profile_check.py --plan` 查看四个配置；不下载、不加载模型。计划不是已验证运行结果。

## 固定设置

Qwen 原模型卡与 Bonsai 作者模型卡均推荐思考模式 temperature=1、top_p=0.95、top_k=20、min_p=0、presence_penalty=0、repetition_penalty=1。使用 xhigh，保留思考历史，不设 thinking budget。原生上下文为262144；实际输出上限按真实输入token后剩余窗口计算，不能把整个上下文误称独立输出长度。

来源：[Qwen 官方模型卡](https://huggingface.co/Qwen/Qwen3.8-27B)、[Bonsai 作者模型卡](https://huggingface.co/prism-ml/Ternary-Bonsai-2-27B-mlx-2bit)。Q2/Q4量化发布者未提供替代的统一Agent采样建议，沿用基座思考参数；不采用发布者短greedy冒烟参数替代正式Agent配置。

借鉴Q8的串行请求、前缀缓存、工具调用绑定、完整历史与资源记录。Q8旧文本后端的32GiB prompt-cache不能原样塞进其他后端。已安装MLX-VLM0.6.8使用 APC_ENABLED=1、APC_EXACT_CACHE_ENTRIES=2、APC_TRACE=1；新版上游参数与热修改接口不能视为本地已支持。Prefill256是本机Metal故障后验证的工程设置，不是模型官方推荐。不开额外KV量化、不加入n-gram等新变量。

## 各模型启动边界

| 模型 | 准备的后端与缓存 | MTP | 正式运行前未完成项 |
| --- | --- | --- | --- |
| Bonsai | 专用Hadamard加载器，MLX-VLM APC | OFF | 同请求边界已启用APC；实际命中及完整多模态门禁待验证 |
| Q2 | 已下载视觉版，MLX-VLM APC | OFF | 真实缓存、工具、图片与视频冒烟 |
| Q4 | 固定OptiQ版本，文本prompt-cache 8GB，Prefill256 | ON，depth1；配对OFF只删除MTP参数 | 权重、隔离runtime、真实缓存/MTP/工具/多模态验证 |
| Q8 | 现有MLX视觉权重，APC；OFF可用此后端 | ON尚不能生成有效启动命令 | MTP侧车已获取；兼容加载及完整runtime门禁 |

Q4固定为 `mlx-community/Qwen3.8-27B-OptiQ-4bit@a97e1450285cb818b0572a3515f0fc59b8cd7228`，混合4/8-bit，不冒充纯4-bit。MTP和BF16视觉侧车存在；旧MLX-VLM不会自动发现其嵌套MTP文件。OptiQ 0.5.19图像路径不传文本prompt cache，不能声称图片命中缓存；官方视觉页未证明Qwen视频支持。来源：[服务参数](https://mlx-optiq.com/docs/serve)、[MTP](https://mlx-optiq.com/docs/speculative)、[视觉](https://mlx-optiq.com/docs/vision)。

Q8本地index没有MTP权重，config中的mtp_num_hidden_layers=1不是启用证据。2026-10-01用户授权后已下载Q4独立MTP侧车314300461字节、29个张量，SHA256=e3054bcb1b6fa35f482f6cca7cb3032ba9aa31a3cfb4d1e358d5ebb20b78d0f8；Hub摘要及架构参数已通过，未覆盖Q8配置或主干。记录在 `runs/qwen-q8-mtp-acquisition-20261001/state.json`。需严格runtime shape/加载及实际draft统计通过才能开放ON；现在仍不是已启用。

已定位MLX-VLM0.6.8纯文本APC问题：内部生成的全量inputs_embeds被纳入semantic_extra_hash，Agent新增token后盐变化，exact prefix无法恢复。项目wrapper的 `APC_TEXT_EMBED_HASH_FIX=1` 只忽略已确认内部生成、无媒体、无非平凡mask的Qwen纯文本embedding盐；实际forward embedding不改，外部embedding及媒体哈希不改。该补丁锁定0.6.8，升级后须重审；单元测试通过不代替真实Agent命中证据。当前任务请求边界切换记录见 `request-cache-hash-fix.json`，不得和此前仅打开开关的阶段混为一谈。

## 必须验证后才放行

模型路径/revision及权重摘要正确；有效采样与无思考预算；真实输入后的剩余输出窗口；同前缀第二请求有实际cached_tokens且答案正确；还须在真实Agent工具往返后证明前缀恢复，不能用重复同一提示词代替；多轮工具调用ID与返回绑定；思考历史保留；图片含实际像素；视频保留帧序与时间；终态和实际token存在。MTP ON还要证明实际draft attempts>0、记录acceptance并通过OFF/ON答案检查。

不能只看health/cache_enabled/config flag。缺能力时保持pending或blocked，不偷偷换模型、降成文本版或用视频截图冒充原生视频。

Bonsai后续新队列已直接读取统一profile，默认且强制开启APC，覆盖继承的旧采样，清除遗留thinking budget，保存profile摘要和完整快照，启动后先验证真实缓存命中。现有运行进程不热换Python代码，当前队列由请求边界watcher管理新服务；其冷/热阶段分别保留，不重测已跑题。
