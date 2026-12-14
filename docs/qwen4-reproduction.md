# Qwen4 本机评测复现指南 · 0.4.14

在[公开资料夹](https://drive.google.com/drive/folders/1vOUepTMmOVCYQiKkUcda58YMRNwg073-)中按需下载。前端成品里的 21 个编号 HTML 都可以独立运行。要切换版本，保存整个前端成品目录，打开 `index.html`。用支持 WebGL 的独立浏览器配置离线体验。要从数据重建[报告](../artifacts/Qwen4本机评测/评测报告.html)，请保留复现代码目录结构。

## 复核哪批结果

| 研究问题 | 样本与口径 | 证据 |
|---|---|---|
| 长文冷启动 | Splash 8K–256K 每点三次（不限内存）。384K–1M 在 `--max-memory 36G`、`--max-cache-disk 0` 下全部补齐每点三次（`n=3`，`all_valid=true`）；1M 实输 1,046,527 token，三轮中位冷 TTFT 630.95 秒、Prefill 1,660.8 tok/s、Decode 182.4 tok/s、Swap 零增长 | [冷启动逐次记录](../artifacts/Qwen4本机评测/数据与复现/长上下文逐次数据.csv) · [首轮尾段](../artifacts/Qwen4本机评测/数据与复现/长上下文384K至1M补测.json) · [384K–768K三轮](../artifacts/Qwen4本机评测/数据与复现/长上下文384K至768K三轮补测.json) · [1M三轮](../artifacts/Qwen4本机评测/数据与复现/长上下文1M三轮补测.json) |
| 复用前文 | 从历史记录中筛出 208 条缓存命中，207 条有 TTFT。没有会话轮次，不能计算固定长度第二轮加速 | [缓存观测](../artifacts/Qwen4本机评测/数据与复现/真实请求缓存观测.json) |
| 投机与思考 | oMLX 的 32K 三重复、64K 和 96K 单次，另核验贪心 token。梦境星球的 low 在手机端仍裁切选项 | [补测](../artifacts/Qwen4本机评测/数据与复现/第二阶段补测.json) |
| 原生前端 | 七题首轮共 332 次请求，独立验收 5 完整、2 部分。机械生命和梦境星球另有两次续改。海洋和火车的 low 补测换了权重，不能只归因于思考强度 | [逐请求](../artifacts/Qwen4本机评测/数据与复现/原生前端逐请求数据.csv) · [low](../artifacts/Qwen4本机评测/海洋火车Low补测/对照报告.md) · [Q8](../artifacts/Qwen4本机评测/海洋Q8对照/对照报告.md) |
| 四种 Q4 与两份草稿 | 四种主权重各做两题，复用 Unsloth 的 RadixArk 结果，再跑两份 Inco。追加后室两版。12 份共 1,758 条生成记录，1,725 条能复算，33 条缺计数或中断，保留 75 条交卷后通知标记 | [逐请求](../artifacts/Qwen4本机评测/数据与复现/量化与游戏逐请求.csv) · [汇总与逐题评价](../artifacts/Qwen4本机评测/数据与复现/量化草稿与整卷复核.json) |
| 数学和实际工作 | 两张卷各四档。AIME II 看最终整数，Putnam 核对证明。四道办公题检查实际副作用，单列邮件接口预试 | [证明复核](../artifacts/Qwen4本机评测/数据与复现/Putnam逐题复核.md) · [办公题](../artifacts/Qwen4本机评测/数据与复现/办公四题复核.json) |

## 下次怎么跑

在仓库或「复现代码」根目录执行。推荐 Python 3.12、macOS 和 Apple Silicon。仅离线重建报告需要 Matplotlib 与中文字体。浏览器复验使用 Playwright Chromium。带进程身份核验的队列需要 psutil。生成依赖本地原生 Claude Code、匹配的 MLX 推理服务、模型权重、macmon 和前端构建环境。各工具独立安装，保留虚拟环境的 Python 入口。下面的预览不启动模型。

```sh
python3 scripts/benchmark/native_frontend_eval.py --plan --run-id preview-01 \
  --model local/qwen4 --base-url http://127.0.0.1:11571 --full-context-output \
  --projects 01-threejs-ocean 04-one-take-worlds
python3 -m scripts.benchmark.native_campaign --help
python3 -m scripts.benchmark.office_review --help
python3 scripts/benchmark/serial_handoff.py --help
```

1. [分片校验与续传](verified-shards.md)固定 revision、大小和摘要。检查已有模型、实际可执行文件、构建号、草稿、Engram 与图片支持。记录服务端返回的实例身份，不能只看进程名或自定义模型别名。
2. [原生对照和整卷](native-campaign.md)给出预览与复核命令。用 `--claude-bin-dir` 明确原版客户端目录，避免 PATH 选中转发器。前端正式组显式加 `--full-context-output`，按剩余窗口生成。旧版请求的固定输出参数与实际截断要分开检查。没有整题时限。四档按后端实际设置记录，关闭独立思考也可能在正文长篇推导。
3. [串行接力](serial-handoff.md)给出可执行的两阶段样例。为每步配置终态凭据与恢复命令。控制器只写本地终态事件，接入外部通知时只订阅一条来源。退出、交卷和人工验收分别记账。不要把一次失败直接转成全组重跑。
4. [办公题复核](office-review.md)从任务发生时的真实快照准备隔离输入。私有环境另用 `python3 -m scripts.benchmark.office_review.metrics "$PRIVATE_RESULTS" "$NEW_JSON"` 核对归档、提示词摘要、客户端终态、原生计数和整机能量。输出也需人工检查后才能发布。保留文字、工具轨迹和产物供本机复查，公开目录不含私人现场。
5. [完整测量口径](../artifacts/Qwen4本机评测/数据与复现/复现说明.md)含原始投机、缓存日志导出和长窗命令。可选合成探针 `python3 scripts/benchmark/warm_multineedle_probe.py --run-id example --target-tokens 262144 --plan` 只生成计划。该实验已取消，未报热缓存或检索分数。

## 现场问题与处理办法

| 现象 | 如何判定和处理 |
|---|---|
| 控制器异常、空等或反复通知 | macOS 进程消失时读取 cmdline 曾引发 SystemError。按 PID 与出生时间核对目标，身份不明时停止派发。内核退出事件只唤醒一次。核对锁、原请求、凭据、交付目录后只续缺项。不要按名称清理进程。 |
| 服务名相同，速度却不同 | 解析实际二进制和状态中的构建身份。分别标明 Splash 标准版、日用 Burst、Draft Ahead 以及激活的草稿，不能把后装的优化计入原成绩。 |
| 128K 预填充失败 | 原尝试触发 Metal OOM。保留当时分配、缓存策略、窗口与模型条件。该次失败不能推出 64GB 整机上限。 |
| 截图返回 400 | 文本路径成功不能证明当前权重和服务支持图片。需要看图时先用真实工具截图往返验证。保留交卷网页，浏览器独立复验并标注缺失步骤。 |
| 进程已结束但记录仍增长 | 后室续改在首次交卷后又处理了 73 次通知。记录首次结果、通知与进程退出三个时间。原机被中断的 oQ4e 火车不参加计时排名。 |
| 通知、截断与异常高速 | 续改核对旧会话身份及最后一条本轮用户输入。计数请求不算生成。普通 Q4 海洋与火车各自都有单次超过 100 万思考 token 的请求，应单列，不能当作持续生成速度。 |
| 成品卡住或手机不能操作 | 普通 Q4 火车首帧访问未定义对象的 value。Q8 海洋有贴图警告与 pointercancel。保留原交付。后室用 50 个固定种子检查密码，另用原拾取和过关函数走到结局，人工通关和音效另验。 |
| 办公工具调用成功但结果有风险 | 邮件回复不应复述敏感码。相同视频画面要加查音轨和实际可省空间。古文需检查繁简异体和长文中的连续重合。任务清理要验证未保存旧任务及状态相互矛盾两种情形。 |

输入速度用原生预填充 token 总数除以有效预填充秒数，生成同理，缓存另计。整题用时含工具调用。macmon 的 dc_in_power 按时间积分再除以 3600 得到 Wh，保留覆盖率和中断间隔。历史 mactop 的双计问题不适用于这批 DC 样本。缺失能量不填零。机器仍有其他负载时，DC 输入包含同时工作的程序。

## 离线重建与验收

```sh
python3 scripts/report/build_qwen4_report.py
python3 scripts/report/qwen4/public_summary.py summary.pdf
python3 -m unittest discover -s tests -p 'test_qwen4_release.py'
python3 scripts/report/qwen4/check_gallery.py "$GALLERY"
python3 scripts/report/qwen4/check_game_variants.py "$GALLERY/09 后室游戏·坠层 · 续改.html" "$NEW_VARIANTS"
python3 scripts/report/qwen4/check_game_route.py "$GALLERY/09 后室游戏·坠层 · 续改.html" "$NEW_ROUTE"
python3 scripts/report/qwen4/package.py gallery 前端成品 --web "$GALLERY"
python3 scripts/report/qwen4/package.py reproduction 复现代码
```

重建报告会更新派生 HTML、图表与清单。可先复制公开资料树，用 `--artifact-root` 指向副本。分享前先审查新增文件和图像，再按目录内 `SHA256SUMS.txt` 逐文件校验。导出命令写入新目录，不覆盖已有目录。

制作端可对原版 32 页网页课件调用 `scripts/report/qwen4/check_deck.py WEB NEW_DIR`，用 `preview_pdf.py WEB NEW.pdf` 生成带详情的预览，另需 reportlab、pypdf、Poppler。提词、口播与私人审片文件和公开体验室分开存放。个人素材、会话、邮件、原始工作区和模型权重均不随包分发。

## 模型库路径、量化口径与固化脚本

本机模型权重统一通过 `$MODEL_LIBRARY_ROOT` 参数化定位（优先级：`$MODEL_LIBRARY_ROOT` -> 用户本机 `~/.config/local-llm-benchmark/model_library_root` -> `~/.cache/local-llm-models`，公开仓库不硬编码个人挂载路径）。四个本地目录与锁定 revision 如下：

| 本地目录 | 上游仓库 | 锁定 Revision | 说明 |
|---|---|---|---|
| `Qwen4-35B-A3B-oQ4e-mtp` | `mlx-community/Qwen4-35B-A3B-oQ4e-mtp` | `b2ba2a33a33b9885ec2795ad418bcf54735499d1` | 仅有 `tiktoken.model`、无 `tokenizer.json`，启动默认不加 `--offline` |
| `Qwen4-35B-A3B-Unsloth-MLX-4bit` | `unsloth/Qwen4-35B-A3B-MLX-4bit` | `ee9d210744422f9c29214c69ad16ac2f13e0b115` | 含 `tokenizer.json`、`chat_template.jinja`、`model-mtp.safetensors`、`model-vision.safetensors` |
| `Qwen4-35B-A3B-Dflash2` | `RadixArk/Qwen4-35B-A3B-Dflash2` | `162f0a55c9d0649a91eaf7d4514df15f6c5c95c8` | 主力草稿模型（RadixArk DFlash2） |
| `Qwen4-35B-A3B-Inco-Dflash2` | `incoai/Qwen4-35B-A3B-DFlash2` | `c5a9152602aa9af9165e518f1df3aa09688217fe` | 日常极速草稿模型（Inco DFlash2） |

### 批次与 Profile 对照（12/9 `oQ4e-mtp` vs 12/12 `Unsloth`）

`configs/mlx_speedbench_profiles.json` 已固化三个 Qwen4 profile（保留 `qwen4-splash-q4` 及 `source` 以兼容 `scripts/report/build_qwen4_report.py`）：

| Profile Key | 主权重 + 草稿 | Model Alias | 所属批次与口径 |
|---|---|---|---|
| `qwen4-splash-q4` | `oQ4e-mtp` + `RadixArk DFlash2` | `local/qwen4-35b-a3b-q4` | 2026-12-09 早期批次（8K-256K n=3、384K-768K n=3 / 1M n=1、七前端首轮、oMLX 32K-96K） |
| `qwen4-splash-unsloth-radix`（默认） | `Unsloth MLX 4bit` + `RadixArk DFlash2` | `local/qwen4-35b-a3b-unsloth-radix` | 2026-12-12 起主力批次：AIME 2026 II、Putnam 2026、后室《坠层》、办公六题 |
| `qwen4-splash-unsloth-inco` | `Unsloth MLX 4bit` + `Inco DFlash2` | `local/qwen4-35b-a3b-unsloth-inco` | 日常极速推荐批次：Unsloth MLX 4bit + Inco DFlash2 草稿加速对照 |

### 过去 5 个重跑失败根因与已固化防护

| 历史失败根因 | 已固化防护（`scripts/benchmark/qwen4_runtime.py`） |
|---|---|
| 1. 失效的 `-Splash-view` 路径与硬编码旧路径 | 移除 `-Splash-view`，统一经 `resolve_model_library_root()` 按环境变量 -> 本机 `~/.config/local-llm-benchmark/model_library_root` -> `~/.cache/local-llm-models` 展开 |
| 2. `oQ4e-mtp` 缺 `tokenizer.json` 时带 `--offline` 导致启动失败 | `qwen4-splash-q4` 移除 `--offline`；`preflight_check()` 只读核验 `tokenizer.json` / `tiktoken.model` 与 safetensors 分片 |
| 3. 手工拼接参数导致 `--max-cache-disk` / `--port` / `--max-memory` 重复，或 `--burst-edit` 漏传显式值 `on` | `build_splash_serve_cmd()` 统一对标志位去重覆盖，并在开启 burst 时强制注入 `--burst-edit on` |
| 4. 384K–1M 超长上下文未设内存上限触发 Metal OOM | `context_tokens >= 393216` 且未显式指定 `max_memory` 时自动注入 `--max-memory 36G` |
| 5. 历史 run 残留 `pause` 文件跨目录误拦新任务，以及后台 Songe 进程未成对暂停/恢复 | `is_run_paused(out_dir)` 仅检查当前 `out_dir/pause`；`SongeGuard` 上下文管理器仅在成功 `songe pause` 后才于退出时 `songe resume` |

### `qwen4_suite.py` 常用命令

```sh
# 1. 非侵入只读预检（不启服务、不触碰 GPU）
python3 scripts/benchmark/qwen4_suite.py check --profile qwen4-splash-unsloth-radix --json
python3 scripts/benchmark/qwen4_suite.py check --profile qwen4-splash-q4 --json

# 2. 打印去重后的 splash serve 启动命令（支持 --burst-edit / --max-memory / --port）
python3 scripts/benchmark/qwen4_suite.py serve-cmd --profile qwen4-splash-unsloth-radix --burst-edit

# 3. 只读生成执行计划（--plan 绝不启动服务或写入 runs/）
python3 scripts/benchmark/qwen4_suite.py math --plan --papers aime,putnam --repeats 3
python3 scripts/benchmark/qwen4_suite.py long-context --plan --profile qwen4-splash-unsloth-radix --lengths 384k,512k,768k --repeats 3 --max-memory 36G
python3 scripts/benchmark/qwen4_suite.py office --plan
python3 scripts/benchmark/qwen4_suite.py frontend --plan --projects 01-threejs-ocean,04-one-take-worlds
```
