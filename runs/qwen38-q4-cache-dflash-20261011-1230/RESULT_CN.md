# 已切换的缓存修复与 DFlash 实测

2026-10-11，原会话按用户授权暂停后已切换稳定 `qwen3.8-27b-heretic:q4`，并恢复原客户端。主权重所有 tensor bytes 未变，仅模板元数据变化，原配置保存为 `qwen3.8-27b-heretic:q4-before-cachefix-20261011`，原blob与原DFlash别名也保留。生产采样保持0.7/top_k20/top_p0.95、上下文262144，压缩覆盖为空；Prefill批量由Ollama官方算法自动选择，未强制覆盖。新relay按原顺序保留system消息，实际cache limit32768MiB、keep_alive=-1已从服务启动及加载状态确认。

真实128K缓存验收：首次131108冷输入；追加system之后复用131121，仅处理53；切换到B后再回A复用131187，仅处理54，最终回答耗时3.332秒。8394.866MiB快照成功保存（超过旧8192MiB限制），日志确认找到并恢复匹配前缀。四轮自然end_turn、实际usage及独立canary均通过；另真实工具调用echo_value(value=42)通过。

8K DFlash受控贪心复制诊断：四臂实际输入8186，输出320，冷KV0，OFF/ON/ON/OFF，独立32行核验4/4、输出SHA256一致、自然EOS、ON实际接受265/270草稿。生成速度中位18.7357→26.7603 token/s，1.4283倍；端到端1.08153倍（耗时减少约7.54%）。同原IQ4_NL tensor权重、Q8_0草稿、llama.cpp631109b34，实验批量2048、并发1、上下文262144、FA auto、f16 KV，每个新process独立预热。仅说明该固定贪心复制负载的净提速，不保证原长上下文编码任务的收益，也不作为正式采样质量评测。

原Claude PID99176已SIGCONT，新连接实际进入修复后runner95392/56578；最新只读检查已观察到约202040输入token预填完成、正在生成，尚未验证自然终态。用户明确不需要额外对照，64K对照已取消且未执行；任务专用自动化已暂停，不再自动检查或补测。已生效的缓存修复及当前用户会话保持运行。

证据：`../qwen38-q4-cache-recovery-20261011-1355/summary.json`、同目录runtime-cache-proof.json和tool-sanity.json；`../qwen38-q4-ollama-dflash-pair-20261011-1407/dflash-pair-driver-8192/pair/scorecard.json`及原始SSE/资源/日志。

## 当前真实会话与追加配置（2026-10-11）

原会话恢复后已产生自然工具调用终态，并继续收到工具结果；最新用户任务仍在执行。真实task0：202040冷输入、2766输出、Prefill1387.518秒、Decode4.94 token/s；DFlash实际接受1853/4560。后续task1321：复用202036输入token，仅新增1511，623输出、Prefill23.395秒、Decode3.99 token/s，接受407/1075，Claude元数据stop_reason=tool_use且后续tool_result存在。当前后续请求继续命中前缀。以上为真实用户任务的观测，无额外模型请求或OFF/ON对照，不能计算该任务相对关闭DFlash的净提速。

追加持久化OLLAMA_NUM_PARALLEL=1与OLLAMA_MAX_LOADED_MODELS=1，已验证launchctl启动环境和LaunchAgent；现有服务未重启，新增驻留限制要在Ollama下次自然启动时读取。实际GPU主66/66层、草稿6/6层，FA auto已开启，保留现有f16 KV、官方自动batch/threads、生产采样及官方压缩默认。未设置更低精度KV：当前机器内存充足，Q8 KV主要节省内存，不能直接保证当前长编码任务更快或相同质量。

官方依据：[Ollama0.40.2环境参数](https://github.com/ollama/ollama/blob/v0.40.2/envconfig/config.go#L258-L263)、[FA自动/GPU与线程自动配置](https://github.com/ollama/ollama/blob/v0.40.2/llm/llama_server.go#L369-L389)、[官方KV量化说明](https://docs.ollama.com/faq#how-can-i-set-the-quantization-type-for-the-k-v-cache)。定时任务继续PAUSED，64K对照继续取消。

## 16:37现场核对

Darkbloom尾单已自然完成，用量获协调器确认；重复正常stop成功，daemon与watchdog进程均退出，没有force或取消请求。Ollama/runner/relay与原Claude均保持原进程。当前用户新请求task2394复用203881输入token，仅新增处理1371；Darkbloom退出后，同一请求41.218秒内生成203token，窗口速率4.925token/s，仍在生成。这说明不能把之前全部慢速归因于Darkbloom，也尚未建立退出后净加速结论。保持官方压缩默认，不开启额外对照或自动化。
