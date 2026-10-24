# 1M Context Real-Input Memory Boundary

运行编号：`boundary-unlimited-aggregation-dry-20260810`

## 结论

这是 DRY-RUN，只验证状态和报告流程，没有调用模型。正式运行的第一个目标将是 1,040,384 tokens。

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
  "dry_run": true,
  "fixed_num_ctx": 1048576,
  "num_predict": -1,
  "source_run": "formal-20260809",
  "source_model_digest": "3b69ec0648ca61f115e1f35fc7631e99d15f5f9acccbc0e9851ab805999ba548",
  "known_success_target_tokens": 262144,
  "known_success_actual_tokens": 251197,
  "low_success_target_tokens": 1040384,
  "max_success_actual_tokens": 1040384,
  "high_target_tokens": 1040384,
  "min_failure_target_tokens": null,
  "resolution_tokens": 16384,
  "chars_per_token": 6.866722548197821,
  "trials": [
    {
      "target": 1040384,
      "actual": 1040384,
      "input_status": "success",
      "generation_status": "success",
      "actual_output_tokens": null
    }
  ],
  "started_at": "2026-08-10T00:43:24.024348+00:00",
  "model_limit_passed": true,
  "unlimited_generation_status": "success",
  "actual_output_tokens": null,
  "done_reason": null,
  "completed_at": "2026-08-10T00:43:24.043239+00:00"
}
```
