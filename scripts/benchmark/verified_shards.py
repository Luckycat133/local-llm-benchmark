#!/usr/bin/env python3
"""Pinned public Hugging Face files. Offline plan by default, explicit download only."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import urllib.request

if __package__:
    from . import benchmark_io as io
else:
    import benchmark_io as io


STEP = 64 * 1024 * 1024
BLOCK = 4 * 1024 * 1024
WEIGHTS = (".safetensors", ".gguf", ".bin")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def label(name):
    require(isinstance(name, str) and re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", name),
            "expected a single safe directory or filename")
    return name


def models(raw, directory=None):
    rows = raw if isinstance(raw, list) else [raw]
    require(rows and (not directory or len(rows) == 1), "one --directory per single manifest")
    unique = set()
    result = []
    for row in rows:
        repo, rev = row["repo"], row["revision"]
        require(isinstance(repo, str) and len(repo.split("/")) == 2, "expected owner/repo")
        for component in repo.split("/"):
            label(component)
        require(isinstance(rev, str) and re.fullmatch("[a-f0-9]{40}", rev), "pin a commit SHA")
        dest = label(directory or row["directory"])
        require(dest.lower() not in unique, "duplicate directory")
        unique.add(dest.lower())
        names = {"acquisition.json"}
        files = []
        groups = {}
        for item in row["files"]:
            name = item["name"]
            if name != ".gitattributes":
                label(name)
            require(name.lower() not in names, "reserved or duplicate filename")
            names.add(name.lower())
            size = item["bytes"]
            require(type(size) is int and size >= 0, "invalid size")
            sha = item.get("sha256")
            if sha is not None:
                require(re.fullmatch("[a-f0-9]{64}", sha), "invalid SHA256")
                digest = {"sha256": sha}
            else:
                require(not name.lower().endswith(WEIGHTS), "weight requires SHA256")
                require(re.fullmatch("[a-f0-9]{40}", item.get("blobId") or ""), "missing Git blob ID")
                digest = {"blobId": item["blobId"]}
            if name.lower().endswith(WEIGHTS):
                require(size > 0, "empty weight")
            match = re.fullmatch(r"(.+)-(\d+)-of-(\d+)\.(safetensors|gguf|bin)", name)
            if match:
                prefix, index, total, suffix = match.groups()
                indices = groups.setdefault((prefix, suffix), [])
                indices.append((int(index), int(total)))
            files.append(dict(name=name, bytes=size, **digest))
        require(isinstance(row["files"], list) and files, "empty manifest")
        for group in groups.values():
            require(sorted(group) == [(i + 1, len(group)) for i in range(len(group))],
                    "incomplete or inconsistent numbered shard set")
        result.append(dict(repo=repo, revision=rev, directory=dest, files=files))
    return result


def size_of(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return 0
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "unsafe staging file")
    return info.st_size


def verify(path, item):
    require(path.is_file() and not path.is_symlink(), "missing or linked file " + item["name"])
    info = path.stat()
    require(info.st_size == item["bytes"], "size mismatch " + item["name"])
    sha = hashlib.sha256()
    blob = hashlib.sha1(f"blob {info.st_size}\0".encode()) if "blobId" in item else None
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(BLOCK), b""):
            sha.update(chunk)
            if blob is not None:
                blob.update(chunk)
    digest = sha.hexdigest()
    require(blob.hexdigest() == item["blobId"] if blob else digest == item["sha256"],
            "hash mismatch " + item["name"])
    return {**item, "verified_sha256": digest, "mtime_ns": info.st_mtime_ns, "ctime_ns": info.st_ctime_ns}


def resume_file(path, model, item):
    start = size_of(path)
    total = item["bytes"]
    require(start <= total, "oversized partial")
    url = f"https://huggingface.co/{model['repo']}/resolve/{model['revision']}/{item['name']}"
    fd = os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "ab") as out:
        while start < total:
            end = min(start + STEP, total) - 1
            req = urllib.request.Request(url, headers={"Range": f"bytes={start}-{end}",
                                                       "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=60) as reply:
                require(reply.geturl().startswith("https://"), "insecure redirect")
                require(reply.headers.get("Content-Encoding", "identity") == "identity",
                        "unexpected transfer encoding")
                if reply.status == 206:
                    require(reply.headers.get("Content-Range") == f"bytes {start}-{end}/{total}",
                            "invalid Content-Range")
                else:
                    require(reply.status == 200 and start == 0 and end == total - 1,
                            "range request ignored")
                while start <= end:
                    data = reply.read(min(BLOCK, end - start + 1))
                    require(data and len(data) <= end - start + 1, "incomplete range")
                    start += out.write(data)
                require(not reply.read(1), "oversized response")
                out.flush()
                os.fsync(fd)


def process(model, root, download=False):
    dest = root / model["directory"]
    require(not dest.is_symlink(), "linked destination")
    new = download and not dest.exists()
    work = dest
    if new:
        fingerprint = hashlib.sha256(json.dumps(model, sort_keys=True).encode()).hexdigest()
        work = root / (".partial-" + fingerprint)
        require(not work.is_symlink(), "linked staging directory")
        work.mkdir(mode=0o700, exist_ok=True)
        allowed = {item["name"] for item in model["files"]} | {"acquisition.json"}
        require(all(p.name in allowed for p in work.iterdir()), "unexpected staging contents")
        missing = sum(item["bytes"] - size_of(work / item["name"]) for item in model["files"])
        require(shutil.disk_usage(work).free >= missing, "insufficient space for remaining bytes")
    require(work.is_dir(), "missing model directory")
    weights, metadata = [], []
    for item in model["files"]:
        path = work / item["name"]
        if new:
            resume_file(path, model, item)
        entry = verify(path, item)
        (weights if item["name"].lower().endswith(WEIGHTS) else metadata).append(entry)
    receipt = dict(repo=model["repo"], revision=model["revision"], files=weights, metadata=metadata,
                   metadata_sha256={x["name"]: x["verified_sha256"] for x in metadata},
                   total_bytes=sum(x["bytes"] for x in weights), verified_at=io.utc_now(),
                   complete=True, sha256_verified=True, scope="manifest_only")
    if new:
        io.atomic_json(work / "acquisition.json", receipt)
        require(not dest.exists() and not dest.is_symlink(), "destination appeared")
        work.rename(dest)
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--directory", help="single-model destination name, e.g. when no directory field")
    parser.add_argument("--library", type=Path, help="explicit existing model root for verify or download")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--verify", action="store_true", help="offline read-only verification")
    actions.add_argument("--download", action="store_true", help="authorize fetching all listed files")
    args = parser.parse_args(argv)
    entries = models(io.read_json(args.manifest), args.directory)
    if not (args.download or args.verify):
        for row in entries:
            print(json.dumps({"action": "offline_plan", **row,
                              "total_bytes": sum(x["bytes"] for x in row["files"])}))
        return 0
    require(args.library and args.library.is_dir(), "provide an existing --library")
    if args.download:
        with (args.library / ".verified-shards.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            for row in entries:
                print(json.dumps(process(row, args.library, download=True)), flush=True)
    else:
        for row in entries:
            print(json.dumps(process(row, args.library)), flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, TypeError, KeyError, OSError) as exc:
        sys.exit(str(exc) if isinstance(exc, ValueError) else type(exc).__name__)
