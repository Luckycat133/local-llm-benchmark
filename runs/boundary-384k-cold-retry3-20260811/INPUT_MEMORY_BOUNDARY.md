# 1M Context Real-Input Memory Boundary

运行编号：`boundary-384k-cold-retry3-20260811`

## 结论

最大成功实际输入：251,197 tokens；最小失败目标：393,216 tokens。边界分辨率：16,384 tokens。上界失败类型：BenchmarkError。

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
  "low_success_target_tokens": 262144,
  "max_success_actual_tokens": 251197,
  "high_target_tokens": 393216,
  "min_failure_target_tokens": 393216,
  "resolution_tokens": 16384,
  "chars_per_token": 6.866722548197821,
  "trials": [
    {
      "target": 393216,
      "actual": null,
      "status": "failed",
      "error": "Ollama stream ended without a terminal done event"
    }
  ],
  "started_at": "2026-08-11T03:54:55.610722+00:00",
  "upper_failure_kind": "BenchmarkError",
  "model_limit_passed": false,
  "single_target_only": true,
  "completed_at": "2026-08-11T07:06:39.407565+00:00"
}
```
