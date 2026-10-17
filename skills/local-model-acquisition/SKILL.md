---
name: local-model-acquisition
description: Download, resume, verify, merge, import, and identify large local LLM weight artifacts from model hubs, especially sharded GGUF models for Ollama or llama.cpp. Use when exact release, quantization, disk headroom, and runtime identity matter; not for ordinary package installation.
---

# Local Model Acquisition

Acquire the exact model the user requested and leave enough evidence to prove what the runtime loaded.

## Workflow

1. Resolve the artifact contract before downloading:
   - exact repository and release or revision;
   - model family and variant;
   - quantization, file format, and shard directory;
   - intended runtime and required conversion or merge tools.
2. Check current official/model-host documentation because releases, filenames, and runtime support change. Do not silently substitute a preview, newer release, different quantization, or similarly named runtime tag.
3. Preflight both memory and peak disk use. Peak disk can include downloaded shards, partial/cache files, the merged artifact, and runtime-imported copies at the same time.
4. Download with an explicit file pattern and a resumable tool. Preserve the resolved revision and file list.
5. Verify shard completeness before merging. For GGUF split files, use [scripts/inspect_gguf_shards.py](scripts/inspect_gguf_shards.py).
6. Merge into a new explicit path, import it into the chosen runtime, and run a short sanity request.
7. Prove identity through the full chain: source revision -> artifact manifest -> merged file -> runtime tag/digest -> loaded model readback.
8. Remove old weights, shards, caches, or temporary files only when the user authorizes cleanup and the replacement has been verified. Resolve every destructive target explicitly.

## Important decisions

- A friendly model tag is not identity evidence. Tags can be overwritten or point at an older blob.
- A successful download is not a successful merge, import, load, or inference. Record each state separately.
- Do not add a chat template from memory. Use the model card or runtime metadata; a wrong template can look like a weak model.
- Do not configure the advertised maximum context merely because the model supports it. Runtime memory and practical-context testing are separate work.
- Keep source shards until the merged artifact has a valid size, the runtime can load it, and the identity record is saved.
- If a merge requires both the shards and merged output on one volume, budget for both. For very large models, temporary duplication is often the real disk-space failure.

## Resources

- For Hugging Face split GGUF download, merge, and Ollama import, read [references/sharded-gguf.md](references/sharded-gguf.md).
- Before replacing or deleting any model, read [references/identity-and-cleanup.md](references/identity-and-cleanup.md).

## Expected handoff

Leave a compact acquisition record containing the source URL/revision, selected files, total bytes, quantization, merge command, merged path/hash when feasible, runtime tag/digest, sanity result, and remaining removable files.
