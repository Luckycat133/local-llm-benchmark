# 配置说明

- `benchmark_config.json`：DeepSeek V4 Flash 主配置。
- `cases.json`：共用题目和评测 case 定义。
- `qwen38_mtp_q8.json`：Qwen3.8-27B Q8 MTP 主矩阵。
- `qwen38_mtp_q8_256k.json`：Qwen 原生 256K 补测。
- `qwen38_mtp_q8_yarn.json`：Qwen YaRN 扩展矩阵。
- `profiles/`：较短的运行档案。
- `archive/`：历史阶段配置，只用于复现对应 run。

正式运行后不要原地改配置。需要变更时复制成新的配置文件，并让新 run 保存配置快照和哈希。

