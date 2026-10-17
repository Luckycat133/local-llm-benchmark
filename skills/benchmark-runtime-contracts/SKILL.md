---
name: benchmark-runtime-contracts
description: 验证本地评测中真实HTTP工具调用、流式终态、图片与视频输入和缓存身份，排查配置正确但Agent或多模态实际失败的问题。用于新runtime准入或协议回归，不代替吞吐评测。
---

# Runtime 到评测器的合同

从 `AGENTS.md`、`configs/agent_model_profiles.json` 和本次 run 的配置定位准确模型/端点/解析器；不要从显示别名推断实际权重。按已授权维度做最小验证，不自动启动矩阵或恢复暂停任务。

## 先分清配置、传输和效果

`scripts/benchmark/agent_profile_check.py` 的无URL检查/`--plan`只检查配置和生成计划，不加载模型；检查当前参数后再用。`--base-url`会访问真实 `/health` 和 `/v1/cache/stats`，包含网络副作用。输出中的 `runtime_verified: false` / `launch_allowed: false` 不是可忽略模板；presence、health或计划成功都不证明工具和模型效果已通过。报告不复制私人模型绝对路径或认证值。

顺着一次请求定位：模型配置→实际server入口→HTTP请求→SSE/JSON响应→工具解析器→执行回执→后续请求→独立评分。只读代码、模拟HTTP合同和真实模型端到端分别归档。

## 工具调用和流式终态

用无外部写入的确定性工具做小探针，保存脱敏原始请求/流、实际工具名/参数、调用ID、执行回执和续接响应。检查增量参数能否正确拼接、并行索引/ID不混淆、JSON schema匹配、工具结果关联原ID。文本里出现工具名称或模型宣称“已执行”不构成调用。

区分 `stop`、`tool_calls`、长度截断、客户端断线和服务端异常；停止原因必须结合解析器语义和完整响应判定。空答案、缺终态和中断不能补成成功。断线后先查原请求结果，避免用重试掩盖首个失败。不要为通过测试修改固定题、人工补模型答案或切换供应商。

代码定位：`tests/test_q8_optiq_http_contract.py`检查适配层，`tests/test_agent_stream_stop.py`检查流式收尾，`tests/test_agent_model_profiles.py`检查profile；先阅读相关测试所用mock/环境，再选择离线执行。它们通过不证明当前进程使用了相同代码。

## 图片、视频与缓存

保持输入图片文件hash、分辨率、编码方式、提示词和真实usage；相同文字换图、同图续问分别验证，防止缓存key只包含文本。优先复用已有小样本与评分器，不在正式评测中临时改题。

`scripts/benchmark/quantization_multimodal_eval.py`使用 `image_url`；视频路径是24帧、3fps的带时间戳图片序列，并记录 `video_as_timestamped_frames`。这证明采样帧任务的传输与结果，不能称原生视频接口通过。`native_video_gate`必须由对应接口证据决定。`--prepare-only`仍会创建run目录和准备文件，不是纯只读命令；执行前读入口副作用，普通文档任务不调用。

当输入图变化时，核对媒体身份是否进入有效cache key及真实命中/续写行为；`APC_ENABLED=1`或cache统计增长不足以证明取回了正确图片。相关离线测试是 `tests/test_image_runtime_gate.py`、`tests/test_image_apc_hash_fix.py`和 `tests/test_quantization_multimodal_preflight.py`。速度异常再转 `skills/mlx-cache-diagnostics/`，不把协议正确与速度恢复混成同一结论。

## 决定是否可进入正式矩阵

按本次请求的维度记录：配置有效、模型身份、文本HTTP、工具往返、流式终态、图像变更、帧序列、原生视频、缓存续写，各项附实际证据或未运行/不支持。维度不在用户范围内不额外设门。只有所需真实合同通过后才按原矩阵推进；独立评分仍决定任务质量，HTTP200不决定评分。
