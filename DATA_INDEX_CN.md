# 本地大模型评测数据索引

## Qwen4 增量复核（0.4.13）

[复现与问题清单](docs/qwen4-reproduction.md) · [量化、草稿、数学与游戏](artifacts/Qwen4本机评测/数据与复现/量化草稿与整卷复核.json) · [1,758 条逐请求](artifacts/Qwen4本机评测/数据与复现/量化与游戏逐请求.csv) · [办公题](artifacts/Qwen4本机评测/数据与复现/办公四题复核.json) · [21 份网页清单](artifacts/Qwen4本机评测/数据与复现/体验室清单.json)

## Qwen4 本机评测（0.4.11）

12月11日最终范围：[第二阶段补测](artifacts/Qwen4本机评测/数据与复现/第二阶段补测.json)包含 64K/96K 正式投机配对与独立贪心、08 题 low 思考对照（独立评级部分）；[真实请求缓存观测](artifacts/Qwen4本机评测/数据与复现/真实请求缓存观测.json)（`qwen4-real-request-cache-20261211-v2`，只读提取，新发本地请求 0）替代专门冷/热合成请求。oMLX 128K 三臂及配套 96K/128K 内存诊断、32K 校准、专门冷/热合成请求与多针检索已由用户取消，待跑队列已停止（原 128K 预填充 129,536/131,072 处 Metal OOM 证据保留）。

云端同题盲评、1M 答案质量、墙插功耗与独立音频听审亦已移出本轮范围，不再排期。

本轮权威入口为 [Qwen4 本机评测报告](artifacts/Qwen4本机评测/评测报告.html)与[复现说明](artifacts/Qwen4本机评测/数据与复现/复现说明.md)，硬件为 Mac mini M5 Pro 64GB。模型为官方基模的 MLX Community oQ4e/MTP 转换；Qwen3.8 的历史硬件、配置和成绩见下方原始记录，不与本轮合并。

- 速度与资源：[长上下文逐次数据](artifacts/Qwen4本机评测/数据与复现/长上下文逐次数据.csv)、[长上下文汇总](artifacts/Qwen4本机评测/数据与复现/长上下文汇总.json)、[32K 投机采样逐次数据](artifacts/Qwen4本机评测/数据与复现/32K投机采样逐次数据.csv)、[32K 投机采样汇总](artifacts/Qwen4本机评测/数据与复现/32K投机采样汇总.json)。Splash 冷 KV 实测覆盖 8K–256K 共 21 次；原 oMLX AR/DFlash2/MTP 配对各 3 次，共 9 次。
- MTP 调优：[MTP 深度补测](artifacts/Qwen4本机评测/数据与复现/MTP深度补测.json)。原九次配对的 MTP 使用运行时默认自适应上限 3，中位 106.1709 tok/s；上限 4 为 108.3824 tok/s（n=1），上限 7 中位 108.6478 tok/s（n=3）。上限 7 的贪心输出与原 AR/DFlash2/MTP 的 1203 tokens 完全一致。后补调优不是重新交错采集的九次矩阵，保留独立结果，不能把上限 7 混替为原默认 MTP，也不能把原 DFlash2 +35.8% 套到调优后 MTP。
- 原生前端：[逐请求数据](artifacts/Qwen4本机评测/数据与复现/原生前端逐请求数据.csv)、[性能汇总](artifacts/Qwen4本机评测/数据与复现/原生前端性能汇总.json)、[独立验收汇总](artifacts/Qwen4本机评测/数据与复现/原生前端汇总.json)、[视觉评分（2026-12-11 本会话模型补评，非盲评）](artifacts/Qwen4本机评测/数据与复现/视觉评分-20261211.json)（十分制，Round1 七题均分 7.3：02 最高 8.4、06 次之 8.0，05 最低 6.3、01 为 6.6；05/08 的 Round2 重评为 7.8/8.0）。七题累计 332 次请求、137.8719 分钟 Agent 用时、781061 输出 tokens（含 525506 思考 tokens），Agent 阶段 DC 输入积分 137.2065Wh，独立补验收另计。原生构建与隔离、独立重新构建和桌面/手机截图均 7/7 通过，实际 renderer 为 Metal / Apple M5 Pro。质量结论为 **5 完整、2 部分、0 无法运行**；部分为机械生命博物馆、梦境星球。“完整”指本轮原型主要要求，不代表生产就绪或商用品质。
- 1M 估算：[主估算](artifacts/Qwen4本机评测/数据与复现/1M耗时估算.json)、[多网格情景](artifacts/Qwen4本机评测/数据与复现/1M多网格耗时估算.json)、[同任务自然停止情景](artifacts/Qwen4本机评测/数据与复现/1M同任务自然停止耗时估算.json)。256K 以上为曲线外推，排除模型加载、预热、重试、前端任务以及尚未实测的换页/SSD 开销，不是原 8K–256K 队列内的 1M 实测。
- 384K–1M 补测（`repeats=1`，独立进程 `--max-cache-disk 0 --max-memory 36G`）：[长上下文384K至1M补测](artifacts/Qwen4本机评测/数据与复现/长上下文384K至1M补测.json)。实测完成 `384K`（Prefill 2308.2 / Decode 221.8 tok/s，TTFT 170.6 s）、`512K`（2096.9 / 204.1 tok/s，250.3 s）、`768K`（1859.9 / 194.4 tok/s，423.3 s）与 `1M`（`1,046,527` tokens，1675.4 / 178.8 tok/s，625.3 s，接受长度 6.56 tok/cycle），引擎峰值内存 35.04 GiB、Swap 保持 4.65 GiB 未增长。因配置与预算不同，不并入原 8K–256K 三次重复曲线，也不与下方真实调用缓存观测拼接为 1M 冷热对照。
- 真实请求缓存只读观测：[真实请求缓存观测](artifacts/Qwen4本机评测/数据与复现/真实请求缓存观测.json)与只读导出脚本[导出真实请求缓存.py](artifacts/Qwen4本机评测/数据与复现/导出真实请求缓存.py)（`source_run`: `qwen4-real-request-cache-20261211-v2`，12 月 11 日只读提取，新发本地请求 0）。主组为北京时间 2026-12-05 至 12-06 同配置 Splash 基础权重既有 Agent 调用（日志仅记录 Songe `0.1.0a17`，精确 Splash 版本未记录，不代表 Splash 1.7.8 新测或最新 night-30/Burst 版本）；223 条原记录筛选自然终止成功 215 条，其中 208 条复用缓存（输入 14,613–207,304 tokens），逐请求缓存命中率中位 **96.8%**、token 加权 **94.1%**，207 条含首个流式输出时间（中位 **2.31 s**、P90 **15.09 s**，口径为 Songe 收到请求至首个可见流式输出，含思考/工具调用）。这是已有真实调用的缓存观测，非固定 1M 热测试或严格第二次提问，不与未命中样本或 1M 冷启动（625.3 s）计算加速倍数。
- Round 2 对照（独立续改实验，不改 Round 1 单轮榜单）：[Round2对照汇总](artifacts/Qwen4本机评测/Round2对照/Round2对照汇总.json)、[Round 2 性能汇总](artifacts/Qwen4本机评测/Round2对照/原生前端性能汇总.json)、[Round 2 逐请求数据](artifacts/Qwen4本机评测/Round2对照/原生前端逐请求数据.csv)。基于 Round 1 成品源码与 `独立验收.json` 短板继续迭代 `05-mechanical-life-museum`（1887.0 s / 92 次请求 / 34.26 Wh，新增 `src/touch.js` 触控摇杆与 5 枚动作按钮并实测跨厅捕食及衰老标本转化）与 `08-dreaming-planet`（1033.1 s / 60 次请求 / 19.35 Wh，重构 8 种地表/9 种天空/7 类 3D 生物与独立音景）；两题共计 152 次请求全部对齐校验通过，Metal WebGL 独立复验均为 **完整**。
- 环境与来源：[运行环境](artifacts/Qwen4本机评测/数据与复现/运行环境.json)、[资料来源](artifacts/Qwen4本机评测/数据与复现/sources.json)。整机功耗采用 macmon DC 输入传感器，非墙插实测；原始记录保留于 `runs/`，详见复现说明。
- 成品与重建：[前端成品及源码](artifacts/Qwen4本机评测/前端成品/)、[视频选题方案](artifacts/Qwen4本机评测/数据与复现/视频选题方案.json)、[性能导出工具](scripts/benchmark/export_native_frontend_eval.py)、[报告生成工具](scripts/report/build_qwen4_report.py)。报告从入库 JSON 重建，不依赖 scratch 脚本；具体命令见复现说明。
- 海洋与火车 Low 补测（独立配置对照，不并入原 oQ4e max/xhigh 七题榜单，亦非仅思考档位的因果控制对照）：[对照报告](artifacts/Qwen4本机评测/海洋火车Low补测/对照报告.md)、[对照汇总](artifacts/Qwen4本机评测/海洋火车Low补测/对照汇总.json)。使用现有 Unsloth 混合 Q4 主模型（`unsloth/Qwen4-35B-A3B-MLX-4bit`）+ 8bit Engram、Splash 1.7.8 + DFlash2、无 LoRA、原生 Claude Code 2.1.339、后端 `low` 思考档位及模型物理剩余全上下文输出（原始隔离记录 `runs/qwen4-native-unsloth-engram8-low-ocean-train-20261212-isolated`）。独立验收结果：海洋 Decode `137.72 tok/s`、Agent 耗时 `26.9 s`、DC 能耗 `0.455 Wh`，评级 **部分**（独立 HTML 入口 `ocean.html` 可运行，默认工程入口未接入）；火车 Decode `144.43 tok/s`、Agent 耗时 `122.0 s`、DC 能耗 `2.124 Wh`，评级 **完整（原型）**。


完整Q8海洋同题补测已完成（`qwen4-native-fullq8-low-ocean-20261212`）：[对照报告](artifacts/Qwen4本机评测/海洋Q8对照/对照报告.md)、[截图对照](artifacts/Qwen4本机评测/海洋Q8对照/对照页面.html)。固定 MLX Community 完整 affine8/group64 主干及 Engram，12片59.883GB权重全部SHA256通过；同一原生客户端与后端low、无LoRA、不加额外输出/思考/轮数/整题时限。2次请求实测 Decode **84.36 tok/s**、Prefill **2439.83 tok/s**、Agent **68.9s / 1.124Wh**，输出4696/思考148 tokens（3.15%），GPU在用峰值38.99GiB。独立页面能运行，但水面白斑、多边形和低角度黑白条带明显，WebGL有贴图类型警告，手机pointercancel使完整拖动未通过；本轮没有改善前轮Q4效果。Q8从外置SSD读取，Q4基线为内置SSD，来源和Engram分组亦不同，速度差包含这些条件。前轮Q4海洋独立HTML已按用户标准接受，默认首页问题单列，原严格评分和旧run保留。

## Qwen3.8 历史记录

2026-11-08 Qwen3.8-27B 硬件分立评测（Mac Studio vs Mac mini M5 Pro）与超长上下文补充集：鉴于历史基准由 Mac Studio（M2 Ultra 192GB，Batch 256）产出，而本次生产实测基于 Mac mini（M5 Pro 64GB，Batch 512），为避免硬件架构混淆，正式拆分为两份独立数据集与对应对比图表，历史跑分保持不变。
1. 数据集拆分：历史基准归档为 `mac_studio_m2ultra_benchmark.json`（8K~64K）；生产实测归档为 `mac_mini_m5pro_production.json`（8K~256K极限，累计 1,639 次真实任务、1,915,972 输出 tokens、6,642,938 复用前缀 tokens）。
2. 硬件分立交叉验证：在 8K、32K、64K 上，Mac mini M5 Pro 在 `-b 512` 下 Prefill 达 363.4、287.3、231.2 tok/s，较 Mac Studio 历史 Q4 (b256) 提升 +68.4%、+28.0%、+37.0%；Decode 在 DFlash 投机采样下为 30.87、19.13、16.11 tok/s。
3. 超长上下文补充（填补 Mac Studio“128K未启动”空白）：Mac mini M5 Pro 实测补齐 128K 档（n=357，Prefill 171.7 tok/s，Decode 12.49 tok/s）、192K 档（n=429，Prefill 133.8 tok/s，Decode 10.16 tok/s）及 256K 极限档（n=612，Prefill 126.8 tok/s，Decode 8.12 tok/s）。
4. 关键工程发现：超长会话冷启动需 1,698 秒（~28.3 分钟），多轮前缀缓存（命中率>98.7%）将 TTFT 压制至 4.3~20.97 秒（140x~400x 加速），节省 12.3 小时 GPU 算力。251.5K 处 Wired Memory 接近 51.3 GiB 物理极限。
5. 独立图表产出：`scripts/report/generate_split_hardware_charts.py` 已渲染生成 `MacStudio_vs_MacMini_Prefill吞吐对比.png`、`MacStudio_vs_MacMini_Decode生成速度对比.png` 及 `MacMini_M5Pro_超长上下文衰减与KVCache加速.png`。详细报告见 `artifacts/Qwen3.8量化对比/数据与复现/Qwen3.8-27B实测交叉验证与超长上下文补充.md`。

2026-10-11 Qwen3.8 Q8 视频材料补齐机械生命博物馆：原始单文件保持 SHA256 `dcb3eec29f448e59e6377f7dd8b300821853f0c15e63b4ab94db7e6d9be7db3a` 和历史评分不变；另在 `artifacts/Qwen3.8-Q8完整评测/录制素材/展示修复版/` 保存明确标注的展示修复版，仅解决 DOM 属性 `this.log` / `this.warp` 覆盖同名方法的问题。Playwright 已验证进入场景、连续切换第2—5厅、日志更新和投喂，无原 TypeError；对应录屏为 H.264 1920×1080 60fps，完整解码与抽帧检查通过。Q8 展示包现有七段网页演示，清单和复现边界已同步。

2026-10-06 当前 Ollama Q4 审查链路已直接把原调用名 `qwen3.8-27b-heretic:q4` 指向 DFlash2 manifest：保留原 IQ4_NL 主权重与视觉 projector，挂载本地 revision `50307d4c4cde6860d4eee73e2547cd786fe8e8a4` 转换出的 2,056,414,720 字节 DFlash2 Q8_0 GGUF 草稿头，`draft_num_predict=5`、上下文 262144。新 manifest SHA256 为 `e4e69ea8b05ba852a8ca41b050274fa0552a5c648f1c53825c3820b94bfb3d22`；原无 DFlash manifest 以 `qwen3.8-27b-heretic:q4-base` 保留，SHA256 `5b72a1d6719842671b9c426f9ebd22624c9fd7baa9cc954f6f986e4e324eb7a8`。crouter 默认仍使用原 `:q4` 名称，262K/self-route、`sh`/`dash` provider matrix 与 doctor 均通过。17:13:50 原 Claude Code 会话未重开即完成新 runner 重载，PID 62315 的真实参数确认 `--spec-type draft-dflash --spec-draft-n-max 5`、正确草稿 digest、Flash Attention auto、262K、并发1。17:17:31至17:20:35连续6个真实请求均HTTP 200自然终结，累计草稿2550 token、接受1145 token（44.90%），证明当前会话实际使用DFlash；各请求Decode为15.12至23.59 token/s。因为没有对同一请求运行DFlash OFF配对，不能据此宣称相对原Q4已经提速。配置与终态证据见 `runs/qwen38-q4-heretic-ollama-dflash-setup-20261006-1606/`。

2026-10-05 Qwen3.8-27B Q8原生视频补测完成：正式run `runs/qwen38-q8-native-video-event-20261005-2118/`直接把9秒MP4作为`video_url`提交，服务日志确认`images=0 audio=0 videos=1`；4650输入/72输出token、自然stop、25.11秒，模型准确还原6个事件顺序并识别最短事件，外置规则2/2通过。结合旧高难run的遮挡追踪与告警绑定，原生视频现为3个正常终态、2/3整题通过。口径是“客户端直接提交MP4，MLX-VLM runtime内部默认约2fps采样”，不是逐原始帧无采样观看。展示数据、专用图表和工作簿`原生视频`页已更新；失败别名run `qwen38-q8-native-video-event-20261005-2115`保留，HTTP 400发生在错误模型别名触发远程加载、未进入推理。

2026-10-05 Qwen3.8-27B Q8 工程 Agent 两题已按用户要求从视频展示包、规范化CSV和工作簿中排除：题目难度与输出规模不足，不作为讲解结论。原始 run `runs/q8-engineering-agent-20261005-191337/` 及其终态、token、工具轨迹、diff和独立评分证据仍完整保留。

2026-10-04 DFlash2跨量化8K实验完成：正式可比结果使用固定1024输出token、官方采样、思考无预算、Prefill256、并发1和冷KV，三个主模型均与同一固定revision的4-bit g64 DFlash2草稿头逐token一致，真实草稿轮次与接受均存在，独立兼容门禁3/3通过。Q2见`runs/qwen38-q2-dflash2-bounded-20261004-2228/`：33.34→24.19 token/s（0.725倍，慢27.5%），接受率44.1%，不建议启用。OptiQ混合4/8-bit原权重经MLX-VLM DFlash路径见`runs/qwen38-q4-optiq-dflash2-bounded-20261004-2228/`：26.23→12.89 token/s（0.492倍，慢50.8%），接受率79.5%；该路径不替代或合并OptiQ原生引擎/MTP成绩。Bonsai原Hadamard权重与自定义加载器见`runs/qwen38-bonsai-dflash2-bounded-20261004-2235/`：33.64→41.95 token/s（1.247倍），端到端1.114倍，接受率82.2%，值得保留。固定1024在完整128行交付前结束，`benchmark_output_passed=false`表示固定长度截断，不是兼容失败或模型质量评分。Q2自然输出预跑`qwen38-q2-dflash2-pair-20261004-2218`中AR自然stop于13416输出token、无合格ROW，DFlash臂随后按新固定长度设计中断；该预跑不计正式配对。早先2213为仅版本采集器故障、未发正式请求。Bonsai首次依赖预检缺`mlx-lm`，补入独立`.venv-dflash`并冻结于`configs/runtime-requirements/dflash-bonsai.txt`后新run通过，旧失败保留。

2026-10-04 DFlash2 长上下文正式配对完成：`runs/qwen38-q8-dflash2-long-context-20261004-134109/`在Qwen3.8-27B Q8主模型上按量化速度图相同的8K/16K/32K/64K四档，逐档冷KV配对原生AR与固定revision DFlash2 4-bit g64草稿头；Prefill256、并发1、无KV量化，使用官方思考采样且不限制思考预算。四档均自然stop、实际输入精确命中目标、输出1276/1281/1276/1276 token，128行完整，AR与DFlash逐token完全一致，独立评分4/4通过。Decode速度分别18.63→41.36（2.220倍）、17.88→38.23（2.138倍）、17.18→33.78（1.966倍）、15.67→26.70（1.704倍）；端到端墙钟提升约1.599/1.380/1.164/1.108倍。DFlash不加速Prefill，峰值MLX内存相对AR增加约1.52/2.34/3.74/6.59GB；接受率95.49%–95.98%。64K全程内存压力1、Swap无增长，无运行故障。该结果验证到64K，不外推128K或并发吞吐。

2026-10-04 DFlash2 最小配对完成：`runs/qwen38-q8-dflash2-sanity-20261004-103704/`使用本地Qwen3.8-27B Q8主模型与固定revision的DFlash2 4-bit g64草稿头，先分别预热，再按AR→DFlash→DFlash→AR跑四个冷KV、256输出token贪心臂。四臂均length终态且256/256 token完整，DFlash与AR逐token完全一致；独立门禁通过。AR Decode中位19.93 token/s，DFlash 30.93 token/s，提升1.552倍；DFlash接受率56.0%，每验证轮完成2.226 token，峰值内存约32.00GB（AR约30.88GB）。这是短文本、贪心、并发1的功能与Decode sanity，不替代官方采样、长输出或并发正式吞吐。测试期间Darkbloom经用户授权短暂停止，完成后已按原五模型、always-ready、MTP auto恢复，协调器online、五模型warm并重新接到请求。

2026-10-03 12:40用户明确停止：1011的queue/server/Claude/代理及资源采样进程均已退出，8000/8001/11436无监听；state为interrupted、worker_finished=true，automation已PAUSED。原会话、工作区和日志保留，本次中断不计整题完成或模型质量失败。Darkbloom未动，未经新授权不得续跑。

2026-10-03 12:02核对：第七HTTP请求正常tool_calls终态、usage及DONE齐全，78893输入/14571输出、cached77539，Decode3.8646token/s；模型已发出style.css写入工具调用。第八93479输入正在预填，原Agent继续，无整题终态或成绩。Swap10.95GiB、压力2，无新运行故障；缓存后降速仍待独立验证，不另起模型。

2026-10-03 11:32核对：1011精确queue/server/Claude仍在执行；第七请求至少7780输出token，真实thinking流更新，尚无整题终态。Swap10.97GiB、压力2，没有持续恶化或新报错。缓存续接降速诊断见当前run的`runtime-slowdown-diagnosis.md`；下一次隔离验证必须等待当前模型任务自然结束，不热改服务或另起模型。

2026-10-03 11:02检查1011：六个正式HTTP请求均真实tool_calls终态、usage和DONE，当前第七请求78893输入/cached77539、Prefill26.236秒进行中。Agent已实际Bash5/Read2，未形成整题终态或评分。Swap约11.12GiB、压力2、76–79K阶段decode约4–6tok/s，长程内存修复尚未验收，原因未独立隔离；无新运行报错，不中断请求，不启动第二模型。证据`supervisor-check-20261003-1102.json`，原始记录不改。

10:08最新正式入口`bonsai-compact-agent-tools-recovery-20261003-1011`：真实工具/续接/缓存sanity通过，cached1353/1425，已开始原会话续接。前一1010在模型请求前被工具门禁拦截，原因是--bare最简模式把Write/Glob/Grep过滤掉；已停止该无效重试，网页/工程均移除--bare和继承CLAUDE_CODE_SIMPLE、保留safe-mode与明确工具白名单，12项无模型回归通过。正式网页尚无终态或成绩，不能称长程故障全部解决。

2026-10-03日间恢复入口：`runs/bonsai-compact-agent-recovery-20261003-1010/`，先真实工具/续接/缓存sanity，再通过原73604d4e会话和原隔离workspace续机械生命博物馆，之后水滴之城、梦境星球。新run记录配置与响应，续跑前代码快照留在`recovery-before`；旧stream不覆盖。恢复入口6项无模型回归通过，当前启动不等于网页完成；实际终态、tokens、构建及交互/视觉仍待验收。后续Q2/Q4/Q8和两多模态、两工程题按quality current推进，不重跑普通速度或MTP配对。

20:35短修复验证2032已终结、worker/server退出：工具绑定/READY/续接和实际缓存1353/1425通过，Swap0、压力1；仅短验证，不宣称长程内存修好。当前quality current为deferred_schedule_after_interruption，明日日间新run继续Bonsai三题，不对1753外部中断使用schedule resume。网页/工程实际转发增加Bash/Read/Edit/Write校验，工具缺失在模型请求前报错，避免再次运行很久才发现Write禁用。

2026-10-02 20:32检查：电脑20:25:21重新启动，1753旧队列/server均已消失，第一题无Claude终态；已将旧running校正为interrupted_external，原始记录不改。最后服务日志19:44:55，资源19:45:05，Swap曾70.78GiB，不能据此断言重启原因或Metal OOM。前两次真实工具请求已终结（27228/11616输出），第三次40326输入、缓存28664、至少32420输出无终态；Write被队列工具列表禁用，成品未生成。已修工具列表加入Write；解码内建cache eval interval从默认50改为1仅候选、未验证长程内存效果。新2032 run仅同配置工具/缓存sanity，今晚不启动正式长题；后续优先读取quality current与事故，不按下方旧running或schedule resume盲跑。

当前正式Agent：`runs/bonsai-compact-agent-fixed-stream-20261002-1753/`，机械生命博物馆运行中，真实工具/续接/缓存1353与1425通过；未完成不得计质量分。质量后续入口`configs/quantization_quality_current.json`与日间自动检查已ACTIVE。Q8修复后MTP正式配对1745已终态独立核验，18.34→16.03 token/s（-12.60%）、实际接受467/938，两个128行输出通过；Q4+30.84%。`artifacts/Qwen3.8量化对比/图表/MTP开关测试状态.png`和`artifacts/Qwen3.8量化对比/数据与复现/完整对比数据.xlsx`仅展示这两组修复后有效配对。三网页→两图像/抽帧多模态→两工程任务串行；工程外置测试已准备但未执行。

最新MTP入口：`runs/q4-mtp-single-trim-pair-20261002-1737/`已完成有效OFF/ON配对，128行均通过，14.88→19.47 token/s、接受440/938；已修复OptiQ拒稿KV重复回退。`runs/q8-mtp-single-trim-sanity-20261002-1743/`真实head/接受/READY/终态通过；`runs/q8-mtp-single-trim-pair-20261002-1745/`为当前Q8正式配对，未终结不计成绩。旧1729失败证据保留。网页三题与多模态两题已获恢复授权，新增工程两题准备中，不能读下方旧暂停记录恢复取消的长测。

当前新增授权入口：`runs/q4-mtp-repair-check-20261002-1727/`为短MTP实际加载/缓存/接受gate已通过；`runs/q4-mtp-pair-repair-20261002-1729/`进行8K OFF/ON配对，终态和评分齐全前不记成功。网页Agent三题、多模态两题恢复，正式前检查当前配置真实路由/缓存/工具/媒体；不复用旧Bonsai专用路由冒充其他模型，不把OptiQ抽帧适配称原生video_url。交付仍现有量化目录数据图表，不PPT/新增网页；模型产出的网页题仅为用户批准的评测任务。

Bonsai16K复测已完成：`runs/bonsai-speed-16k-repeat-20261002-1538/`，输入292.56、输出32.31 token/s，较第一次分别+0.84%/+2.17%。同提示词、同权重、同版本/配置、冷KV，1008输出token及回答逐字相同；自然stop但仍128编号行漏ROW前缀。高速度单点可重复，格式错误未修复；整理结果已并入`artifacts/Qwen3.8量化对比/数据与复现/完整对比数据.xlsx`，主曲线保留原测值、不择优替换。

16K补测已终结：`runs/quantization-speed-queue-16k-20261002-1518/state.json`为finished_with_failures、所有worker退出。四模型各16384冷输入，四份提示词哈希一致；默认Metal、Prefill256、MTP OFF、官方思考采样无预算。真实tokens、自然stop及独立输出核验完成，Q4/Q8通过，Bonsai128行漏ROW前缀、Q2未交付指定输出。现有三张速度PNG均为8K/16K/32K/64K折线，图表数据16点；空心点表示输出失败速度观察。128K/Agent/多模态未启动。

当前交付已撤掉Bonsai/Q2旧受限Metal配置速度点、5份旧速度CSV、2份混合旧点的核验汇总及旧64K结果报告。图表和`artifacts/Qwen3.8量化对比/数据与复现/完整对比数据.xlsx`只选默认Metal配置的真实终态点，未完成点留空；下方旧批次介绍为历史记录，不代表当前图表。原始runs未改，交付不展示旧点。

- 最新默认Metal补测入口：`runs/quantization-speed-queue-default-metal-20261002-1407/state.json`。仅Bonsai/Q2各8K/32K/64K，先READY sanity再速度；移除1op/1MB临时上限，其余条件保持。当前已有图表仍为旧配置观察，待新终态独立核验后更新，原始证据保留。

## 当前视频材料分组（2026-10-01）

- Q2独立文本入口复测`q2-text-loader-diagnosis-20261002-1354`已终结，9个自然stop的回答/真实tokens独立复核；同权重/同模板/同Metal1/1，MLX-LM仍复现算术399、三个种子思考格式失败，贪心算术也失败。详细结果已并入`artifacts/Qwen3.8量化对比/数据与复现/完整对比数据.xlsx`的`Q2短题`标签，不替换正式成绩。速度图注已补Metal提交策略差异（Bonsai/Q2为1/1，Q4/Q8默认），图表仅现有部署观测、不当纯量化性能配对；该差异可能增加提交开销，尚未测出独立影响大小。

- 量化图表集中在`artifacts/Qwen3.8量化对比/图表/`：四模型8K/16K/32K/64K输入、输出与首Token曲线，输出完整性、Q4/Q8 MTP配对，以及DFlash2跨量化速度和接受效率。静态2880×1620、无网页/PPT。速度、MTP、DFlash和Q2短题数据统一在`artifacts/Qwen3.8量化对比/数据与复现/`；逐run重复CSV与中间JSON不混入展示目录。Q8专属跑分、DFlash长上下文、MTP、多模态和前端成绩在`artifacts/Qwen3.8-Q8完整评测/数据与复现/完整测试数据.xlsx`。

- 2026-10-02四模型64K均完成尝试并独立核验。Bonsai/Q4/Q8通过ROW128，Q2实际99个编号行且缺ROW前缀、未满128行，速度观察单列。Q4为65536/1997 tokens、Prefill168.71/Decode15.24、519.51秒；Q8为65536/1428、Prefill163.24/Decode14.45、500.28秒。正式来源仍为对应`runs/`，整理数据见`artifacts/Qwen3.8量化对比/数据与复现/完整对比数据.xlsx`。后续已补16K，128K未启动。

- 2026-10-02 Q2短题诊断已完成对照，见`artifacts/Qwen3.8量化对比/数据与复现/完整对比数据.xlsx`的`Q2短题`标签。Bonsai/Q8开启思考三题全对；Q2开启思考两题自然失败，算术重复7747个记录tokens后诊断中断，关闭思考计数/格式通过但算术错答399。11个自然终态逐token/原始回答独立复核，所有进程已退出；不改正式速度成绩，不宣称量化唯一根因或配置已修好。更正下方旧12:32摘要：Q2 64K实际输出99个编号行，缺少ROW前缀且未满128行，因此是0个合格ROW，不是完全没有文本。

- 2026-10-02 12:32最新入口`runs/quantization-speed-queue-20261002-123214/`，只补Q4→Q8 65536 OFF。前序Bonsai64K通过：65536/2537 tokens，Prefill154.56、Decode8.75 token/s，总713.91秒，128行独立校验通过；Q2 65536/732 tokens自然stop但0行，Prefill185.82、Decode16.97、总395.90秒，速度观察单列，不重跑。Q4前序启动补丁错误（qwen3_5模块不存在SDPA入口）在加载/请求前退出，现改为实际Attention.__call__使用的qwen3_next入口并验证类归属；14入口/配置回归及2数值测试通过，旧证据留存、真实模型sanity/终态仍按新run验收。故障与修复见旧120339 queue的`runtime-repair.json`，Bonsai/Q2复核见`independent-audit.json`。16K/128K仍不启动。

- 2026-10-02 12:03最新64K执行入口`runs/quantization-speed-queue-20261002-120339/`，Bonsai65536已启动，随后Q2→Q4→Q8均OFF。旧112751等待队列因前序故障在未启动任何模型时退出，不能--resume假装schedule pause。前序Q8 MTP在35,184 generation_index附近、1962秒时SIGKILL，Swap61.33GiB、压力4；无终态、不计有效配对，发送者未确认。故障记录`runs/quantization-speed-queue-20261002-110447/runtime-incident-mtp.json`，原始证据保留。系统压力已恢复1，功耗孤儿91903已精确停止。候选修复新增AR/MTP逐事件求值全部KV/GDN state并释放临时缓存，13回归通过，MTP实际修复未验收且不重跑；64K OFF路径先短sanity再运行。Q8新OFF 8K/32K独立原始输出/token/计时复核通过，见旧queue`q8-independent-audit.json`。

- 2026-10-02新增64K已获用户批准，16K仅待判断、128K仍不启动。新监督入口`runs/quantization-speed-queue-20261002-112751/`，等待110447队列当前Q8 MTP请求自然结束后，按Bonsai→Q2→Q4→Q8各一个65536冷输入、MTP OFF串行推进，不重跑8K/32K。waiting_dependency不是模型正在测64K。Q8此次补测用于统一OptiQ后端/MTP侧车与修复配置的配对；历史Q8数据并未删除。Q8新8K/32K OFF均已通过；当前8K ON产生超过11000 tokens仍在重复核对编号，尚无有效终态。64K复用已验证的完整上下文短query SDPA方案（阈值61440，不改变256块、权重/KV精度），OptiQ文本入口也显式记录此运行路径；每次实际终态单独验收。

- 2026-10-02 11:10 Q4 32K修复实测通过：`runs/q4-speed-remainder-20261002-110447/`实际32768输入/3422输出、自然stop，128行精确匹配，原始3422个token事件与终态/计时独立复核一致。Prefill224.43、Decode21.78 token/s、首yield146.13秒、总303.12秒、MLX峰值23.60GB；压力全程1，Swap未新增。验证的是本次32K路径，不外推所有输入深度均修好。原SIGKILL证据保留，当前同修复Q8子run为`q8-speed-remainder-20261002-110447`；尚无该run的MTP成绩。复核文件`runs/quantization-speed-queue-20261002-110447/q4-independent-audit.json`；整理后的速度记录在`artifacts/Qwen3.8量化对比/数据与复现/完整对比数据.xlsx`。

- 2026-10-02 11:04修复验证队列：最新入口`runs/quantization-speed-queue-20261002-110447/`，仅Q4 32K后Q8 8K/32K OFF及8K ON。旧102225队列已退出，Q2两点自然stop但未完整交付128行；Q4/Q8 32K在首token前SIGKILL，Swap分别升至50.64/54.85GiB，发送者尚未确认，不能标为Metal OOM。OptiQ每256块现显式求值全部KV/GDN状态、hidden/logits并释放临时缓存，参照已安装mlx-lm生成器，不改权重/KV精度；12项回归通过，真实修复验收进行中。旧Q8 8K OFF终态通过：8192/1388 tokens，Prefill249.37、Decode18.71 token/s，107.02秒；新Q8 8K用于新配置下MTP配对，旧成绩不覆盖。新队列遇运行故障停止推进，事故证据见旧队列`runtime-incident-20261002.json`。两个崩溃遗留的功耗采样进程已按精确PID停止，Darkbloom未改。

- 2026-10-02用户授权四模型速度继续：取消此前10分钟短测准入，仍遵守09–21点窗口与串行运行，Darkbloom后台由用户明确接受。当前监督入口`runs/quantization-speed-queue-20261002-102225/`，补Bonsai32K、Q2 8K/32K、Q4 32K、Q8 8K/32K OFF及8K ON；已通过的Bonsai8K、Q4 8K OFF不重跑，Q4 ON输出失败保留且不盲试。Bonsai32K已通过：32768输入/1537输出，Prefill202.61、Decode11.82 token/s，总291.79秒，128行独立校验通过。后续状态以queue和child实际终态为准；定时监督已恢复，仅速度，Agent/正式多模态仍暂停。Q8 OptiQ路径保留原Q8主干，使用已批准侧车的显式4bit g64 MTP contract，实际加载/接受仍须验收。

- 2026-10-02 10:16 Q4短速度结果：`runs/qwen-q4-optiq-speed-20261002-0953/`的8K OFF完成并独立复核，8192输入/1290输出，Prefill215.80 token/s、Decode12.89 token/s、首yield38.10秒、总138.02秒，128行完整且无重复。8K ON自然stop、真实draft接受624/1427，但输出154行（128个唯一编号、26行重复），输出完整性失败；原始2051-token速度观测单列，不作为有效MTP提速配对，不归类Metal/OOM/进程崩溃。原因尚未区分模型随机重复与MTP实现偏差，不盲目重测。32K保守预测1414.85秒超过短测准入，未启动。原始tokens/响应/评分、资源和功耗完整，独立核验见`integrity-audit.json`，CSV位于量化对比目录；worker已退出。Agent和自动提醒仍暂停。

- 2026-10-02用户授权恢复短速度测试，不恢复Agent或多模态正式矩阵。当前速度run为`runs/qwen-q4-optiq-speed-20261002-0953/`，实际启动时间以事件UTC为准（10:10北京时间，run-id名称不是时钟证据）。固定8K MTP OFF、可准入的32K OFF及8K ON，复用Bonsai ROW128提示词，8K哈希完全一致。实际OptiQ engine冷KV、官方思考采样/无预算、Prefill256、无KV量化；按实际终态tokens和计时计算，短点不能据sanity外推速度。32K按8K实测保守预测不在短运行范围内则延期，不在请求中超时截断；Agent及提醒仍暂停。

- 2026-10-02 09:18 Q4最小接入通过：用户明确接受Darkbloom并行条件后执行。最终入口`runs/qwen-q4-optiq-off-final-20261002-0919/`完成文本、普通缓存、工具调用和红/蓝图像；`runs/qwen-q4-optiq-mtp-prefix-repair-20261002-0920/`完成MTP文本/缓存，实际加载29个MTP头tensor、接受草稿11/22与13/20。两种模式同输入均实际581 tokens，warm缓存579；思考token均非零，官方采样真实传入，图像266-token输入确认256分块。此前MTP缓存0的失败独立保留于`runs/qwen-q4-optiq-sanity-20261002-0915/`，修复为保存实际GDN输入前缀，未改权重/量化/KV精度。11项无模型回归通过。所有本次Q4服务已退出，8000清空；接入提醒已PAUSED，正式矩阵仍暂停。图像前缀缓存不支持、原生视频和完整Agent历史/工具结果接入未验，runtime_ready仍false；这些不是正式测速或质量成绩。

- 2026-10-02 09:03 Q4接入前检查：下载/安装worker已退出，权重验收记录完整；独立环境pip check和7项回归通过。发现OptiQ流式首token/AR/奖励token遗漏top-p/top-k，已在项目wrapper加请求级采样适配，尚未真实推理验证。更正昨日“视觉分块已覆盖”：0.5.19图像/messages路径直接整段_forward，绕过_prefill_chunked，Prefill256仍需修复；图片缓存仍不支持、视频未验证。Darkbloom存在活跃推理，按单模型门禁未启动Q4；记录`runs/qwen-q4-optiq-preflight-20261002-0903/`，不是模型测试结果，正式队列保持暂停。

- Q4权重与环境已补齐：`runs/qwen-q4-optiq-acquisition-20261001/`终态artifacts_verified，固定批准的OptiQ revision，四片主权重、视觉/MTP侧车及其他文件大小与全部LFS SHA256验证通过，权重索引完整；`.venv-optiq`独立运行环境已安装，依赖检查、CLI和6项配置回归通过，冻结依赖见`configs/runtime-requirements/optiq.txt`。启动入口同时约束普通路径和MTP引擎Prefill256、并发1，不依赖无效环境变量。下载/安装不代表模型推理验收；接入sanity仍NOT_RUN，MTP首token采样一致性待验。自动检查仅恢复Q4准备/接入，明早北京时间09:00起执行，不恢复Agent正式队列。

- 21:53用户授权今晚先测Bonsai速度：`runs/bonsai-speed-8k-20261001-215339/`完整终态，实际8192输入/1245输出，Prefill249.14 token/s、首token32.91秒、Decode9.23 token/s、请求总167.84秒。128行输出独立复核通过，思考开启且无预算、MTP关闭、Prefill256、修复阶段Metal提交参数1/1；固定冷输入、cached0，不代表Agent缓存请求速度。当前规范化数据在`artifacts/Qwen3.8量化对比/数据与复现/`，原始run未改。

- Qwen3.8 Q8主视频：`artifacts/Qwen3.8-Q8完整评测/`，按`图表/`、`前端成品/`和`数据与复现/`分层；不同量化对比不混入该目录。
- 后续量化区别视频：`artifacts/Qwen3.8量化对比/`。Bonsai早期Agent派生表已从Q8目录移入，内容哈希不变；它们是中断历史记录，非已完成的新精简题成绩。原始runs和代码归档保留原路径。
- 最新量化范围：`configs/quantization_comparison_compact.json`；速度8K/32K，三道困难Agent（机械生命博物馆、水滴之城、梦境星球），两道困难多模态（图表规则、视频遮挡）。Q8仅按同条件可复用/缺项补测原则作参照，旧八题量化矩阵不再执行。测试仍暂停。

## Qwen3.8-27B Q8 MTP

### 核心性能与上下文

- `configs/qwen38_mtp_q8.json`：主评测配置。
- `configs/qwen38_mtp_q8_256k.json`：原生 256K 配置。
- `configs/qwen38_mtp_q8_yarn.json`：YaRN 扩展矩阵配置。
- `configs/qwen38_yarn_short_8k.json`：仅 8K 输入的原生 / YaRN2 同题质量配对；2026-09-30 用户取消后续 512K 综合质量补测，1M 继续保持取消。
- `runs/qwen38-yarn-short-8k-20260930/`：8K 配对已完成，实际输入均为 8185 token；原生与 YaRN2 综合质量均 100/100，15 个位置检索、推理、聚合、时间顺序、证据和 128 行输出全部通过。YaRN 初始 95 分为思考中引用并拒绝攻击词导致的评分误判，修订追加留痕。后端为 llama-server 0.4.1-dev / 161755f29，属于 Q8 MTP 配对结果。
- `runs/qwen38-mtp-q8-20260827/`：8K–192K、检索、Decode、缓存、长输出、组合压力、功耗与图表。
- `runs/qwen38-mtp-q8-256k-20260827/`：约 245K–254K 输入区间、聚合、缓存和 256K 相关证据。
- `runs/qwen38-yarn-compact-20260904/`：原生与 YaRN 组合测试；保留完成、失败和中断状态，不能把未终结请求当成成功结果。
- `runs/qwen38-mlx-8bit-yarn4-1m-20260906/`：1M 两次在约 32% Prefill 遇到 Metal `Impacting Interactivity` 中断；非 OOM，用户已决定停止 1M，自动重试已暂停，完整失败证据保留。
- `runs/qwen38-mlx-8bit-multimodal-20260911/`：MLX-VLM 多模态紧凑测试；覆盖 OCR、空间关系、图表读取和多图比较。
- `runs/qwen38-multimodal-assets-20260912/`：待测的紧凑多模态素材集；包含 5 个图片/多图题和 4 个原生视频题，答案与文件哈希见 `manifest.json`。
- `artifacts/Qwen3.8-Q8完整评测/`：录制和复现交付目录。9张核心图放在`图表/`，7个独立单文件前端放在`前端成品/`，工作簿、机器可读数据、来源清单、复现说明与递归校验值放在`数据与复现/`；原始证据仍以`runs/`和`frontend-comparison/runs/`为准。
- `runs/_qwen38-automation/CURRENT_STATE_CN.md`：当时的精确续跑状态。

### Coding Agent 与前端

- `frontend-comparison/runs/*qwen38*`：八道 Qwen 前端任务的日志、资源采样和评分。
- `frontend-comparison/04-one-take-worlds/` 至 `08-dreaming-planet/`：更高视觉复杂度的一句话前端任务及评分规则。
- Qwen Coding Agent、推理和稳定性数据仍沿用 `scripts/benchmark/` 的统一格式；判断完成状态时以对应 run 的 `state.json`、`results.jsonl` 和 scorecard 为准。

## Bonsai 2 27B MLX 2-bit（2026-09-30 当晚）

- `runs/bonsai-2-27b-evening-20260930/`：开启思考的 8K 综合题（实际 8173 输入 / 7740 输出，复核 100 分）、8K 输入 / 8192 输出持续生成、32K 输入。32K 思考耗尽输出额度，未交付完整答案，不能据此判定上下文检索衰减。128K 和近256K 因保守预计无法在当晚21:00前完成而未启动。
- `runs/bonsai-2-27b-no-thinking-20260930/`：关闭思考的 8K / 32K 同题补测均正常结束，实际输入8185 / 32760，输出均2351，均79分。15个位置检索和证据全对，失分为路径缺起点、加权计算、时间排序；同一关闭思考模式下未观察到从8K到32K的分数下降。
- 两份 run 均保存 `REPORT_CN.md`、`数据.csv`、`scorecard.json`、终态、原始回答、逐256-token输出速度、内存/Swap与整机功耗采样。评分修订追加记录，不修改初次评分。专用 Hadamard 加载器，MLX 0.32.2 / MLX-VLM 0.6.8，MTP关闭；权重 SHA256 `130de5925082c168b7866b2e91b52e44abbafc99017e3ca352b77b5b55a269ed`。
- 本轮只完成上述输入、输出和上下文质量测试；工具调用、代码与多模态未执行。

### 八道网页 Agent 任务（2026-10-01）

- 20:49修复验收完成，正式测试仍暂停：`runs/bonsai-runtime-sanity-20261001-202520/` 实际86137带图输入正常终态；`runs/bonsai-runtime-sanity-20261001-204339/` 同payload冷暖答案一致，同图实际cached8121、换图cached0且答案正确。运行时门禁核验通过，验证服务已退出；第一题未恢复，不计正式质量/速度成绩。新模型必须各自过运行验证，不因Bonsai通过就标记就绪。

- 20:25用户授权继续修复，正式测试仍暂停。当前仅运行 `runs/bonsai-runtime-sanity-20261001-202520/` 深度带图诊断。`runs/bonsai-runtime-sanity-20261001-202145/` 图片缓存四用例已通过：同图追加8121缓存，换图0缓存且识别Blue，再追加8121缓存；新旧图片均识别正确。正式第一题没有新增质量成绩，不把诊断当正式速度对比。

- 18:17用户要求停止测试：`runs/bonsai-agent-web-vision-resume-20261001-1724/`中断，自动续跑提醒暂停。原始日志和会话代码保留；图片APC仍未命中，修复未激活，第一题没有最终验收，不计完成或模型质量失败。当前停止要求优先于以下历史续跑记录。

- 当前续跑入口更新为`runs/bonsai-agent-web-vision-resume-20261001-1724/state.json`。图片/缓存/76K诊断已全通过，旧自动续跑因死亡持有者的遗留锁退出75，证据保留。新增活锁拒绝/死锁归档恢复并测试通过，独立后台从原161643会话代码断点继续，实际请求和终态仍看新run日志。

- 17:10当前入口：`runs/bonsai-agent-web-metal-submit-20261001-161556/runtime-repair-vision-final-detached.json`。图片路由修复后已实际识别红色，但首次短诊断输出64被截断，未计通过；现仅调整图片诊断额度2048并要求完整stop/最终答案，监督后台验证后续第一题。

- 17:09当前检查`runs/bonsai-agent-web-metal-submit-20261001-161556/runtime-repair-vision-object-detached.json`，前一alias兼容诊断失败保留。ModelConfig对象兼容修正及真实formatter图片标记回归通过，独立后台图片/APC/76K验证正在执行，成功才续第一题。

- 17:06最新入口：`runs/bonsai-agent-web-metal-submit-20261001-161556/runtime-repair-vision-detached.json`。第一题截图输入遇到自定义模型提示词未插图像标记故障；原执行监督等进程已消失，旧state备份、故障日志和最新代码断点保留。已修提示词base alias，独立后台监督先验证真实图片、APC、76K，再自动续第一题；未计质量失败，未进入第二题。

- 16:30当前正式续跑：`runs/bonsai-agent-web-metal-submit-20261001-161556/`，原第一题/Claude会话继续。76K诊断已complete；正式74225输入/308输出请求终态成功并返回工具调用，随后74560输入实际cached74225、Prefill15.780秒，正在生成。已出现真实Agent工具往返缓存复用证据，不只sanity开关；第一题最终功能/视觉验收仍未完成。

- 16:02最新入口：`runs/bonsai-agent-web-recovery-20261001-runtime-retry2/runtime-repair-vector-no-timeout.json`。此前vector诊断达到73728/76066，无Metal错误，但被服务默认600秒token等待时限截断。该失败单列为服务超时；现将MLX token等待设置为0（源码含义无时限），重新验证完整终态后自动续第一题。未进入第二题，旧证据保留。

- 15:30最新：上一76K运行诊断仍在64512预填处Metal失败，服务已清理。当前检查`runs/bonsai-agent-web-recovery-20261001-runtime-retry2/runtime-repair-vector.json`：新长KV vector attention修复保持Prefill256和完整上下文，已通过30组数值对照，待76K实际模型诊断；通过才自动续第一题，未进入第二题。

- 15:10最新故障恢复入口：`runs/bonsai-agent-web-recovery-20261001-runtime-retry2/runtime-repair.json`。恢复256后的两个续跑均Metal失败，旧原始日志/代码断点保留。当前独立76K运行诊断保留Prefill256，仅调整MLX command-buffer提交限制；通过后由监督器自动接原会话继续第一题。未通过不得报故障已修复、不得进入下一题，诊断不计正式质量/速度分。

- 最新入口：用户要求修复后继续第一题，`runs/bonsai-agent-web-recovery-20261001/`恢复原Claude会话和隔离代码断点；128分块、文本APC哈希修复。旧源run和归档/评分保留，续跑独立评分，不人工替模型修题。65K运行诊断已complete（65066输入/44输出、READY、305.91秒），服务已停止后才启动该阶段。实际进度以新run state.json及server.log为准。

- 13:07自动检查：Bonsai当前海洋题仍运行，无第二模型，Ollama已加载列表为空。`request-cache-hash-fix.json`优先记录后续修复切换的新服务PID；此前仅开启APC的阶段已有两轮终态但cached_tokens=0。已定位纯文本内部embedding盐随输入增长变化的问题；修复需当前请求自然完成后切换，真实命中验证尚未完成。速度表已按`text_embedding_hash_fix`和运行时阶段来源扩展，不把开关开启当作提速证据。
- 13:08核对新增故障：第22请求实际64686输入，62720 tokens处Metal Impacting Interactivity失败，无输出；`runtime-incidents.jsonl`保存分类及源日志行。客户端随后自动重试，第23请求继续。当前256分块仅有此前sanity通过，不能声明Metal故障彻底解决；正式题未形成独立评分，后续模型不启动。
- 13:11任务终态：第23请求也在62720深度Metal失败；海洋题自然结束，构建通过、固定功能分50%，桌面/手机canvas检查均失败。队列needs_attention，未跑下一题。替换服务已优雅停止。新诊断 `runs/bonsai-runtime-sanity-20261001-131140/` 单独验证128分块、文本APC哈希修复及约65K故障深度，不计正式速度/质量成绩；需读取其state.json，不按启动判成功。
- 缓存修复sanity已形成证据：首轮8066输入、0缓存，30.10秒；追加一轮会话后8085输入、8050实际缓存，2.31秒，两个READY检查均通过。日志Prefill分别28.639秒和0.520秒。仅证明该短会话的前缀复用，不代表真实Agent工具往返或65K稳定性已通过。
- Q8 MTP补头：`runs/qwen-q8-mtp-acquisition-20261001/state.json`记录已获取的固定OptiQ revision侧车，314300461字节、29个张量，Hub SHA256与架构检查通过；Q8主干/配置未覆盖。实际加载、draft attempts及OFF/ON验证待当前模型任务结束后串行进行。

- 最新缓存切换要求为**同题的下一个API请求**，不是下一题。旧题间watcher已停止；`request-cache-switch.json`记录当前请求边界切换状态。当前请求自然完成后只重启推理服务启用APC，再恢复原Claude session与队列，历史题不重跑。切换前后按运行时阶段来源标注；实际enabled/命中以health、cache stats及cached_tokens为准。自动检查先读此文件及执行计划，不能根据原server_pid退出误报整个任务停止。

- 缓存题间切换已准备：用户要求不重测当前题，`runs/bonsai-agent-web-prefill256-20261001/cache-handover.json`记录交接状态。海洋题继续自然完成，调度器暂时挂起以防提前启动下一题；随后新run `bonsai-agent-web-cache-20261001`从耳机落地页继续，APC实际命中sanity通过才进入正式题。未验收到命中前不宣称缓存已生效；具体优化和恢复参数见执行计划。

- 当前新run：`runs/bonsai-agent-web-prefill256-20261001/`，Prefill从2048调整为256，其他思考/采样/输出条件保留；正式成绩必须待终态、请求日志及独立评分核验。每日题间准入、同配置/digest恢复与速度采集已接入；自动检查为09:00/13:00/17:00。旧官方run在第二题停止，5次正常请求、4次Metal失败；首题规则评分80%，画布检查失败，不能称Agent成功。
- 运行修复验证：`runs/bonsai-runtime-sanity-20261001-112116/`，8066及50066实际输入均产生终态和READY，256 Prefill块在原故障深度单次通过；这是运行sanity，不是上下文质量或正式速度成绩，不证明所有后续Agent必定稳定。
- 当前范围以`docs/模型整体对比执行计划.md`为准：独立上下文质量及长输入/输出/缓存等速度专项均已取消；保留Agent过程速度、8K基线、困难多模态与Q4/Q8 MTP配对。每套速度派生证据保存在该run的`speed-data/`；Q8交付目录为`artifacts/Qwen3.8-Q8完整评测/`，不同量化交付目录为`artifacts/Qwen3.8量化对比/`。

- Q2视觉候选准备：`runs/qwen-q2-vision-acquisition-20261001/`，固定PocketAiHub revision，只取`2bit/*`，约11.04GB；下载/哈希校验进度见status.txt及download.log。尚未加载或验收，不计测试成绩，不与Bonsai并行加载。
- 当前正式队列：`runs/bonsai-agent-web-official-20261001/`。按官方思考模式采样：temperature=1.0、top_p=0.95、top_k=20、min_p=0.0、presence_penalty=0.0、repetition_penalty=1.0；额外frequency_penalty归零，模型reasoning_effort=xhigh。Claude Code仍为max effort。思考不限额，输出使用原生窗口剩余空间；实际生效GenerationArguments写入server.log。`bonsai-agent-web-native-limit-20261001`在第一题时按用户要求中断，旧采样记录保留，不混入官方采样成绩。以下目录为前置尝试。
- `runs/bonsai-agent-web-native-limit-20261001/state.json`：当前串行队列，记录当前任务、逐题退出码和证据目录；必须结合每题终态、独立构建与评分判断完成。早先 `bonsai-agent-web-20261001` 队列与服务意外消失，保留为 interrupted，不计模型失败。`bonsai-agent-web-detached-20261001` 被已死亡进程遗留的锁拦截，未发模型请求；原锁已移入首轮 run 保留。`bonsai-agent-web-background-20261001` 使用4K思考预算，按用户要求中断、保留，不纳入无限思考预算对比。`bonsai-agent-web-unrestricted-20261001` 无思考预算但仍有32K请求额度，按用户要求中断、保留。
- `runs/bonsai-agent-web-native-limit-20261001/config.snapshot.json`：固定八题、模型、采样和服务启动参数。沿用原 Starter、提示词、工具权限与 max effort；保持思考开启，不传额外思考预算并移除继承的MLX_VLM_THINKING_BUDGET。Bonsai专用接入覆盖Claude Code默认32K请求，传262144；`bonsai_agent_server.py`用实际模型tokenizer测得的输入长度扣除原生窗口占用，实际允许输出为262144减输入tokens。官方模型卡未单列最大输出，不能把上下文窗口称为官方最大输出。来源：https://huggingface.co/prism-ml/Ternary-Bonsai-2-27B-mlx-2bit （2026-10-01核对）。不启用YaRN/1M。
- `frontend-comparison/runs/*local-bonsai-27b-mlx-2bit-max-20261001*`：新实验；保存流式对话、工具调用、实际usage、构建、截图和规则评分。旧PQ2命名的失败尝试保留，不计入新成绩。
- `scripts/benchmark/bonsai_frontend_queue.py`：串行执行海洋、耳机落地页、能源仪表盘、微缩列车、机械生命博物馆、数字生命实验室、水滴城市和梦境星球；无Agent墙钟超时，失败时停止后续任务，队列结束只清理自己启动的模型服务。

## 公共复现入口

```bash
cd ./local-llm-benchmark
python3 scripts/benchmark/benchmark.py doctor
python3 scripts/benchmark/benchmark.py plan
```

Qwen 评测使用相应的 `configs/qwen38_*.json` 与 `scripts/benchmark/run_qwen38_*.zsh`。YaRN 只查看计划或验证评分器时，不会加载模型：

```bash
python3 scripts/benchmark/yarn_context_eval.py plan --matrix full
python3 scripts/benchmark/yarn_context_eval.py self-test
```

## 数据读取规则

- `results.jsonl` 是逐事件、追加式证据，同一个 case 可能同时出现开始与终态记录，不能把行数直接当成完成数。
- `state.json` 记录恢复位置；`scorecard.json` 或测试命令负责质量评分。
- `raw/` 中保存压缩提示词、回答、thinking、资源采样和服务日志。
- dry-run、smoke、失败重试和正式结果必须分开使用；报告中优先引用明确的正式 run。
### Qwen3.8 多模态中高难素材（2026-09-12）

- 目录：`runs/qwen38-multimodal-assets-hard-v2-20260912/`
- 清单：`runs/qwen38-multimodal-assets-hard-v2-20260912/manifest.json`
- 规模：6 题（3 个图片/多图、3 个视频），推荐正式抽测其中 4 题。
- 覆盖：中文密集 OCR 与计算、表格规则绑定、多图增删/换位、遮挡目标追踪、告警与代码跨帧绑定、短暂事件排序。
- 状态：仅素材已准备；尚未产生模型成绩，不计入正式结论。
- 正式抽测：`runs/qwen38-mlx-8bit-multimodal-hard4-20260912/`；4/4 请求形成终态，整题 2/4、分项 13/16，图片与原生 `video_url` 的请求、usage、回答、服务日志和评分修订均已留存。
- `qwen38-multimodal-assets-hard-20260912` 为视觉验收时发现中文字体问题的旧准备稿，不用于测试。
