# 缓存续接降速：已定位可复现的运行时缺陷

正式评测及自动化保持暂停。本诊断未加载任何模型权重，只在已安装 MLX-VLM 的真实 KVCache / BatchKVCache 上执行 16 次追加。

## 源码因果链

批准Bonsai包的`runtime/vision_artifact.py`实际从`mlx_vlm.models.qwen3_5`导入Model/ModelConfig并构建模型（约28–31行），确认以下分析针对真实加载类，不是同名图像生成Bonsai模块。

`generate/ar.py` 的 PromptProcessingBatch 对单个冷请求使用普通 `make_prompt_cache(model)`；exact APC 恢复则使用 `make_warm_batch_exact_cache_multi`，将 KVCache 合并为 BatchKVCache。

`models/qwen3_5/language.py` 的 Qwen3_5Model.__call__ 单行快捷路径（约1868–1899）每次调用都会 extract 普通行缓存、递归 forward，然后 `cache[i].__class__.merge([cache_entry])`。

`models/cache.py` 的 BatchKVCache.merge（约1052）只分配实际长度 max_length，重新复制 keys/values，不保留 KVCache.update_and_fetch 预留的256容量。下一次调用又extract实际长度，所以每token都会扩容并重新合并整段KV。首个冷请求不经过该分支，能持续复用容量。

## 最小实测

形状 [1,4,length,256]，BF16，仅一层，16步，两组均每步eval并clear_cache。运行时后台条件相同，单次诊断，不是模型速度成绩。

| 前缀 | 普通KV每步 | extract/merge每步 | 相对开销 |
|---|---:|---:|---:|
| 8192 | 1.401ms | 11.231ms | 8.02倍 |
| 76000 | 4.041ms | 47.474ms | 11.75倍 |

两条路径原前缀、新追加keys及values均逐元素通过检查，offset均正确。普通76K容量16步持续76256；异常路径每步容量76001→76016，直接证实预留被丢弃。原始结果见results.json。

这与正式run的冷末段17token/s、缓存续接约4token/s，以及现场copy/concatenate/MetalAllocator采样一致。诊断证实存在具有显著开销的缺陷，但单层耗时不能直接乘16层预测端到端提速，也不证明它解释全部Swap或全部降速。

## 修复边界

针对单请求、无padding的缓存续接，保持普通KV类型或无复制同步回批缓存，保留容量；不能关闭APC、改KV精度、缩上下文或限制思考替代修复。先做容量/前缀/追加数值回归，再独立真实模型续接短验证。正式Agent仍须用户重新授权，不自动恢复。
