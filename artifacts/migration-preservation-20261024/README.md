# Migration preservation

`unborn-workspaces/` contains ordinary, diffable copies of six benchmark-generated workspaces that have Git metadata but no commit. The original workspaces and their `.git` directories were not changed. Dependencies and Git internals are omitted. Every preserved file is mapped to its original repository-relative path and SHA-256 in `unborn-workspaces-manifest.json`.

These are historical model outputs and evidence, not a newly accepted benchmark result.

The raw log listed in `large-logs-manifest.json` exceeds the Git host per-file limit. Its `.migration-backup.gz` sibling preserves every original byte; decompression SHA-256 was verified. The uncompressed original remains unchanged on the source Mac. On a replacement machine, decompress that sibling to the recorded original path only when that path is absent.

Saved Playwright observation files use a `playwright-evidence/` directory in the preservation copy. The manifest maps their original `.playwright-cli/` paths explicitly; the source workspace paths are unchanged.

One historical telemetry gzip was already truncated on the source machine: `runs/qwen38-mtp-q8-256k-20260827/raw/power/mactop-retry-20260827T143800Z.json.gz`. Its original bytes are preserved as found, and the decodable prefix was included in the credential scan. It is incomplete evidence, not a repaired or completed experiment.

`linked-evidence/` contains ordinary byte-exact copies of eight evidence files whose original paths were machine-specific absolute symlinks. `linked-evidence-manifest.json` records the original repository-relative evidence paths, source repository-relative targets, and content SHA-256. The original symlinks remain unchanged on the source Mac. Downloaded base-model metadata symlinks are not portable source and were excluded.
