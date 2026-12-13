# Qwen4 本机评测复现指南 · 0.4.13

先把[复现资料](https://drive.google.com/drive/folders/1vOUepTMmOVCYQiKkUcda58YMRNwg073-)中的两个 ZIP 分别解压。数据包内的 [HTML 报告](../artifacts/Qwen4本机评测/评测报告.html)可以直接打开。体验包用桌面浏览器打开 `index.html`，选择作品后可看原题、切换量化、调整视口或全屏。建议用独立浏览器配置离线体验模型生成的网页。

## 复核哪批结果

| 研究问题 | 样本与口径 | 证据 |
|---|---|---|
| 长文冷启动 | Splash 8K–256K 每点三次。384K–1M 各一次，后者单独限制引擎内存预算为 36G。1,046,527 个输入 token，冷 TTFT 625.3 秒 | [冷启动逐次记录](../artifacts/Qwen4本机评测/数据与复现/长上下文逐次数据.csv) · [尾段](../artifacts/Qwen4本机评测/数据与复现/长上下文384K至1M补测.json) |
| 复用前文 | 从历史记录中筛出 208 条缓存命中，207 条有 TTFT。没有会话轮次，不能计算固定长度第二轮加速 | [缓存观测](../artifacts/Qwen4本机评测/数据与复现/真实请求缓存观测.json) |
| 投机与思考 | oMLX 的 32K 三重复、64K 和 96K 单次，另核验贪心 token。梦境星球的 low 在手机端仍裁切选项 | [补测](../artifacts/Qwen4本机评测/数据与复现/第二阶段补测.json) |
| 原生前端 | 七题首轮共 332 次请求，独立验收 5 完整、2 部分。机械生命和梦境星球另有两次续改。海洋和火车的 low 补测换了权重，不能只归因于思考强度 | [逐请求](../artifacts/Qwen4本机评测/数据与复现/原生前端逐请求数据.csv) · [low](../artifacts/Qwen4本机评测/海洋火车Low补测/对照报告.md) · [Q8](../artifacts/Qwen4本机评测/海洋Q8对照/对照报告.md) |
| 四种 Q4 与两份草稿 | 四种主权重各做两题，复用 Unsloth 的 RadixArk 结果，再跑两份 Inco。追加后室两版。12 份共 1,758 条生成记录，1,725 条能复算，33 条缺计数或中断，保留 75 条交卷后通知标记 | [逐请求](../artifacts/Qwen4本机评测/数据与复现/量化与游戏逐请求.csv) · [汇总与逐题评价](../artifacts/Qwen4本机评测/数据与复现/量化草稿与整卷复核.json) |
| 数学和实际工作 | 两张卷各四档。AIME II 看最终整数，Putnam 核对证明。四道办公题检查实际副作用，单列邮件接口预试 | [证明复核](../artifacts/Qwen4本机评测/数据与复现/Putnam逐题复核.md) · [办公题](../artifacts/Qwen4本机评测/数据与复现/办公四题复核.json) |

## 下次怎么跑

在仓库或数据包根目录执行。推荐 Python 3.12、macOS 和 Apple Silicon。仅离线重建报告需要 Matplotlib 与中文字体。浏览器复验使用 Playwright Chromium。带进程身份核验的队列需要 psutil。生成依赖本地原生 Claude Code、匹配的 MLX 推理服务、模型权重、macmon 和前端构建环境。各工具独立安装，保留虚拟环境的 Python 入口。下面的预览不启动模型。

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
4. [办公题复核](office-review.md)从任务发生时的真实快照准备隔离输入。私有环境另用 `python3 -m scripts.benchmark.office_review.metrics "$PRIVATE_RESULTS" "$NEW_JSON"` 核对归档、提示词摘要、客户端终态、原生计数和整机能量。输出也需人工检查后才能发布。保留文字、工具轨迹和产物供本机复查，公开包不含私人现场。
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
python3 scripts/report/qwen4/check_gallery.py "$EXTRACTED_GALLERY"
python3 scripts/report/qwen4/check_game_variants.py "$EXTRACTED_GALLERY/demos/09r2.html" "$NEW_VARIANTS"
python3 scripts/report/qwen4/check_game_route.py "$EXTRACTED_GALLERY/demos/09r2.html" "$NEW_ROUTE"
python3 scripts/report/qwen4/package.py gallery gallery.zip --web "$EXTRACTED_GALLERY"
python3 scripts/report/qwen4/package.py reproduction evidence.zip
```

重建报告会更新派生 HTML、图表与清单。可先复制公开资料树，用 `--artifact-root` 指向副本。分享前先审查新增文件和图像，再按目录内 `SHA256SUMS.txt` 核对解压后的文件。脚本只生成本地文件。

制作端可对原版 32 页网页课件调用 `scripts/report/qwen4/check_deck.py WEB NEW_DIR`，用 `preview_pdf.py WEB NEW.pdf` 生成带详情的预览，另需 reportlab、pypdf、Poppler。提词、口播与私人审片文件和公开体验室分开存放。个人素材、会话、邮件、原始工作区和模型权重均不随包分发。
