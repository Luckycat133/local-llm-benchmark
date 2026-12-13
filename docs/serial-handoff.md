# 串行接力和退出通知

`scripts/benchmark/serial_handoff.py` 在前一个前台命令退出且终态凭据匹配后，立即执行下一项。它不扫描 GPU、不替换模型、不修改测试参数，也不设总时限。任务本身仍负责核对模型、资源、真实请求和原始证据。运行前按仓库规则核查已有进程、模型与任务锁。只执行自己审查过的本地计划。

## 离线试用

从仓库根目录执行。下例用含 psutil 的 Python 3.12 虚拟环境，子任务只写两份模拟凭据，不访问模型或网络。没有 psutil 时换用已安装该包的独立环境即可。

```sh
demo="$(mktemp -d)"
cd "$demo"
cat > plan.json <<'JSON'
[
  {
    "id": "first",
    "run": ["python3", "-c", "import json; json.dump(dict(status='generated'),open('a.json','x'))"],
    "receipt": "a.json",
    "expect": {"status": "generated"}
  },
  {
    "id": "second",
    "run": ["python3", "-c", "import json; json.dump(dict(status='ready'),open('b.json','x'))"],
    "receipt": "b.json",
    "expect": {"status": "ready"}
  }
]
JSON
cd -
python_bin="$PWD/.venv-qwen4-omlx/bin/python"
driver="$PWD/scripts/benchmark/serial_handoff.py"
(cd "$demo" && "$python_bin" "$driver" run plan.json --dir queue)
(cd "$demo" && "$python_bin" "$driver" run plan.json --dir queue --resume)
```

首次输出一条 `review_pending`，第二次不再派发、不再发出同一通知。查看 `$demo/queue/events.jsonl` 可核对两次启动。正式运行建议将计划和接力证据放在 Git 忽略的 `runs/` 下，各自使用独立目录。所有相对路径均按调用时的工作目录解析。

## 正式运行和恢复

- 每项用唯一的 `id` 和独立的 `receipt`。若任务已有专属终态 JSON，直接引用它。`expect` 对顶层字段逐项比对，例如前端可指定 `{"status":"completed_pending_visual_and_interaction_review","projects":["01-threejs-ocean"]}`。为每个 run 选择唯一的路径，条件应尽量包含项目、配置摘要或 run ID。已有匹配凭据视为完成，即使是首次接管也跳过。凭据只读，摘要保存在接力目录。结果、评分与验收仍需独立核查。
- `run` 和可选的 `resume` 均为非交互前台命令的完整参数数组。恢复命令需使用同一 run ID 并带实际驱动的 `--resume` 及全部原配置。不得将自行脱离前台的派发器作为任务，不得把自动重建结果的命令当作恢复命令。先核实残留请求、进程与原始证据，再用原计划和原接力目录加 `--resume`。若未提供安全的恢复命令，接力程序遇到未完成旧任务会停止。
- 接力目录的排他锁和工作目录下的 `runs/.serial-handoff.lock` 覆盖整个运行期。多个工作目录须用 `--lock` 指向同一把协调锁。子任务继承锁描述符，避免控制器意外退出后另一份接力立即发车。不要将子任务自己会再次获取的锁当成协调锁。其他未使用此协议的进程不受控制。
- SIGINT、SIGTERM 只要求暂停后续派发，当前前台子任务继续到退出。子任务退出非零或缺少匹配终态均停止。非零退出却留下成功凭据、已确认的凭据变动或丢失、计划或工作目录变更，均需人工对账。保留原目录，不删锁、不改结果，必要时用新目录和经核实的剩余计划接管。
- 通知消费端只选一个来源。直接等待 `run` 的终态输出，或在本机订阅 `terminal.json` 的原子替换。相同终态去重，失败按任务和尝试编号区分。上层同时检查退出码及标准错误，以发现计划解析、权限和落盘失败。锁冲突返回 2，不重复派发。事件只有状态、任务 ID 等元数据，不附带命令行和生成内容。各次 `*.log` 留在本机，禁止把整个接力目录公开。

## 接管已有进程的退出事件

已启动且没有通知通道的控制器，可以单独观察。读取启动时保存的 PID 和完整精度的 `psutil.Process(pid).create_time()`，例如接力目录 `controller.json` 中的 `controller_pid` 与 `controller_birth`。不要在事后仅凭 PID 补填出生时间。

```sh
"$python_bin" "$driver" watch "$pid" "$birth" --dir "runs/watch-$pid-$birth"
```

macOS 使用 kqueue NOTE_EXIT，Linux 使用 pidfd。注册前后都核对身份，避免 PID 复用。进程已退出或身份不匹配时返回 `original_absent`。观察目录按目标单独建立，同一目录重复订阅不重发。观察器退出不会终止任务。观察结果只证明原进程不在，须再核实实际终态和凭据。不要同时把接力结果和观察器事件接到同一个通知入口。

## 这轮避免重复踩坑的改动

- 枚举无关进程的 `proc_cmdline` 曾抛出 `SystemError` 并中断矩阵。这里只按指定 PID 查询创建时间和状态，身份不可核实时停止派发。
- kqueue 通过 `contextlib.closing` 关闭，避免部分 Python 环境的上下文管理器差异。无需定时唤醒模型。
- 客户端退出、阶段生成完成、人工验收通过分开记录。退出观察器不负责自动重试。遇到旧任务中断先按原始请求和产物判断是否已有成品。

离线回归命令为 `"$python_bin" -B -m unittest discover -s tests -p test_serial_handoff.py`。在没有 psutil 的环境，身份查询和内核事件实测会跳过。
