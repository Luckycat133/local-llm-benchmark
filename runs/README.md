# 主评测运行目录

这里保留上下文、输入边界、吞吐、缓存、推理、Coding Agent 和稳定性测试的原始运行。

- `formal-*`：早期完整主流程。
- `boundary-*` / `input-boundary-*` / `direct-*`：内存与真实输入边界。
- `medium-*` / `evening-*`：中档正式测试及续跑。
- `coding-agent-*`：真实 Coding Agent 任务。
- `warm-prefix-*` / `cache-*`：前缀缓存与 TTFT。
- 名称含 `dry` 或 `smoke`：脚本验证，不应作为正式硬件结论。

每个运行的 launcher、resume 和 pause-watcher 日志已收回对应运行目录，避免 `runs/` 根目录散落日志。
