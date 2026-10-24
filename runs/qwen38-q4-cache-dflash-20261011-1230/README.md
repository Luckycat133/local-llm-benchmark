# Ollama Q4 cache repair and DFlash verification

Status: cache repair activated after user-authorized pause; 128K cache recovery and 8K DFlash pair verified. Original client resumed and is processing its preserved conversation. Additional 64K comparison cancelled by the user; task automation paused. See RESULT_CN.md for current evidence.

The user has cancelled additional comparison work. Heartbeat `ollama-dflash` is PAUSED and will no longer check or launch tests. The active repaired runtime and original user conversation remain running. Original-client natural tool-call responses and tool continuations are now verified during the user-authorized read-only configuration audit; the overall user turn remains active. This does not reopen automatic checks.

## Original verified configuration

- Ollama 0.40.2, bundled llama.cpp b11351 / build `631109b34`.
- Qwen3.8 27B heretic IQ4_NL, manifest `e4e69ea8b05ba852a8ca41b050274fa0552a5c648f1c53825c3820b94bfb3d22`.
- Main GGUF `7c443c8910022bc6a11ce0dce1a0157f46df10f7f8030119fb82603dbf836bb7`.
- Existing DFlash2 Q8_0 draft `16dacbc25934e4dc6ea9523313db43e924b8a81e298d18c2a38e0f52b86e79ad`, five proposed tokens.
- Context 262144; concurrency 1; batch/ubatch 2048; Flash Attention auto; f16 KV.
- Production sampling remains temperature 0.7, top_k 20, top_p 0.95.
- Auto-compaction override remains absent, using the client's official default.

## Evidence and candidate repair

The original running prompt-cache limit was 8192 MiB. Actual snapshots of 14319 MiB and larger have been skipped. Its default five-minute model keep-alive also loses all in-memory state after unloading. Launchd is now configured for 32768 MiB and `OLLAMA_KEEP_ALIVE=-1`, including narrow login agents. These settings are now verified active after the authorized restart.

The relay folds later system-role messages into the top-level system field to work around the original template's role-position rejection. Its live telemetry shows the number folded increasing from seven to eight. Request 15671 then had 192021 input tokens, a common prefix ending at 37787, and no usable checkpoint: the earliest checkpoint was 37788. The runtime logged full prompt reprocessing. The sanitized evidence is retained alongside this file.

The candidate template accepts later system turns in chronological order. The relay opts into that behavior only for an explicitly verified marked template. It refuses an incompatible existing relay without terminating it. Unpatched models retain their compatibility behavior.

An independent copy of the original GGUF has been patched only within its existing 8952-byte chat-template metadata string. Full-file comparison and SHA-256 checks confirmed all bytes outside that range are identical. The original blob remains unchanged. See `candidate-identity.json` and both saved templates.

Offline tests cover normal tools/thinking/vision rendering parity, added-system prefix stability, model opt-in isolation, invalid metadata responses, and refusal to kill an incompatible relay. A provider regression assertion keeps the compaction override empty.

## Acceptance status

1. User authorized pause and direct switch; original Claude was paused and has now resumed into the repaired runtime. Natural tool-call responses and actual prefix-cache reuse have now been observed; the user turn remains active, and automatic checks stay cancelled.
2. Candidate registered, metadata identity and parameters read back; original tensor bytes and model backup preserved.
3. Actual 32768 MiB cache and keep-alive -1 verified after restart.
4. 128K append/system and conversation-switch recovery verified: all four canaries passed and >8GiB RAM snapshot saved and restored. Real tool call passed.
5. 8K OFF/ON/ON/OFF pair verified with equal output and independent scores. 64K was cancelled by the user and was not executed.
6. Stable q4 alias and matching relay activated; original client has an actual new connection and runtime request. See RESULT_CN.md for evidence and limits.

The scripts never resume historical paused MLX experiments. Cached continuation and cache restoration are in-memory behaviors; no disk persistence across process restarts is claimed.

## Primary references

- [Ollama memory residency and keep-alive](https://docs.ollama.com/faq#how-do-i-keep-a-model-loaded-in-memory-or-make-it-unload-immediately)
- [Ollama v0.40.2 Anthropic message conversion](https://github.com/ollama/ollama/blob/v0.40.2/anthropic/anthropic.go#L328-L358)
- [llama.cpp b11351 timing fields](https://github.com/ggml-org/llama.cpp/blob/b11351/tools/server/server-common.cpp#L84-L101)

## Additional interactive configuration

Persistent launch environment now pins parallel requests and loaded model count to 1. The current daemon was not restarted; it already runs np1, and the new loaded-model cap applies at the next natural Ollama app startup. Flash Attention, full Metal offload, 32GiB prompt cache and unlimited residency are already active. KV remains f16, batch/threads remain official auto. See RESULT_CN.md for real task timings and draft acceptance; no additional benchmark or automation was launched.
