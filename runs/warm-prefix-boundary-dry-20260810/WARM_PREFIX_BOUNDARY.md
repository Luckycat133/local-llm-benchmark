# Warm Prefix Practical Boundary

运行编号：`warm-prefix-boundary-dry-20260810`

## 方法

- 固定 `num_ctx=1048576`。
- 先冷处理 256K 共享主前缀，只输出 1 token 作为 cache seed。
- 后续候选使用同一主文档的更长或更短前缀，不卸载模型。
- 正式候选使用 `num_predict=-1`。
- 普通候选结尾问题不同，但问题之前的文档字节完全相同。
- 1M 冷档的用户卡顿记录作为初始失败上界，不冒充 OOM。

## 当前边界

```json
{
  "schema_version": 1,
  "fixed_num_ctx": 1048576,
  "known_cold_success": 262144,
  "known_practical_failure": 1040384,
  "resolution_tokens": 16384,
  "shared_master_seed": 20260810,
  "trials": [
    {
      "target": 638976,
      "status": "success",
      "passed": true,
      "actual_prompt_tokens": null,
      "actual_output_tokens": null,
      "prompt_eval_seconds": null
    },
    {
      "target": 835584,
      "status": "success",
      "passed": true,
      "actual_prompt_tokens": null,
      "actual_output_tokens": null,
      "prompt_eval_seconds": null
    },
    {
      "target": 933888,
      "status": "success",
      "passed": true,
      "actual_prompt_tokens": null,
      "actual_output_tokens": null,
      "prompt_eval_seconds": null
    },
    {
      "target": 983040,
      "status": "success",
      "passed": true,
      "actual_prompt_tokens": null,
      "actual_output_tokens": null,
      "prompt_eval_seconds": null
    },
    {
      "target": 999424,
      "status": "success",
      "passed": true,
      "actual_prompt_tokens": null,
      "actual_output_tokens": null,
      "prompt_eval_seconds": null
    },
    {
      "target": 1015808,
      "status": "success",
      "passed": true,
      "actual_prompt_tokens": null,
      "actual_output_tokens": null,
      "prompt_eval_seconds": null
    },
    {
      "target": 1032192,
      "status": "success",
      "passed": true,
      "actual_prompt_tokens": null,
      "actual_output_tokens": null,
      "prompt_eval_seconds": null
    }
  ],
  "started_at": "2026-08-10T02:52:27.173921+00:00",
  "low_success_target": 1032192,
  "high_failure_target": 1040384,
  "cache_seed_target": 262144,
  "cache_seed_prompt_eval_seconds": null,
  "completed_at": "2026-08-10T02:52:27.317005+00:00"
}
```
