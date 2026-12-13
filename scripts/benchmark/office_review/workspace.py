"""Stage only approved regular files, with no links back to the original."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checked_path(root, name):
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or not path.parts or str(path) != name:
        raise ValueError("invalid relative path")
    current = root
    for part in path.parts:
        current /= part
        if current.is_symlink():
            raise ValueError("links are not inputs")
    return current


def materialize(source, manifest, dest=None):
    """Use on a trusted, quiescent snapshot before handing it to the guest."""
    root = source.resolve(strict=True)
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    if not root.is_dir() or not isinstance(entries, list) or not entries:
        raise ValueError("invalid source or manifest")
    files = {}
    for record in entries:
        name = record["path"]
        path = checked_path(root, name)
        if path in files or not stat.S_ISREG(path.stat().st_mode):
            raise ValueError("input not unique or regular")
        if not re.fullmatch("[0-9a-f]{64}", record["sha256"]):
            raise ValueError("invalid digest")
        if record["sha256"] != digest(path):
            raise ValueError("input mismatch")
        files[path] = record
    if dest is not None:
        if dest.resolve().is_relative_to(root):
            raise ValueError("destination overlaps input")
        dest.mkdir(mode=0o700, exist_ok=False)
        try:
            for src, rec in files.items():
                target = dest / rec["path"]
                target.parent.mkdir(parents=True, exist_ok=True)
                with src.open("rb") as inp, target.open("xb") as out:
                    shutil.copyfileobj(inp, out)
                target.chmod(0o400)
                if digest(target) != rec["sha256"]:
                    raise ValueError("copy mismatch")
        except BaseException:
            shutil.rmtree(dest)
            raise
    return {"files_verified": len(files), "staged": dest is not None}
