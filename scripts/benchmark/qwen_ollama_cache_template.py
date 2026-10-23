"""Inspect a GGUF template; optionally patch an explicitly supplied independent copy.

Never opens the source for writing. No inference, model registration, or downloads.
The destination must already be a byte-identical regular copy, not a hard link.
"""

import argparse
import json
import os
import re
import stat
import struct
from dataclasses import asdict, dataclass
from pathlib import Path

from jinja2 import Environment


PATCH_MARKER = "CROUTER_QWEN_SYSTEM_ORDER_V1"
GUARD = re.compile(
    r"\{%\- if message\.role == \"system\" %\}\s*"
    r"\{%\- if not loop\.first %\}\s*"
    r"\{\{\- raise_exception\('System message must be at the beginning\.'\) \}\}\s*"
    r"\{%\- endif %\}"
)
REPLACEMENT = '''{%- if message.role == "system" %}
        {%- if not loop.first %}
            {{- '<|im_start|>system\\n' + render_content(message.content, false, true)|trim + '<|im_end|>\\n' }}
        {%- endif %}'''


def patch_template(original: str) -> str:
    """Preserve UTF-8 byte length and all branches except later system turns.

    Jinja's lexer removes only whitespace already discarded by whitespace-control
    tags. String literal contents are retained verbatim, unlike regex minification.
    A non-output comment pads the result to the original metadata string length.
    """
    if len(GUARD.findall(original)) != 1:
        raise ValueError("expected exactly one original Qwen system-position guard")
    modified = GUARD.sub(lambda _: REPLACEMENT, original, count=1)
    compact = "".join(value for _, _, value in Environment(keep_trailing_newline=True).lex(modified))
    padding = len(original.encode("utf-8")) - len(compact.encode("utf-8"))
    if padding < len(PATCH_MARKER) + 4:
        raise ValueError("insufficient discarded whitespace for an equal-length patch")
    patched = "{#" + PATCH_MARKER + " " * (padding - len(PATCH_MARKER) - 4) + "#}" + compact
    assert len(patched.encode("utf-8")) == len(original.encode("utf-8"))
    return patched


@dataclass(frozen=True)
class TemplateLocation:
    offset: int
    length: int
    value: str


def locate_template(stream) -> TemplateLocation:
    """Read little-endian GGUF v2/v3 metadata, without reading tensor payloads."""
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(0)

    def read(n):
        if n < 0 or n > size - stream.tell():
            raise ValueError("truncated GGUF metadata")
        data = stream.read(n)
        if len(data) != n:
            raise ValueError("truncated GGUF metadata")
        return data

    def number(fmt):
        return struct.unpack("<" + fmt, read(struct.calcsize("<" + fmt)))[0]

    def skip(n):
        if n < 0 or n > size - stream.tell():
            raise ValueError("truncated GGUF metadata")
        stream.seek(n, os.SEEK_CUR)

    widths = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}

    def skip_value(kind, depth=0):
        if depth > 8:
            raise ValueError("GGUF arrays nested too deeply")
        if kind in widths:
            skip(widths[kind])
        elif kind == 8:
            skip(number("Q"))
        elif kind == 9:
            element, count = number("I"), number("Q")
            if element in widths:
                skip(widths[element] * count)
            else:
                if count > size - stream.tell():
                    raise ValueError("invalid GGUF array count")
                for _ in range(count):
                    skip_value(element, depth + 1)
        else:
            raise ValueError("unknown GGUF metadata type: %s" % kind)

    if read(4) != b"GGUF" or number("I") not in (2, 3):
        raise ValueError("expected little-endian GGUF v2 or v3")
    number("Q")  # tensor count; tensor headers/data are untouched
    count = number("Q")
    if count > size // 12:
        raise ValueError("invalid metadata count")
    found = None
    for _ in range(count):
        key_length = number("Q")
        if key_length > 1024 * 1024:
            raise ValueError("GGUF key too long")
        key = read(key_length).decode("utf-8")
        kind = number("I")
        if key == "tokenizer.chat_template":
            if kind != 8 or found is not None:
                raise ValueError("expected one string tokenizer.chat_template")
            length = number("Q")
            if length > 16 * 1024 * 1024:
                raise ValueError("template too long")
            offset = stream.tell()
            found = TemplateLocation(offset, length, read(length).decode("utf-8"))
        else:
            skip_value(kind)
    if found is None:
        raise ValueError("tokenizer.chat_template not found")
    return found


def _equal_files(source, destination):
    source.seek(0)
    destination.seek(0)
    while True:
        a, b = source.read(4 * 1024 * 1024), destination.read(4 * 1024 * 1024)
        if a != b:
            return False
        if not a:
            return True


def patch_copy(source, destination):
    """Patch an existing identical copy only; reject aliases and managed blobs."""
    source, destination = Path(source), Path(destination)
    if source.resolve() == destination.resolve():
        raise ValueError("source and destination must differ")
    parts = destination.resolve().parts
    if any(parts[i:i + 2] == ("models", "blobs") for i in range(len(parts) - 1)):
        raise ValueError("destination cannot be an Ollama model blob")
    flags = os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    with source.open("rb") as original, os.fdopen(os.open(destination, flags), "r+b") as copy:
        src_stat, dst_stat = os.fstat(original.fileno()), os.fstat(copy.fileno())
        if not stat.S_ISREG(dst_stat.st_mode) or dst_stat.st_nlink != 1:
            raise ValueError("destination must be a regular independent copy")
        if (src_stat.st_dev, src_stat.st_ino) == (dst_stat.st_dev, dst_stat.st_ino):
            raise ValueError("source and destination share an inode")
        location = locate_template(original)
        patched = patch_template(location.value).encode("utf-8")
        if not _equal_files(original, copy):
            raise ValueError("destination must be byte-identical before patching")
        def identity(s):
            return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if identity(os.fstat(original.fileno())) != identity(src_stat) or identity(os.fstat(copy.fileno())) != identity(dst_stat):
            raise ValueError("files changed during validation")
        copy.seek(location.offset)
        copy.write(patched)
        copy.flush()
        os.fsync(copy.fileno())
        copy.seek(location.offset)
        if copy.read(location.length) != patched or os.fstat(copy.fileno()).st_size != src_stat.st_size:
            raise OSError("destination verification failed")
        return location


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--destination", type=Path)
    parser.add_argument("--write", action="store_true", help="patch existing independent destination copy")
    args = parser.parse_args()
    if bool(args.destination) != args.write:
        parser.error("writing requires both --write and --destination; otherwise inspection only")
    if args.write:
        location = patch_copy(args.source, args.destination)
    else:
        with args.source.open("rb") as stream:
            location = locate_template(stream)
        patch_template(location.value)  # fail closed on incompatible templates
    info = asdict(location)
    info.pop("value")
    print(json.dumps({**info, "patched_utf8_length": location.length, "written": args.write}))


if __name__ == "__main__":
    main()
