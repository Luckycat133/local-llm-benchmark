"""Shared, standard-library-only evidence I/O for benchmark runners."""
from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
import os
import re
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Any, TextIO


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def read_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def iter_json_lines(path: Path) -> Iterator[Any]:
    if not path.exists():
        return
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                with suppress(json.JSONDecodeError):
                    yield json.loads(line)


def read_jsonl(path: Path) -> list[Any]:
    return list(iter_json_lines(path))


def has_case_event(results: Path, case_id: str, event: str) -> bool:
    return any(
        row.get("event") == event and row.get("case_id") == case_id
        for row in iter_json_lines(results)
    )


def write_gzip(path: Path, text: str) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = text.encode("utf-8")
    with gzip.open(path, "wb", compresslevel=6) as handle:
        handle.write(payload)
    return {
        "path": str(path),
        "sha256": hashlib.sha256(payload).hexdigest(),
        "bytes": len(payload),
        "compressed_bytes": path.stat().st_size,
    }


@contextmanager
def _atomic_text(path: Path) -> Iterator[TextIO]:
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".benchmark-") as staging:
        temp = Path(staging) / path.name
        with temp.open("w", encoding="utf-8") as handle:
            yield handle
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with _atomic_text(path) as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)


def write_multimodal_json(path: Path, value: Any) -> None:
    """Preserve insertion order and the final newline used in multimodal run evidence."""
    with _atomic_text(path) as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def append_multimodal_event(path: Path, value: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False) + "\n")


def append_jsonl(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def run_command(command: list[str], timeout: float = 30) -> dict[str, Any]:
    try:
        completed = subprocess.run(
            command,
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
        return {
            "command": command,
            "returncode": completed.returncode,
            "stdout": completed.stdout.strip(),
            "stderr": completed.stderr.strip(),
        }
    except Exception as exc:  # diagnostic helper must not crash the run
        return {"command": command, "error": f"{type(exc).__name__}: {exc}"}


def swap_used_gib(stdout: str) -> float | None:
    match = re.search(r"used\s*=\s*([0-9.]+)([MG])", stdout)
    if not match:
        return None
    value = float(match.group(1))
    return value if match.group(2) == "G" else value / 1024


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
