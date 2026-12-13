# 固定版本的分片续传与离线校验

`scripts/benchmark/verified_shards.py` 接收单个清单对象或对象数组。默认仅在本地检查清单，打印文件、版本与字节预算，不联网、不创建目录、不加载模型。校验 GGUF 目录中已有的编号分片，仍可直接使用 [inspect_gguf_shards.py](../skills/local-model-acquisition/scripts/inspect_gguf_shards.py)。新脚本覆盖 MLX 权重和配套元数据的清单校验与断点接续。

## 离线示例

示例使用虚构仓库和 3 字节假文件，仅供计划与测试。真实清单应从已核实的指定仓库版本取得。清单中的每一项都参与操作，先删去未授权或无关条目。

```json
{
  "repo": "example/demo",
  "revision": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "directory": "demo",
  "files": [
    {
      "name": "model.safetensors",
      "bytes": 3,
      "sha256": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    }
  ]
}
```

从仓库根目录执行，`$manifest` 指向本地 JSON 文件。只读验收需要现有目录 `$MODEL_HF_ROOT/demo`。

```sh
python3 scripts/benchmark/verified_shards.py --manifest "$manifest"
python3 scripts/benchmark/verified_shards.py --manifest "$manifest" --library "$MODEL_HF_ROOT" --verify
python3 -B -m unittest discover -s tests -p test_verified_shards.py
```

- 要求 40 位提交 SHA，不能使用移动分支。文件名只接受仓库顶层的安全名称。单模型旧计划缺少 `directory` 时，可以传 `--directory demo-v2`（请使用英文字母、数字、下划线、句点和连字符）。历史计划中的目标绝对路径、下载状态、授权字段等均不生效。
- 权重需要独立 SHA256 和字节数，其他文件接受 SHA256 或 Git `blobId`。编号分片须从 1 连续到声明的总数。脚本不会推测未列出的模型配置或 tokenizer，也不执行模型仓库代码。清单只含权重时，即便全部通过，仍需独立核对运行所需文件。
- `--verify` 重新读取所列文件并计算摘要，不信任旧收据。输出的 `scope=manifest_only` 仅证明清单内的字节匹配。运行时加载的目录、模型身份和实际推理仍需另外确认。

## 授权下载和中断处理

只有用户明确批准这批仓库、版本、文件及空间占用后，才在只读验收命令中把 `--verify` 换成 `--download`。现有模型目录只校验，不补写、不替换。新模型在同一卷的隐藏临时目录暂存，完成后写入 `acquisition.json` 并整体改名。开始前检查剩余空间，另为缓存、运行时导入或后续合并预留余量。公开 Hugging Face 端点使用 HTTPS，不读取账户令牌。

同一模型库采用排他锁。每次最多请求 64 MiB，严格核对 HTTP 206 的 `Content-Range`、文件长度与最终散列。网络中断后重新执行同一授权命令即可从临时文件实际长度接续。服务端忽略范围时仅接受从零开始、刚好覆盖整文件的一次 HTTP 200。

若 SHA256 失败，保留临时文件和原模型，核对来源后选择新的目录名重新获取。脚本不会自行删除损坏文件、清理缓存或改写既有结果。离线回归使用模拟 HTTP 响应，覆盖短读续传、错误范围、摘要错误、缺片、Git blob 和既有目录保护。
