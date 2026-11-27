# Bonsai 缓存后降速现场诊断

观察时间：2026-10-03 11:19，北京时间。当前请求继续运行，本次没有重启服务、修改运行参数或启动第二模型。

## 已确认

- 首个正式请求输入 43,336、输出 32,556 token，末段有效上下文接近 76K；10:43:00–01 的实际生成速度仍为 16.9–17.1 token/s。
- 后续缓存请求生成速度约 4–5 token/s。当前请求输入 78,893，实际 cached_tokens 77,539；缓存确实命中，不能解释为缓存没开。
- 降速发生在缓存续接阶段。仅以长上下文解释四倍降速与首请求末段证据不符。
- 1 秒现场 sample 显示 MLX 工作线程大量处于 concatenate/copy、MetalAllocator 和 ResidencySet 提交路径。进程当时 physical footprint 41.1G，历史峰值 80.8G；这不是实时 MLX active memory，也不能单凭峰值认定泄漏。
- mactop：首请求末段与后续 decode GPU 频率都约 1397 MHz、thermal_state 正常；未观察到热降频。Darkbloom 在两个阶段均使用 GPU，不能仅凭并行运行将降速归因于它。
- 首请求末段 Swap 为 0；续接后增长到约 11 GiB，当前约 11 GiB。此前压力等级 2，没有达到持续 critical safety-stop 条件。
- 精确 queue/server/Claude 进程仍存活且有新 token；Ollama /api/ps 为空。尚无 Agent 终态。

## 源码定位与待验证假设

- MLX-VLM exact APC 恢复会 clone 缓存，再由 warm-batch merge 构造缓存；可能增加长 KV 的同时驻留与复制成本。
- 当前 batch cache eval interval=1，每个生成步求值所有 KV/GDN 状态并 clear_cache；这是防止惰性图累积的候选修复，但长期性能尚未验收。频繁清理可能放大分配开销，现场采样支持调查该路径，不足以单独证明因果。
- 长 KV 分块补丁对 query length<=1 直接走原函数，不直接改写逐 token decode。
- resident_bytes=0 是 APC block-pool 统计，不能用来宣称 exact cache 不占内存。

## 修复验收边界

当前请求不热改。自然结束后，先以新诊断 run 对同一长前缀进行冷/续接对照，记录实时 active/cache/peak memory、缓存对象类型与容量、复制/分配及真实 tokens，隔离 exact restore/merge 与逐步 clear 的影响。不得以关闭缓存、限制思考或减少上下文冒充解决；未有对照证据前，不宣称问题彻底修复。旧正式证据保留。
