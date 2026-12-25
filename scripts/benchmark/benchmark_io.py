"""Shared, standard-library-only evidence I/O for benchmark runners."""

from __future__ import annotations

import csv
import datetime as dt
import fcntl
import gzip
import hashlib
import json
import math
import os
import re
import subprocess
import tempfile
from collections.abc import Iterable, Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Any, TextIO

_SWAP_USED_RE = re.compile(r"used\s*=\s*(\d+(?:\.\d+)?)\s*([KMGT])")
_SWAP_GIB_SCALE = {
    "K": 1.0 / (1024.0 * 1024.0),
    "M": 1.0 / 1024.0,
    "G": 1.0,
    "T": 1024.0,
}


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def read_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def iter_json_lines(path: Path, *, strict: bool = False) -> Iterator[Any]:
    if not path.exists():
        return
    with path.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            if line.strip():
                try:
                    yield json.loads(line)
                except json.JSONDecodeError as exc:
                    if strict:
                        raise ValueError(f"Corrupt JSONL in {path}:{line_no}: {exc}") from exc
                    continue


def read_jsonl(path: Path, *, strict: bool = False) -> list[Any]:
    return list(iter_json_lines(path, strict=strict))


def has_case_event(results: Path, case_id: str, event: str, *, strict: bool = False) -> bool:
    return any(
        isinstance(row, dict) and row.get("event") == event and row.get("case_id") == case_id
        for row in iter_json_lines(results, strict=strict)
    )


def _fsync_dir(path: Path) -> None:
    with suppress(OSError, AttributeError):
        fd = os.open(path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def write_gzip(path: Path, text: str) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = text.encode("utf-8")
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".benchmark-") as staging:
        temp = Path(staging) / path.name
        with temp.open("wb") as raw_handle:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw_handle, compresslevel=6) as gz_handle:
                gz_handle.write(payload)
            raw_handle.flush()
            os.fsync(raw_handle.fileno())
        compressed_bytes = temp.stat().st_size
        os.replace(temp, path)
        _fsync_dir(path.parent)
    return {
        "path": str(path),
        "sha256": hashlib.sha256(payload).hexdigest(),
        "bytes": len(payload),
        "compressed_bytes": compressed_bytes,
    }


def read_gzip(path: Path) -> str:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return handle.read()


@contextmanager
def _atomic_text(path: Path) -> Iterator[TextIO]:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".benchmark-") as staging:
        temp = Path(staging) / path.name
        with temp.open("w", encoding="utf-8") as handle:
            yield handle
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
        _fsync_dir(path.parent)


def atomic_text(path: Path, content: str) -> None:
    with _atomic_text(path) as handle:
        handle.write(content)


def atomic_csv(
    path: Path,
    fieldnames: list[str],
    rows: Iterable[dict[str, Any]],
) -> None:
    with _atomic_text(path) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=fieldnames,
            extrasaction="ignore",
            lineterminator="\n",
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def atomic_json(path: Path, value: Any) -> None:
    with _atomic_text(path) as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)


def write_multimodal_json(path: Path, value: Any) -> None:
    """Preserve insertion order and the final newline used in run evidence."""
    with _atomic_text(path) as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


atomic_write_json = write_multimodal_json


_LOCKED_APPEND_MAX_RETRIES = 64


@contextmanager
def _locked_append(path: Path, *, use_flock: bool = True) -> Iterator[TextIO]:
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(_LOCKED_APPEND_MAX_RETRIES):
        with path.open("a", encoding="utf-8") as handle:
            if use_flock:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                # Re-verify the opened inode still matches the current directory entry
                # in case another process rotated or unlinked the file while waiting.
                if use_flock:
                    try:
                        current_stat = os.stat(path)
                        handle_stat = os.fstat(handle.fileno())
                        if (current_stat.st_dev, current_stat.st_ino) != (
                            handle_stat.st_dev,
                            handle_stat.st_ino,
                        ):
                            continue
                    except FileNotFoundError:
                        continue
                yield handle
                handle.flush()
                os.fsync(handle.fileno())
                return
            finally:
                if use_flock:
                    with suppress(OSError):
                        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    raise RuntimeError(
        f"Exceeded {_LOCKED_APPEND_MAX_RETRIES} retries acquiring stable inode lock for {path}"
    )


def append_multimodal_event(path: Path, value: dict[str, Any], *, use_flock: bool = True) -> None:
    with _locked_append(path, use_flock=use_flock) as handle:
        handle.write(json.dumps(value, ensure_ascii=False) + "\n")


def append_jsonl(path: Path, value: dict[str, Any], *, use_flock: bool = True) -> None:
    line = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    with _locked_append(path, use_flock=use_flock) as handle:
        handle.write(line + "\n")


def run_command(command: list[str], timeout: float = 30) -> dict[str, Any]:
    if not isinstance(command, (list, tuple)) or not command or any(not isinstance(arg, str) for arg in command):
        return {
            "command": command,
            "error": "ValueError: command must be a non-empty list of strings",
        }
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout <= 0:
        return {
            "command": list(command),
            "error": "ValueError: timeout must be a finite positive number",
        }
    try:
        completed = subprocess.run(
            list(command),
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
        return {
            "command": list(command),
            "returncode": completed.returncode,
            "stdout": completed.stdout.strip(),
            "stderr": completed.stderr.strip(),
        }
    except Exception as exc:  # diagnostic helper must not crash the run
        return {"command": list(command), "error": f"{type(exc).__name__}: {exc}"}


def swap_used_gib(stdout: str) -> float | None:
    if not isinstance(stdout, str):
        return None
    match = _SWAP_USED_RE.search(stdout)
    if not match:
        return None
    value = float(match.group(1))
    if not math.isfinite(value) or value < 0.0:
        return None
    return value * _SWAP_GIB_SCALE[match.group(2)]


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def stable_hash(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def safe_name(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", value)
    return "_" if cleaned in {"", ".", ".."} else cleaned


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
