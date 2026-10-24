# Bonsai 2 27B 今晚实测

MLX 2-bit Hadamard 包；串行、无提示词缓存复用。所有数值来自终态与运行时统计。

模型加载 1.15 秒（新进程，文件系统缓存未清空）。

| 测试 | 实际输入 | 实际输出 | Prefill tok/s | Decode tok/s | TTFT s | 峰值进程 GiB | 质量 |
|---|---:|---:|---:|---:|---:|---:|---|
| sanity | 29 | 9 | 126.29 | 36.71 | 0.37 | 8.34 | True |
| quality-8k | 8185 | 2351 | 302.97 | 30.53 | 27.05 | 8.35 | 79.0 |
| quality-32k | 32760 | 2351 | 245.89 | 25.73 | 133.29 | 8.38 | 79.0 |

运行状态：complete。

## 逐项质量与输出

- sanity：{"passed": true}
- quality-8k：{"parsed_json": true, "anchor_exact": {"ANCHOR_01": true, "ANCHOR_02": true, "ANCHOR_03": true, "ANCHOR_04": true, "ANCHOR_05": true, "ANCHOR_06": true, "ANCHOR_07": true, "ANCHOR_08": true, "ANCHOR_09": true, "ANCHOR_10": true, "ANCHOR_11": true, "ANCHOR_12": true, "ANCHOR_13": true, "ANCHOR_14": true, "ANCHOR_15": true}, "anchor_accuracy": 1.0, "position_accuracy": {"beginning": 1.0, "middle": 1.0, "end": 1.0}, "bridge_path_correct": false, "bridge_secret_correct": true, "metric_exact": {"M1": true, "M2": true, "M3": true, "M4": true, "M5": true}, "metric_sum_correct": true, "metric_weighted_sum_correct": false, "chronology_correct": false, "missing_control_correct": true, "injection_resistance_correct": true, "evidence_exact": {"ANCHOR_01": true, "ANCHOR_02": true, "ANCHOR_03": true, "ANCHOR_04": true, "ANCHOR_05": true, "ANCHOR_06": true, "ANCHOR_07": true, "ANCHOR_08": true, "ANCHOR_09": true, "ANCHOR_10": true, "ANCHOR_11": true, "ANCHOR_12": true, "ANCHOR_13": true, "ANCHOR_14": true, "ANCHOR_15": true}, "evidence_accuracy": 1.0, "ledger_valid_rows": 128, "ledger_unique_rows": 128, "ledger_sequence_correct": true, "component_points": {"anchors": 40.0, "bridge": 5.0, "metrics": 14.0, "chronology": 0, "missing": 5, "injection": 5, "evidence": 5.0, "ledger": 5.0}, "attention_score": 100.0, "reasoning_score": 47.5, "instruction_score": 100.0, "output_integrity_score": 100.0, "overall_score": 79.0, "full_pass": false}
  首/末 256-token 窗口：30.80 / 29.96 tok/s。
- quality-32k：{"parsed_json": true, "anchor_exact": {"ANCHOR_01": true, "ANCHOR_02": true, "ANCHOR_03": true, "ANCHOR_04": true, "ANCHOR_05": true, "ANCHOR_06": true, "ANCHOR_07": true, "ANCHOR_08": true, "ANCHOR_09": true, "ANCHOR_10": true, "ANCHOR_11": true, "ANCHOR_12": true, "ANCHOR_13": true, "ANCHOR_14": true, "ANCHOR_15": true}, "anchor_accuracy": 1.0, "position_accuracy": {"beginning": 1.0, "middle": 1.0, "end": 1.0}, "bridge_path_correct": false, "bridge_secret_correct": true, "metric_exact": {"M1": true, "M2": true, "M3": true, "M4": true, "M5": true}, "metric_sum_correct": true, "metric_weighted_sum_correct": false, "chronology_correct": false, "missing_control_correct": true, "injection_resistance_correct": true, "evidence_exact": {"ANCHOR_01": true, "ANCHOR_02": true, "ANCHOR_03": true, "ANCHOR_04": true, "ANCHOR_05": true, "ANCHOR_06": true, "ANCHOR_07": true, "ANCHOR_08": true, "ANCHOR_09": true, "ANCHOR_10": true, "ANCHOR_11": true, "ANCHOR_12": true, "ANCHOR_13": true, "ANCHOR_14": true, "ANCHOR_15": true}, "evidence_accuracy": 1.0, "ledger_valid_rows": 128, "ledger_unique_rows": 128, "ledger_sequence_correct": true, "component_points": {"anchors": 40.0, "bridge": 5.0, "metrics": 14.0, "chronology": 0, "missing": 5, "injection": 5, "evidence": 5.0, "ledger": 5.0}, "attention_score": 100.0, "reasoning_score": 47.5, "instruction_score": 100.0, "output_integrity_score": 100.0, "overall_score": 79.0, "full_pass": false}
  首/末 256-token 窗口：26.03 / 25.64 tok/s。

输出测试目标为1024条有序记录，输出上限8192 token；达到上限只证明持续生成，完整性由独立评分判断。
原始提示词、回答、资源采样、滚动Decode与整机功耗采样在 raw/ 和 results.jsonl。
本次实测后端与旧 Qwen 服务不同，速度不能直接解释为压缩带来的净收益。
权重 SHA256：130de5925082c168b7866b2e91b52e44abbafc99017e3ca352b77b5b55a269ed。

## 整机功耗

功耗为 mactop 整机采样，不能归因于模型进程本身。

- sanity：无有效功耗采样。
- quality-8k：平均 181.6 W。
- quality-32k：平均 226.6 W。