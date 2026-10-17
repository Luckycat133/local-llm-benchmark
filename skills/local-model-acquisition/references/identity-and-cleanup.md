# Identity proof and cleanup

## Identity record

Capture enough of this chain to distinguish two similarly named releases:

1. model-host URL and resolved revision or commit;
2. model card release name and requested quantization;
3. selected filenames and sizes;
4. shard manifest and, when practical, SHA-256 hashes;
5. merged GGUF path, size, and hash;
6. runtime import command and resulting tag/digest;
7. runtime readback such as the Modelfile or loaded blob path;
8. a successful sanity request and runtime log timestamp.

When comparing benchmark runs, require the same digest or explicitly label the model change. Do not merge result files solely because their model tags match.

## Cleanup gate

Before proposing deletion, verify:

- the replacement loads without the source shards mounted;
- the runtime tag resolves to the intended blob;
- the acquisition record is saved outside the files being removed;
- no active process is reading the target files;
- the user actually asked to remove the old model or temporary data.

Prefer recoverable cleanup. List exact paths and sizes first. Remove only the resolved old tag, old merged file, superseded shards, or cache objects; never use a broad model root or wildcard as a destructive target.

After cleanup, run the same sanity request again and report what was removed and whether it is recoverable.
