#!/usr/bin/env python3
"""Refresh recursive SHA256 manifests for both Qwen3.8 delivery folders."""

import hashlib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DESTINATIONS = [
    ROOT / "artifacts/Qwen3.8-Q8完整评测",
    ROOT / "artifacts/Qwen3.8量化对比",
]


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


for destination in DESTINATIONS:
    manifest = destination / "数据与复现/SHA256SUMS.txt"
    files = [path for path in sorted(destination.rglob("*"), key=lambda item: str(item.relative_to(destination)))
             if path.is_file() and path != manifest]
    manifest.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"{digest(path)}  {path.relative_to(destination)}" for path in files]
    manifest.write_text("\n".join(lines) + "\n")
    print(f"{manifest}: {len(files)} files")
