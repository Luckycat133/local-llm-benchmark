# 原生前端与整卷对照

在仓库根目录使用 Python 3.10+。离线复核只读本地文件，默认不启动模型。命令面向原生 Claude Code 2.1.339 和本地 Splash 的 Messages 证据。客户端版本或响应结构变更后，应先复核一份原始证据，再决定是否兼容新格式。

## 四个 Q4 和两种草稿

固定 Starter、客户端、提示词、采样、上下文和并发。记录每组的权重与草稿 revision、文件摘要、后端可执行文件真实路径和构建版本、Engram 分组、图片能力及实际启动参数。服务别名可以完全相同，不能证明同一权重。先用一个可回传图片的实际工具请求确认图片链路。文本专用后端收到截图后可能返回 400，程序生成结果和终态须分别复核。

以下命令只预览。运行前按每组先后切换已核实的本地后端，清理当前评测自己启动的上一组实例。通过 PATH 选中固定的原版客户端，避免调用其他路由。实际运行单组时移除该次调用末尾的 `--plan`，禁用单独的测速任务。不要在后端未切换时批量运行五组。

```sh
export PATH="${CLAUDE_BIN_DIR:?指定原版客户端所在目录}:$PATH"
which claude
export MODEL=local/qwen4-mlx-q4-fixed
export URL=http://127.0.0.1:11571
export SERIES=local-01
frontend_plan() {
  python3 scripts/benchmark/native_frontend_eval.py \
    --run-id "$SERIES-$1" --base-url "$URL" --model "$MODEL" \
    --projects 01-threejs-ocean 04-one-take-worlds --full-context-output --claude-bin-dir "$CLAUDE_BIN_DIR" --plan
}
frontend_plan unsloth-radix
frontend_plan oq4e-radix
frontend_plan done-radix
frontend_plan standard-radix
# 经独立交互验收选出目标后，复用该目标原来的 Radix 记录，只新增 Inco
frontend_plan unsloth-inco
```

复用前核对原 run-id、原始终态及摘要、主权重和题目哈希，配置不同就单列。以上两题为量化对照，七题展示另算。每次生成后独立检查桌面、手机、交互和控制台。客户端报错时保留原始请求与可运行成品，查明原因再决定是否只处理尾部。工具返回 200 或构建成功都不能代替验收。

```sh
project=01-threejs-ocean
python3 -m scripts.benchmark.native_campaign case "runs/$SERIES-unsloth-radix/cases/$project" \
  --prompt "frontend-comparison/$project/prompt.txt"
# 续改题需同时提供上一轮原始目录和独立保存的本轮题面
python3 -m scripts.benchmark.native_campaign case runs/second/cases/example \
  --prior runs/first/cases/example --prompt data/followup.txt
```

`case` 核对项目终态、客户端退出、session ID、命令行题面、实际首请求、原生 system 快照、转发前后正文、完整上下文策略、响应流终态及计数器。续改要求保留 `lineage.json` 和 `resumed.json` 内的 `sid`。核对历史首条用户消息与本次最后一条用户消息，避免把旧题当作新指令。手动复核工作区是否干净、工具真正执行了什么、交付能否使用。异常退出或证据缺失时命令以非零退出，保留原始文件。

## 整卷四档

每档使用同一份 UTF-8 完整题面，答案另存并留在考场之外。只让经批准的本地后端运行，先核实进程身份、模型路径、权重和草稿摘要、并发和排他锁。每档使用全新冷实例，关闭持久缓存，依次配置服务端 `--reasoning-effort none / low / high / xhigh`。不要设置额外思考预算、输出上限或任务时限。

```sh
effort=none
paper=data/exam/paper.txt
output="runs/$SERIES-paper-$effort"
python3 -m scripts.benchmark.native_campaign paper --prompt "$paper" --effort "$effort" \
  --claude-bin-dir "$CLAUDE_BIN_DIR" --base-url "$URL" --model "$MODEL" \
  --server-pid "${SERVER_PID:?填写实际本地推理进程 PID}" --output "$output"
# 以上只打印计划，明确执行单档时追加 --execute
python3 -m scripts.benchmark.native_campaign review-paper "$output" --prompt "$paper" --effort "$effort"
```

执行入口只连接 `http://127.0.0.1:端口`，使用全新空目录、独立 HOME、无工具和 MCP 的原生客户端。该隔离不等于操作系统虚拟机。新目录独占创建，已存在时先复核，不重复派发。每档一个 session、一次生成，核对实际服务端档位、冷缓存及思考用量。客户端显示 high 时服务端也可能实际关闭思考。关闭思考仍可输出大量正文。不同档位的 `prompt_sha256` 必须相同。记录 `answer.txt`、`receipt.json` 和原始链路，原始文件只保存在本机。

若题面要求显式提交 `FINAL_ANSWERS [12,0,null]`，可在复核时追加 `--answer-key data/exam/key.json`，答案键格式为 `{"1":12,"2":0,"3":8}`。重复或格式含混的答卷交人工复核。证明题逐题检查论证，不能用最终数字判定。

## 指标与本次发现

- 仅计入 `/v1/messages`。前缀缓存单列。Prefill 和 Decode 各取原生计数器增量之和除以对应阶段总秒数。逐条保留 TTFT、请求时长、usage 与原生计数，`counter_mismatches` 标出差异。出现差异应查看服务端并发、重算与请求重试后再比较。
- 以客户端第一条成功结果的 `written_at` 区分后续通知。后室续改的 866 条生成中 793 条发生在首次交卷前，另 73 条为交卷后系统通知。第 3 条 usage 未缓存输入为 116，原生预填充为 2921，不能用两者交叉计算。首次交卷耗时约 42 分 17 秒，全会话约 46 分 27 秒。保留两套统计，勿重复累加。
- 整机能耗按 macmon 原始 `dc_in_power` 对各有效运行区间积分，排除中断空档。覆盖不足 95% 时只给可观测部分 `observed_wh`，缺采样不能按零处理。全程能耗包含工具与通知，不能归到第一份答卷。早期整卷未采功耗时 `full_interval` 为 null。
- 单次异常长思考可能抬高整体速度。保留原序列，点名异常请求并另列排除后的敏感性结果。速度、端到端耗时、能耗和完成度分别讨论。

离线验证可运行 `python3 -m unittest discover -s tests -p test_native_campaign.py -v`。公开包只放脱敏统计，不带工作区、原始会话和凭据。

## 生成可公开的逐请求 CSV

在含私有原始证据的仓库根目录执行以下命令。目标文件必须不存在。

```sh
python3 -m scripts.benchmark.native_campaign.export_requests --output 量化与游戏逐请求.csv
```

根据 `量化草稿与整卷复核.json` 的 source 或 run_id 合并 10 组前端和两轮后室。每个 run_id 和 project 的 ordinal 由 1 起算，跳过 4 条计数请求。1758 条记录中，1725 条 confirmed 为 1，另 33 条保留缺失字段与异常终态。空白表示无数据，勿当成 0。HTTP 200 也可能缺少终态。报告总数按每组 confirmed 为 1 的记录计算，包括首次交卷后的 75 条系统通知，其中后室续改 73 条、Unsloth Radix 火车 1 条、普通 Q4 Radix 海洋 1 条。仅统计首次交卷前请求时再筛选 post_result_notification 为 0。

导出时逐组核对四项 usage 合计与两个阶段的总计数除以总时长。CSV 中秒数是单次请求时长，不能相加代替 Agent 墙钟时长。能耗按整段运行区间统计，无法从 CSV 复算。表格不含机器路径、绝对时刻、会话与请求标识、消息正文或报错内容。
