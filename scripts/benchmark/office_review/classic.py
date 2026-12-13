"""Overlap audit using sparse held-out anchors and exact extension."""
from collections import Counter, defaultdict
import ctypes
import hashlib
import json
import re
import unicodedata


def apple_icu():
    """Bind the same macOS ICU transliterator as the original review."""
    c = ctypes
    api = c.CDLL("/usr/lib/libicucore.A.dylib")
    ptr, integer = c.c_void_p, c.c_int32
    api.utrans_open.argtypes = [c.c_char_p, integer, ptr, integer, ptr, ptr]
    api.utrans_open.restype = ptr
    api.utrans_close.argtypes = [ptr]
    api.utrans_close.restype = None
    api.utrans_transUChars.argtypes = [ptr, ptr, ptr, integer, integer, ptr, ptr]
    api.utrans_transUChars.restype = None
    error = integer()
    handle = api.utrans_open(b"Traditional-Simplified", 0, None, 0, None, c.byref(error))
    if error.value > 0 or not handle:
        raise ValueError("missing ICU transform")

    def convert(text):
        data = text.encode("utf-16-le")
        buf = c.create_string_buffer(data, len(data) * 2 + 128)
        length = integer(len(data) // 2)
        end = integer(length.value)
        code = integer()
        api.utrans_transUChars(handle, buf, c.byref(length), len(buf) // 2, 0,
                               c.byref(end), c.byref(code))
        if code.value > 0:
            raise ValueError("ICU normalization failed")
        return buf.raw[:length.value * 2].decode("utf-16-le")

    return convert, lambda: api.utrans_close(handle)


def records(files):
    for path in files:
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                doc, text = row["doc_id"], row["text"]
                if not all(isinstance(s, str) and s for s in (doc, text)):
                    raise ValueError("missing document or text")
                yield doc, text


def matches(text, held, index):
    # Every 24-character shared span includes an aligned 18-character anchor.
    ends = {}
    longest = {}
    for i in range(len(text) - 17):
        for key, j in index.get(text[i:i + 18], ()):
            offset = key, j - i
            if i < ends.get(offset, 0):
                continue
            candidate = held[key]
            left, right = i, i + 18
            while left and left + j > i and text[left - 1] == candidate[left + j - i - 1]:
                left -= 1
            while (right < len(text) and right + j - i < len(candidate)
                   and text[right] == candidate[right + j - i]):
                right += 1
            ends[offset] = right
            if right - left >= 24:
                longest[key] = max(longest.get(key, 0), right - left)
    return longest


def audit(train, heldout, *, simplify=False):
    convert, close = apple_icu() if simplify else (str, lambda: None)

    def normalize(text):
        return convert(re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text)))

    try:
        held = []
        index = defaultdict(list)
        for _, raw in records(heldout):
            text = normalize(raw)
            for pos in range(0, len(text) - 17, 7):
                index[text[pos:pos + 18]].append((len(held), pos))
            held.append(text)
        seen = {}
        duplicates = conflicts = longest = affected = 0
        counts = Counter()
        for doc, raw in records(train):
            digest = hashlib.sha256(raw.encode()).digest()
            if doc in seen:
                duplicates += 1
                conflicts += seen[doc] != digest
                continue
            seen[doc] = digest
            hits = matches(normalize(raw), held, index)
            if hits:
                affected += 1
                longest = max(longest, max(hits.values()))
                counts.update(hits.values())
        if not held or not seen:
            raise ValueError("empty source")
        return {"normalization": "NFKC+word" + ("+ICU-T2S" if simplify else ""),
                "unique_train_ids": len(seen), "repeated_ids": duplicates,
                "id_text_conflicts": conflicts, "heldout_rows": len(held),
                "train_docs_with_overlap": affected, "longest_ge24": longest or None,
                "pairs_ge": {str(n): sum(k for length, k in counts.items() if length >= n)
                             for n in (24, 32, 48, 64, 80, 100, 128, 256)}}
    finally:
        close()
