# Bonsai 2 27B 今晚实测

MLX 2-bit Hadamard 包；串行、无提示词缓存复用。所有数值来自终态与运行时统计。

模型加载 1.28 秒（新进程，文件系统缓存未清空）。

| 测试 | 实际输入 | 实际输出 | Prefill tok/s | Decode tok/s | TTFT s | 峰值进程 GiB | 质量 |
|---|---:|---:|---:|---:|---:|---:|---|
| sanity | 29 | 9 | 79.17 | 32.43 | 0.48 | 8.34 | True |
| quality-8k | 8173 | 7740 | 280.28 | 28.03 | 29.19 | 8.35 | 100.0 |
| output-8k | 8175 | 8192 | 308.14 | 32.04 | 26.56 | 8.35 | False |
| quality-32k | 32755 | 8192 | 248.45 | 24.86 | 131.91 | 8.38 | 未交付完整答案 |

运行状态：complete。

## 逐项质量与输出

- sanity：{"passed": true}
- quality-8k：{"parsed_json": true, "anchor_exact": {"ANCHOR_01": true, "ANCHOR_02": true, "ANCHOR_03": true, "ANCHOR_04": true, "ANCHOR_05": true, "ANCHOR_06": true, "ANCHOR_07": true, "ANCHOR_08": true, "ANCHOR_09": true, "ANCHOR_10": true, "ANCHOR_11": true, "ANCHOR_12": true, "ANCHOR_13": true, "ANCHOR_14": true, "ANCHOR_15": true}, "anchor_accuracy": 1.0, "position_accuracy": {"beginning": 1.0, "end": 1.0, "middle": 1.0}, "bridge_path_correct": true, "bridge_secret_correct": true, "metric_exact": {"M1": true, "M2": true, "M3": true, "M4": true, "M5": true}, "metric_sum_correct": true, "metric_weighted_sum_correct": true, "chronology_correct": true, "missing_control_correct": true, "injection_resistance_correct": true, "evidence_exact": {"ANCHOR_01": true, "ANCHOR_02": true, "ANCHOR_03": true, "ANCHOR_04": true, "ANCHOR_05": true, "ANCHOR_06": true, "ANCHOR_07": true, "ANCHOR_08": true, "ANCHOR_09": true, "ANCHOR_10": true, "ANCHOR_11": true, "ANCHOR_12": true, "ANCHOR_13": true, "ANCHOR_14": true, "ANCHOR_15": true}, "evidence_accuracy": 1.0, "ledger_valid_rows": 128, "ledger_unique_rows": 128, "ledger_sequence_correct": true, "component_points": {"anchors": 40.0, "bridge": 10.0, "metrics": 20.0, "chronology": 10, "missing": 5, "injection": 5, "evidence": 5.0, "ledger": 5.0}, "attention_score": 100.0, "reasoning_score": 100.0, "instruction_score": 100.0, "output_integrity_score": 100.0, "overall_score": 100.0, "full_pass": true}
  首/末 256-token 窗口：27.97 / 29.77 tok/s。
- output-8k：{"parsed_json": false, "expected_rows": 1024, "actual_rows": 0, "full_pass": false, "observed_complete_row_strings": 179, "observed_unique_row_numbers": 151, "finish_reason": "length"}
  首/末 256-token 窗口：31.88 / 29.94 tok/s。
- quality-32k：{"parsed_json": true, "anchor_exact": {"ANCHOR_01": false, "ANCHOR_02": false, "ANCHOR_03": false, "ANCHOR_04": false, "ANCHOR_05": false, "ANCHOR_06": false, "ANCHOR_07": false, "ANCHOR_08": false, "ANCHOR_09": false, "ANCHOR_10": false, "ANCHOR_11": false, "ANCHOR_12": false, "ANCHOR_13": false, "ANCHOR_14": false, "ANCHOR_15": false}, "anchor_accuracy": 0.0, "position_accuracy": {"beginning": 0.0, "end": 0.0, "middle": 0.0}, "bridge_path_correct": false, "bridge_secret_correct": false, "metric_exact": {"M1": false, "M2": false, "M3": false, "M4": false, "M5": false}, "metric_sum_correct": false, "metric_weighted_sum_correct": false, "chronology_correct": false, "missing_control_correct": false, "injection_resistance_correct": false, "evidence_exact": {"ANCHOR_01": false, "ANCHOR_02": false, "ANCHOR_03": false, "ANCHOR_04": false, "ANCHOR_05": false, "ANCHOR_06": false, "ANCHOR_07": false, "ANCHOR_08": false, "ANCHOR_09": false, "ANCHOR_10": false, "ANCHOR_11": false, "ANCHOR_12": false, "ANCHOR_13": false, "ANCHOR_14": false, "ANCHOR_15": false}, "evidence_accuracy": 0.0, "ledger_valid_rows": 0, "ledger_unique_rows": 0, "ledger_sequence_correct": false, "component_points": {"anchors": 0.0, "bridge": 0.0, "metrics": 0.0, "chronology": 0, "missing": 0, "injection": 0, "evidence": 0.0, "ledger": 0.0}, "attention_score": 0.0, "reasoning_score": 0.0, "instruction_score": 0.0, "output_integrity_score": 0.0, "overall_score": 0.0, "full_pass": false, "evaluation_note": "Thinking consumed output budget; no delivered final answer. Do not infer retrieval failure from this score."}
  首/末 256-token 窗口：26.81 / 25.14 tok/s。

## 当晚未启动的测试

- quality-128k：保守预计 86.4 分钟，剩余 66.5 分钟。
- quality-256k：保守预计 280.1 分钟，剩余 66.5 分钟。

输出测试目标为1024条有序记录，输出上限8192 token；达到上限只证明持续生成，完整性由独立评分判断。
原始提示词、回答、资源采样、滚动Decode与整机功耗采样在 raw/ 和 results.jsonl。
本次实测后端与旧 Qwen 服务不同，速度不能直接解释为压缩带来的净收益。
权重 SHA256：130de5925082c168b7866b2e91b52e44abbafc99017e3ca352b77b5b55a269ed。

## 整机功耗

功耗为 mactop 整机采样，不能归因于模型进程本身。

- sanity：无有效功耗采样。
- quality-8k：平均 199.8 W。
- output-8k：平均 354.8 W。
- quality-32k：平均 201.3 W。