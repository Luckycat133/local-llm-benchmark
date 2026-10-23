# 精简 Agent 准备检查

2026-10-02。这里只记录非模型准备检查，不代表真实 Agent 或质量题已经通过。

## 三道困难网页题

复用原有固定 Starter、TASK.md 和 rubric：机械生命博物馆、水滴之城、梦境星球。三题覆盖复杂场景、用户交互、状态演化和响应式展示，不再恢复八题大矩阵。

已完成三次 `run_project.zsh --dry-run --backend bonsai`：工具、Claude Code 可执行路径、Starter 和 rubric 存在，端口分别为 4177、4179、4180；未加载模型。

新入口 `scripts/benchmark/quantization_agent_queue.py` 支持模型/任务选择、日间准入、题间暂停恢复，使用默认 Metal、Prefill256、官方思考采样、无思考预算和实际剩余输出。它先在当前实际服务中执行工具调用、工具结果绑定、多轮延续和真实缓存恢复，再允许网页 Agent 开始；不复用与当前设置不同的旧 sanity。

```bash
.venv/bin/python scripts/benchmark/quantization_agent_queue.py --run-id compact-agent-preflight --models bonsai q2 q4 q8 --tasks 05-mechanical-life-museum 07-droplet-city 08-dreaming-planet --dry-run
.venv/bin/python scripts/benchmark/quantization_agent_queue.py --run-id bonsai-agent-current-sanity-<时间> --models bonsai --tasks 05-mechanical-life-museum --sanity-only
.venv/bin/python scripts/benchmark/quantization_agent_queue.py --run-id bonsai-agent-museum-<时间> --models bonsai --tasks 05-mechanical-life-museum
```

后三个 task 参数可独立改为 `07-droplet-city` 或 `08-dreaming-planet`；相同设置的干净题间 schedule pause 使用原 run-id 加 `--resume`。上面只有 dry-run 已执行，两个真实命令未执行。

Q4/Q8 默认为 `--mtp-policy verified-on`，必须提供包含当前模型、passed 和实际接受 draft 的 MTP gate；未验证不得悄悄退回 OFF。主代理明确选择并通知用户后才可显式 `--mtp-policy off`。Q8现有profile未提供有效MTP server命令，入口会拒绝该ON组合；需主代理接入当前已验收的MTP入口，不伪报就绪。

## 接入与验收缺口

- 旧 Bonsai provider 把 upstream model 路径硬编码为 Bonsai，不能通过环境变量冒充其他模型。新入口自己拥有独立 relay（8001）和显式模型 adapter（11436），再用 crouter 的已有 `ollama qwen3.8-27b` MLX 路由连接。每个真实 HTTP 请求必须匹配实际批准模型路径，记录请求及原始响应；不会改变用户 crouter 配置。
- 原 `run_project` 的 qwen 分支仍检查历史 Ollama/GGUF；因此新入口复用其隔离 Starter、crouter 客户端调用流程及三个固定工具脚本，不直接使用错误的历史模型分支。
- 原 `bonsai_frontend_queue` 要求旧 image sanity 与强绑定哈希/Metal参数；旧门禁为1op/1MB，不能拿来宣称默认Metal已通过。原入口还会在 Ollama 未运行时失败。
- 新入口把 Agent 终态、实际usage、工具调用、产物改动与独立构建分开核验。独立 build/source rubric 后仍须交互测试与视觉检查；缺少时明确 `artifact_generated_pending_interaction_visual`，不把构建退出0叫任务成功。
- 独立截图、用户交互和视觉评分还需题后实现/执行，当前代码没有自动证明这些项。正式展示前必须补齐，不把缺失的截图判定为模型能力失败。

## 最多两道非网页题

优先复用既有夹具，不重复新建：

| 题目 | 现有目录 | 考验点 | 当前基线 |
|---|---|---|---|
| 跨文件 feature flag 修复 | `fixtures/agent_tasks/cross_file_flow` | 配置解析→模型→服务根因定位；不能在服务层特判 | 2个测试均按预期失败 |
| 发票税额跨文件改造 | `fixtures/agent_tasks/large_repo_change` | 新字段、整数舍入、API契约、旧调用兼容；runner额外约820KB无关参考树 | 1个旧兼容测试通过、2个新功能测试按预期失败 |

夹具失败是题目的预期初始状态，不是本次评测失败。两题的 `TASK.md` 为唯一要求来源，Agent工作区复制到新run后运行，禁止人工替模型修答案。

现有 `agent_tasks.py prepare/run/score` 默认不设 Agent 超时；其旧 `score_task` 只在可编辑工作区跑测试，尚不能单独抵御Agent篡改测试。新独立入口 `scripts/benchmark/quantization_engineering_agent.py` 已准备：固定测试复制到工作区之外的 `fixed-scorer/tests`，对外部测试及工作区测试做前后哈希校验，任何改动均不计成功；通过独立 Python `-I` 子进程从外部 tests 评分。同时要求实际上游请求model一致、原始SSE终态/usage、Claude Code终态、工具调用和真实代码diff。

```bash
# 默认仅输出准备配置，不加载模型。
.venv/bin/python scripts/benchmark/quantization_engineering_agent.py --run-id engineering-plan --models bonsai q2 q4 q8
# 未来按MTP→网页→多模态→工程题顺序推进时，显式加execute；当前未执行。
.venv/bin/python scripts/benchmark/quantization_engineering_agent.py --run-id engineering-bonsai-<时间> --models bonsai --tasks cross_file_flow large_repo_change --execute
```

工程入口与网页入口共用独占锁、owned relay/adapter、当前配置sanity、默认Metal和无预算，09–21点、初始90分钟保守准入、题间暂停恢复，不设Agent请求超时。非网页正式任务本次未自动加入队列。

## 已完成的无模型验证

`test_agent_model_profiles` 与 `test_frontend_lock` 共16个测试通过；三道网页dry-run通过；新入口四模型dry-run及Python编译通过。新增 `test_quantization_agent_queue` 三个contract测试通过：真正执行现有crouter的provider PRE_START和launcher，但curl及Claude客户端被无模型mock替代，确认复用队列拥有的11436 adapter、不启动第二代理、最终客户端 `ANTHROPIC_BASE_URL=http://127.0.0.1:11436`。这不是模型接入sanity。实际缓存恢复、模型路由、Agent完成、交互/视觉质量尚未执行验收。

最小 `--sanity-only` 准入保守预估20分钟；正式网页题仍保留初始90分钟且依据已完成题长加倍估时的日间窗口检查，不以请求超时截断。
