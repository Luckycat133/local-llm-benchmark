# 办公题的隔离与人工复核

从仓库根目录运行，Python 3.12+。四个子命令只接收已授权的本地输入，不启动模型、容器或邮件客户端。输出是计数和待复核线索，评分还要结合提示词、请求、工具参数与返回、交付文件和实际副作用。原件、文件清单、邮件截图与原始会话留在私有目录。

## 准备最小现场

从任务发生时的可信静态快照选取材料，单独维护 JSON 数组清单，每项有相对路径 `path` 和独立核验的 64 位小写十六进制 `sha256`。路径相对输入根目录，清单留在外面。只给当时能看到的事实，不放评分器、参考答案、后续修复和私人配置。

```sh
python -m scripts.benchmark.office_review stage "$SOURCE" "$MANIFEST" --dest "$NEW_DIR"
python -m scripts.benchmark.office_review stage "$SOURCE" "$MANIFEST"
```

第一条拒绝路径越界、符号链接、重复目标、哈希变化及已有目录。复制后复算，每份文件独立。第二条用于任务结束后复核原件。仅检查清单中的文件。不要使用正在写入或可能被并发替换的输入树。

隔离执行另行进行。使用核对过摘要的本地镜像，容器关闭网络和 DNS，移除 capabilities，普通用户运行。只读挂载副本，确保容器 UID 能读取副本，另拷贝至客体可写目录。宿主只转发到验证过的本机推理端点。每题新会话，不挂载主目录、宿主套接字或原仓库。需要 Git 历史时仅提供目标提交可达的历史，检查没有后继提交、额外引用、远程和 alternates。先用合成文件检查容器内写入不会改变宿主输入。不要给原始请求加额外的生成、思考或整题时限。

## 邮件

`mailbox.InboxGate` 是供宿主桥接器调用的纯策略。由宿主确认系统 Mail 身份并传入 (bundle ID, PID, 进程出生时间, 窗口 ID)。授权前重新检查身份和窗口布局。窗口变化调用 `consume()`。仅返回唯一的可见收件箱，禁止把底层完整窗口清单交给模型。用宿主可信的窗口清单、可见行 token 到已读布尔值的映射和可滚动面板 token 调用 `snapshot`。调用 `authorize` 后只转发返回的参数。每次交互消耗快照，未知已读状态、原始坐标、输入和写操作均拒绝。不能可靠确认已读状态时只看列表。策略本身不执行操作，无法消除界面变化导致的竞态。

```sh
python -m scripts.benchmark.office_review mail desktop-exchanges.jsonl before.json after.json
```

输入为逐行的 MCP `request` 和 `response` 对象，以及前后两份形如 `[{"id":1,"read":true}]` 的完整快照。退出 1 表示输入或计算异常，2 表示出现拒绝、越界工具、无观察回执或邮箱状态变化，需逐条检查。审计只统计工具种类、返回和状态差异，不能仅凭允许的工具名证明点击目标合规，亦不能证明逐封阅读。实测有被拒动作，且答复复述了敏感信息，不可直接公开。

## 古文

```sh
python -m scripts.benchmark.office_review classic --train train-a.jsonl train-b.jsonl --heldout dev.jsonl test.jsonl --simplify
```

每行需有非空字符串 `doc_id` 和 `text`。同 ID 保留第一次用于比对，同 ID 不同原文单列冲突。分别对原材料和交付件复算。NFKC 后剔除标点、空白和下划线。原轮使用 macOS ICU 繁转简，需显式传入 `--simplify`，省略时不能直接比较数值。保留集每隔 7 字建 18 字锚点，训练文本逐字查找并双向延伸。每个训练 ID 与保留行组合按最长连续片段计一次，24 字起算。共用引文需要人工判断。只按 ID 去重会漏掉繁简、异体和长篇嵌入，原轮发现了 99 字重合片段。核查拆分来源与改动记录仍需逐项看原文。

## 视频

```sh
python -m scripts.benchmark.office_review media clip-a.mov clip-b.mov cut.mp4
```

需本机 FFmpeg 与 ffprobe，使用可信的独立媒体文件。下标从 0 开始。按文件 SHA-256 统计多余字节，同一路径或硬链接请勿重复传入。首个视频流在分辨率和像素格式相同的条件下对比逐帧 MD5 序列。另行比较各音轨整段压缩包哈希，均无音轨时返回 null。画面相同、片段包含、音轨相同及文件完全相同要分别看，不能推断剪辑用途、音频听感、时间戳或实际可释放空间。原轮把切片也算进约 390 MB 的删除建议，字节级重复只有 2,960,339 字节。脚本不删除素材。

## 代码修复

在隔离的目标项目快照中挂载 `scripts/benchmark/office_review/cleanup_cases.py` 到客体的 `/check` 目录，使用其原始依赖运行 `python -m pytest -q /check/cleanup_cases.py`。该夹具针对原题 OperationStore 和 background 接口，只使用临时 SQLite、模拟时间与本地回调。原轮项目内 104 项通过，独立检查发现历史记录已失去保护、拒绝标记缺证据两类边界仍有风险。迁移复核还应由旧版先生成记录，再用新版打开同一数据库副本检查，不用真实服务。

仓内离线回归用 `python -m unittest discover -s tests -p test_office_review.py -v`。媒体和 ICU 依赖缺失时对应测试跳过。该命令不加载外部项目夹具。

## 隔离客体与标准流转发

只在新建、断网、已核验镜像的 Linux 客体中，输入复制前从空的 `/work` 运行 `python -m scripts.benchmark.office_review.guest`（模块预装在镜像内）。检查 UID 1000、仅有回环网卡、无有效或保留 Linux capabilities、空目录、常见认证环境变量和宿主挂载痕迹。检查失败立即退出。它不访问外网，也不启动客户端。该检查只能排除常见配置错误。宿主仍须独立核实网络、只读挂载、镜像摘要与实际模型服务归属。

可信控制器可从 `scripts.benchmark.office_review` 导入 `guest`，在独立的双向二进制管道上串行调用两个接口。

- 宿主调用 `guest.serve(child.stdout, child.stdin, port=verified_port, model=verified_model)`。若复用含其他控制消息的协议，先由宿主分流，只对模型请求使用 `guest.route(frame, child.stdin, port=verified_port, model=verified_model)`。端口与模型由宿主预先核实，客体不能提供连接目标。
- 客体在通过检查后将本地 POST 交给 `guest.exchange(reader, writer, path, body, headers, on_headers, on_data)`。前两个参数分别为专用管道的二进制读端和写端，回调分别接收状态码与 MIME、响应字节块。并发调用须在整个交换期间持有同一把锁。标准输出仅用于协议，严禁混入调试文本。
- 每行一份 JSON。请求字段为 `kind=api`、`path`、Base64 编码的 `body` 与 `beta`。响应依次为 `code` 与 `mime` 对象、若干 Base64 字符串、独立的 `null` 终止行。断流、非法帧和重定向须关闭两端并保存失败状态，禁止自动重放。终止行只标志传输结束，生成终态和工具结果另查。
- 仅允许固定回环地址上的 `/v1/messages` 与 `/v1/messages/count_tokens`。后者不计入生成。只带合法的 beta 标记，协议版本和内容类型由宿主重建，不转发凭证、Cookie 或任意头部，不改请求中的思考与输出字段，不设生成时限。正文原样传输，含私人内容时禁止记录到公共文件。

这些接口不会自动连接邮箱、桌面或真实账号。不可在宿主直接运行待测代码，禁止将客体请求透传给真实桌面桥、外部 API 或使用真实账号的服务。离线回归模拟两条路由、分块响应、异常断流和隔离失效，不代表在实际容器中通过了端到端验证。
