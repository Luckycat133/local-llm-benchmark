# DeepSeek V4 Flash 评测数据与复现

这是一份可公开分享的精简资料包，整理自 Mac Studio M2 Ultra 192GB 上的本地评测。它包含可直接引用的数据表、图表、五道 Coding Agent 题、自动化脚本和下载部署教程。

## 先看结论

- **Preview Q8 上下文性能**：实测到 255,873 prompt tokens 时仍完成请求，Decode 从短上下文约 19–21 tok/s 降到 13.41 tok/s，Swap 峰值约 11.70 GiB。
- **Preview Q8 输入边界**：355,325 个实际 prompt tokens 成功；393,216 目标档请求未正常结束。365K（373,760）是后来采用的工程配置值，不是精确测得的极限。
- **五道 Coding Agent A/B**：Preview 与 0731 都是 5/5；0731 合计用时 1,034.96 秒，比 Preview 的 1,485.27 秒少 30.3%。
- **三个一句话前端项目**：保留 Preview、云端 Flash、0731 三组耗时、token、功能和视觉评分；部分 0731 运行只有成品与部分运行遥测，表中单独标记。
- **DSpark**：本机 Q8 全 Metal 配置触发 OOM；将 drafter 的 3 层 MoE 放到 CPU 后可运行，但 Decode 平均只提升约 2.7%，不建议在这台机器上默认启用。

## 目录

```text
DeepSeek-V4-Flash-评测数据与复现/
├── README.md
├── MANIFEST.tsv
├── docs/
│   ├── 下载与部署教程.md
│   ├── 评测说明.md
│   ├── 测试环境.md
│   └── 隐私与内容清单.md
├── data/
│   ├── context_preview_q8.csv
│   ├── input_boundary_preview_q8.csv
│   ├── coding_agent_ab.csv
│   ├── frontend_three_way.csv
│   ├── cost_energy.csv
│   ├── dspark_0731_q8.csv
│   └── source_map.csv
├── charts/
└── reproduce/
    ├── README.md
    ├── requirements.txt
    ├── configs/
    ├── fixtures/
    └── scripts/
```

## 数据状态怎么读

- `terminal_success`：请求收到正常终止结果。
- `terminal_failure`：请求已失败或流没有正常结束。
- `independently_scored`：成品由固定测试独立评分通过。
- `artifact_only`：有可查看成品，但缺少完整端到端运行记录。
- `partial_telemetry`：只保留到部分运行指标，不能与完整记录完全等价比较。

## 快速复现

下载和导入模型见 [docs/下载与部署教程.md](docs/下载与部署教程.md)。准备好 Ollama 后：

```bash
cd reproduce
python3 scripts/benchmark/benchmark.py plan
python3 scripts/benchmark/benchmark.py run --phase context --run-id my-context-run
```

完整命令、依赖和 Agent 题复现方式见 [reproduce/README.md](reproduce/README.md)。脚本默认模型名为 `deepseek-v4-flash:q8`，如本地名称不同，请先改 `reproduce/configs/benchmark_config.json`。

速度对比前请先核对 [docs/测试环境.md](docs/测试环境.md)。同一模型在不同量化、运行时和内存余量下会得到明显不同的结果。

## 公开与隐私

资料包不含 API Key、用户名、主机名、绝对用户路径、会话记录、原始录屏、模型权重、下载缓存和原始系统日志。详细清单见 [docs/隐私与内容清单.md](docs/隐私与内容清单.md)。
