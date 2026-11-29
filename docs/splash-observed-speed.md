# Splash 日常请求性能采集

采集入口是 `scripts/benchmark/collect_agent_speed.py --runtime splash`。它观察 crouter 管理的本机 Splash 服务，使用 Local LLM Bench 的逐请求字段和证据要求，保留模型官方推理参数。原有 MLX 日志采集方式继续使用默认入口。

采集器只读取本机实例状态和指标日志，不发生成请求，也不负责加载、重启或停止模型。它可以随正常 crouter 请求记录数据；固定输入长度、同题重复、冷／热前缀配对等正式测速仍由已有 benchmark runner 执行。

## 数据来源与身份

每个服务实例独立记录模型身份、实际上下文、运行时及硬件信息、配置快照和可用的权重来源指纹。请求使用服务实例 ID 与引擎请求 ID 关联，不能只按日志顺序匹配：不同请求可能交错，服务重启后请求 ID 也可能复用。

源日志保持原样。输出只保留指标和可追溯的来源位置，不复制提示词、回答正文、工具参数、API key、用户名或个人配置。新增 run 使用新 ID；恢复时明确指定原 ID 和 `--resume`，不能覆盖已有原始事件。

## 采集与控制

从仓库根目录运行。先查看当前版本支持的参数：

```sh
python3 scripts/benchmark/collect_agent_speed.py --help
```

持续观察示例：

```sh
RUN_ID="splash-observed-$(date +%Y%m%d-%H%M%S)"
BENCH_RUN_ROOT="$PWD/runs"
SPLASH_STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/crouter/splash"

python3 scripts/benchmark/collect_agent_speed.py \
  --runtime splash \
  --run-id "$RUN_ID" \
  --run-root "$BENCH_RUN_ROOT" \
  --output "$BENCH_RUN_ROOT/$RUN_ID/speed-data" \
  --splash-state-dir "$SPLASH_STATE_DIR" \
  --watch --interval 2
```

默认仅采集可直接读取的资源信息。需要实际功率和摄氏温度时，可在采集命令中显式加入 `--mactop-bin "$MACTOP_BIN"`，其中 `MACTOP_BIN` 指向已安装的 mactop 可执行文件。采集器为它创建临时 HOME，不调用 sudo，也不修改用户配置；只保留允许的数值字段。工具不可用或样本过期时，这些字段留空并记录原因。功率是整机 SoC 指标，不能归因于单个模型，也没有自动换算为每请求能耗。

恢复同一次观察时，保留原来的变量和配置，在独占锁释放后运行：

```sh
python3 scripts/benchmark/collect_agent_speed.py \
  --runtime splash \
  --run-id "$RUN_ID" \
  --run-root "$BENCH_RUN_ROOT" \
  --output "$BENCH_RUN_ROOT/$RUN_ID/speed-data" \
  --splash-state-dir "$SPLASH_STATE_DIR" \
  --watch --interval 2 --resume
```

如果之前启用了 mactop，恢复时也加入相同的 `--mactop-bin "$MACTOP_BIN"`。恢复不会把观察器停机期间的空档拼成连续速度窗口。

在另一个终端停止该 run 的观察器：

```sh
python3 scripts/benchmark/collect_agent_speed.py \
  --runtime splash \
  --run-id "$RUN_ID" \
  --run-root "$BENCH_RUN_ROOT" \
  --stop
```

`--stop` 核实记录中的 PID、进程启动时间和完整采集命令后才发送终止信号；只停止这个观察器及它自己启动的 mactop，不触碰模型服务或其他采集进程。在前台按 Ctrl-C 也会完成采集收尾。

采集器跟踪指定 crouter 状态目录中可核实的服务实例。尚未启动的模型没有请求数据；后续出现的新实例按独立身份归档。

## 指标口径

| 数据 | 解释与约束 |
| --- | --- |
| 实际输入、输出 tokens | 使用运行时报告的数量，保留缓存与未缓存输入字段；缺失值不能按零处理。 |
| Prefill | 只有明确的计数和对应耗时才计算吞吐；记录原生 own-prefill、请求生命周期或其他来源及 scope，不把整个冷／热请求墙钟时间当 GPU Prefill 时间。 |
| TTFT | 服务端等待与客户端首块等待分别命名。被动服务日志不能证明客户端首字时间，字段的 scope 与精度必须随结果保留。 |
| Decode | 原生日志速率按报告值保存。Splash 推测解码的首批 tokens 不属于首批到完成的区间，不能用全部输出 tokens 除以报告速率反推 Decode 耗时。 |
| 输出速度窗口 | 根据观察到的累计 tokens 和时间差计算，保留采样间隔与来源；稀疏轮询不能伪装为精确的固定 256-token 窗口。 |
| 缓存 | 记录实际命中数量及可用的复用信息。缓存启动状态、实际命中和速度收益分别判断；冷／热数据分组。 |
| 内存、Swap、温度与功率 | 分清整机、进程及原生分配器口径。原生 thermal 枚举不等于摄氏温度；显式启用 mactop 后可记录新鲜的实测摄氏温度与功率。不可用时留空，不补零；整机 SoC 功率不等于模型独占功率或墙插功耗。 |
| 请求结果 | 原生正常完成、取消、超时、失败和未完成分别保留。只有有终态且具有相应速度证据的请求进入完整速度汇总。 |
| 任务质量 | 日常观察没有独立题目评分时，质量字段留空；收到回答或请求完成不代表 Agent 任务通过。 |

`/status` 和 `/metrics` 中的累计吞吐、分位延迟及计数可以描述实例整体情况，不能直接分摊给某个并发请求。控制台中已舍入的 TTFT／速度保留其精度，缺少精确区间时不制造精确秒数。

## 产物与使用方式

每次观察使用独立的 `runs/<run-id>/`。该目录被 Git 忽略，不放进模型权重目录或正式题库。追加式指标证据保留；CSV 和汇总 JSON 原子更新，源日志及历史 run 不回写。

| 位置 | 内容 |
| --- | --- |
| `results.jsonl` | 所有已核实实例的逐请求指标事件，追加写入。 |
| `config.snapshot.json` | 采集口径、硬件、运行时版本与来源绑定指纹。 |
| `observer.json`、`observer.lock` | 当前观察器身份、运行状态和单实例锁。 |
| `splash-observer-state.json` | 恢复读取位置、请求状态和去重检查点。 |
| `instances/<id>/` | 独立实例的 `results.jsonl`、`decode-progress.jsonl`、`status-samples.jsonl`、`resource-samples.jsonl`、配置与身份元数据，以及派生的 `requests.csv`、`decode-progress.csv`。 |
| `speed-data/` | 合并后的 `requests.csv`、`decode-progress.csv` 和 `metadata.json`。 |
| `--output` 指定的目录 | `Agent逐请求速度.csv`、`Agent输出速度变化.csv`、`Agent速度口径.json`，供现有 Agent 速度数据工作流使用。 |

上面的示例将 `--output` 也设为 `speed-data/`。缺少某类证据时，对应文件可能尚未产生；实际已采集／缺失字段、请求数量与终态以本 run 的元数据和事件为准。

日常观察的数据标签为 `agent_observed`。比较时按实际输入量、缓存状态、模型指纹、运行时版本与终态筛选，再查看 Prefill、TTFT、Decode、总耗时、内存和 Swap；不要把不同任务的均值直接解释为两个模型的同题性能差距。正式冷／热、长上下文、持续输出及 MTP OFF/ON 对照沿用 [本地性能规则](../skills/local-llm-benchmark/references/performance-and-boundary.md)。
