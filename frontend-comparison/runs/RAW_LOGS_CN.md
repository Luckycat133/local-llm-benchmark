# 原始日志存储说明

为减小评测目录体积，大型原始文本日志使用 gzip 无损压缩保存：

- `claude.stream.jsonl.gz`：Claude Code 完整事件流
- `resources.jsonl.gz`：系统资源采样
- `mactop.json.gz`：mactop 原始采样
- 其他大型 `.log.gz`：服务端或运行日志

评分、运行摘要、截图、提示词和视频素材保持可直接查看，不受影响。

如需重新分析某个原始文件，可在对应运行目录执行：

```bash
gzip -dk claude.stream.jsonl.gz
```

`-k` 会保留压缩包，并生成原始文件。分析结束后可删除解压出的副本。

隔离工作区中的 `node_modules` 不作为评测产出保存；需要重新运行网页项目时，在对应工作区按锁文件重新安装依赖即可。
