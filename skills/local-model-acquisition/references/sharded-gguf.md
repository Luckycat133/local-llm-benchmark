# Sharded GGUF acquisition

Use this reference when a model is distributed as numbered GGUF shards.

## Preflight

Confirm:

- the repository name includes the intended release marker when releases are separate repositories;
- the quantization directory and filenames match the requested artifact;
- `hf`, `llama-gguf-split`, and the target runtime are available;
- the destination filesystem has enough peak free space.

A practical peak estimate is:

```text
downloaded shards
+ merged GGUF
+ partial/cache duplication
+ runtime import duplication, if the runtime copies blobs
+ system safety margin
```

Do not infer this from the final model size alone.

## Resumable download

Use task-specific variables rather than repurposing system variables:

```bash
export MODEL_HF_ROOT=/Volumes/Models/HuggingFace
hf download ORG/REPOSITORY \
  --revision REVISION \
  --include 'QUANT_DIRECTORY/*' \
  --local-dir "$MODEL_HF_ROOT/REPOSITORY"
```

Repeating `hf download` normally resumes or reuses completed files. Keep the repository, revision, include pattern, CLI version, and resolved local directory in the run record.

## Verify the shard set

```bash
python3 scripts/inspect_gguf_shards.py \
  /absolute/path/to/QUANT_DIRECTORY \
  --pattern '*.gguf' \
  --output /absolute/path/to/shards-manifest.json
```

The script fails if shard totals disagree, a sequence number is absent, or multiple files claim the same sequence number. `--hash` adds SHA-256 hashes but can take a long time for hundred-gigabyte models.

## Merge

Point `llama-gguf-split --merge` at shard 1 and write to a new path:

```bash
llama-gguf-split --merge \
  /absolute/path/MODEL-00001-of-00005.gguf \
  /absolute/path/MODEL-merged.gguf
```

After merging, compare the merged byte size with the shard total and inspect it with a current llama.cpp GGUF utility when available. Do not overwrite a shard or an existing known-good model.

## Ollama import

Use an explicit absolute path in a dedicated Modelfile:

```text
FROM /absolute/path/MODEL-merged.gguf
PARAMETER num_ctx 131072
```

Only add a custom `TEMPLATE` or stop tokens when they are sourced from the model card or known-good runtime metadata.

```bash
ollama create local-model:quant -f /absolute/path/Modelfile
ollama show local-model:quant --modelfile
ollama run local-model:quant 'Reply with the model family and solve 19 × 23.'
```

The sanity prompt checks that the model loads and produces a coherent response. It does not establish benchmark quality or the maximum usable context.
