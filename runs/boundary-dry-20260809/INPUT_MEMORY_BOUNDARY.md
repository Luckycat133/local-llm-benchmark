# 1M Context Real-Input Memory Boundary

运行编号：`boundary-dry-20260809`

## 结论

接近 1M 的目标输入成功，实际处理 1,040,384 tokens。在模型支持的 1M 上下文范围内没有观察到输入 OOM；当前边界是模型上下文上限，而不是本机内存失败。

## 方法

- 固定 `num_ctx=1048576`。
- 每档仅生成 1 token，排除长输出成本。
- 每档冷启动，不复用跨请求 prompt cache。
- 先测试接近 1M；失败后从已验证的 256K 下界二分。
- Ollama 返回的 `prompt_eval_count` 是实际输入长度。
- OOM、runner 退出、API 断开或持续 critical 均算失败。

## 边界数据

```json
{
  "schema_version": 1,
  "fixed_num_ctx": 1048576,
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
      "status": "success"
    }
  ],
  "started_at": "2026-08-09T10:51:04.074983+00:00",
  "model_limit_passed": true,
  "completed_at": "2026-08-09T10:51:04.095837+00:00"
}
```
