#!/usr/bin/env python3
"""Validate a numbered GGUF shard set and emit a manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


SHARD_RE = re.compile(r"-(\d+)-of-(\d+)\.gguf$", re.IGNORECASE)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--pattern", default="*.gguf")
    parser.add_argument("--hash", action="store_true", dest="with_hash")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    directory = args.directory.expanduser().resolve()
    candidates = sorted(path for path in directory.glob(args.pattern) if path.is_file())
    parsed: list[tuple[int, int, Path]] = []
    ignored: list[str] = []
    for path in candidates:
        match = SHARD_RE.search(path.name)
        if match:
            parsed.append((int(match.group(1)), int(match.group(2)), path))
        else:
            ignored.append(path.name)

    errors: list[str] = []
    if not parsed:
        errors.append("no numbered GGUF shards matched")

    totals = sorted({total for _, total, _ in parsed})
    if len(totals) > 1:
        errors.append(f"inconsistent shard totals: {totals}")
    expected_total = totals[0] if len(totals) == 1 else 0

    by_index: dict[int, list[Path]] = {}
    for index, _, path in parsed:
        by_index.setdefault(index, []).append(path)
    duplicates = {index: [p.name for p in paths] for index, paths in by_index.items() if len(paths) > 1}
    if duplicates:
        errors.append(f"duplicate shard indices: {sorted(duplicates)}")

    missing = [index for index in range(1, expected_total + 1) if index not in by_index]
    if missing:
        errors.append(f"missing shard indices: {missing}")
    out_of_range = sorted(index for index in by_index if index < 1 or index > expected_total)
    if out_of_range:
        errors.append(f"out-of-range shard indices: {out_of_range}")

    files = []
    for index, total, path in sorted(parsed):
        item = {
            "index": index,
            "total": total,
            "name": path.name,
            "path": str(path),
            "bytes": path.stat().st_size,
        }
        if args.with_hash:
            item["sha256"] = sha256_file(path)
        files.append(item)

    manifest = {
        "schema_version": 1,
        "directory": str(directory),
        "pattern": args.pattern,
        "complete": not errors,
        "expected_shards": expected_total,
        "found_shards": len(parsed),
        "missing_indices": missing,
        "ignored_files": ignored,
        "total_bytes": sum(item["bytes"] for item in files),
        "files": files,
        "errors": errors,
    }
    payload = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    sys.stdout.write(payload)
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
