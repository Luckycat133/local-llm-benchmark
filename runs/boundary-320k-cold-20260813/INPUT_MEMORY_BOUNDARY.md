# 1M Context Real-Input Memory Boundary

运行编号：`boundary-320k-cold-20260813`

## 结论

接近 1M 的目标输入成功，实际处理 323,231 tokens。并已进入不限 token 的持续输出阶段。在模型支持的 1M 上下文范围内没有观察到输入阶段 OOM；当前边界是模型上下文上限，而不是本机内存失败。

## 方法

- 固定 `num_ctx=1048576`。
- 每档使用 `num_predict=-1`，不人为限制输出长度。
- 第一条输出证明输入已处理；随后继续记录解码速度、内存与输出完整性。
- 每档冷启动，不复用跨请求 prompt cache。
- 先测试接近 1M；失败后从已验证的 256K 下界二分。
- Ollama 返回的 `prompt_eval_count` 是实际输入长度。
- 首 token 前 OOM、runner 退出、API 断开或持续 critical 算输入失败。
- 首 token 后失败单独记为生成阶段失败，不冒充输入 OOM。

## 边界数据

```json
{
  "schema_version": 1,
  "dry_run": false,
  "fixed_num_ctx": 1048576,
  "num_predict": -1,
  "source_run": "formal-20260809",
  "source_model_digest": "3b69ec0648ca61f115e1f35fc7631e99d15f5f9acccbc0e9851ab805999ba548",
  "known_success_target_tokens": 262144,
  "known_success_actual_tokens": 251197,
  "low_success_target_tokens": 327680,
  "max_success_actual_tokens": 323231,
  "high_target_tokens": 327680,
  "min_failure_target_tokens": null,
  "resolution_tokens": 16384,
  "chars_per_token": 6.866722548197821,
  "trials": [
    {
      "target": 327680,
      "actual": 323231,
      "input_status": "success",
      "generation_status": "success",
      "actual_output_tokens": 376
    }
  ],
  "started_at": "2026-08-13T05:43:45.190700+00:00",
  "model_limit_passed": true,
  "unlimited_generation_status": "success",
  "actual_output_tokens": 376,
  "done_reason": "stop",
  "completed_at": "2026-08-13T08:25:24.688745+00:00"
}
```
