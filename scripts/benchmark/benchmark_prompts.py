"""Deterministic synthetic filler, needle-retrieval, aggregation, and repo prompts."""
from __future__ import annotations

import random
from pathlib import Path
from typing import Any

FILLER_WORDS = (
    "system config analysis module process implementation runtime interface "
    "protocol benchmark validation review deployment optimization compilation "
    "debugging monitoring logging tracing routing balancing scaling distribution "
    "scheduler storage transaction request response worker queue service database "
    "network memory context token cache inference output input security migration"
).split()

AGGREGATION_VALUES = {"A": 193, "B": 827, "C": 441, "D": 629}


def generate_filler(
    target_chars: int,
    seed: int,
    *,
    line_prefix: str = "R",
    index_width: int = 9,
    line_suffix: str = "",
) -> str:
    rng = random.Random(seed)
    lines: list[str] = []
    chars = 0
    index = 0
    while chars < target_chars:
        words = " ".join(rng.choice(FILLER_WORDS) for _ in range(12))
        line = f"{line_prefix}{index:0{index_width}d} {words}{line_suffix}\n"
        lines.append(line)
        chars += len(line)
        index += 1
    return "".join(lines)[:target_chars]


def insert_at_positions(base: str, insertions: list[tuple[float, str]]) -> str:
    parts: list[str] = []
    cursor = 0
    for fraction, text in sorted(insertions, key=lambda item: item[0]):
        point = int(len(base) * fraction)
        parts.append(base[cursor:point])
        parts.append("\n" + text + "\n")
        cursor = point
    parts.append(base[cursor:])
    return "".join(parts)


def embed_aggregation_records(base: str) -> tuple[str, dict[str, Any]]:
    insertions = [
        (0.01, "AUTHORITATIVE METRIC: KEY=A; VALUE=193; STATUS=VALID"),
        (0.33, "AUTHORITATIVE METRIC: KEY=B; VALUE=827; STATUS=VALID"),
        (0.50, "OBSOLETE METRIC: KEY=B; VALUE=111; STATUS=INVALID"),
        (0.66, "AUTHORITATIVE METRIC: KEY=C; VALUE=441; STATUS=VALID"),
        (0.98, "AUTHORITATIVE METRIC: KEY=D; VALUE=629; STATUS=VALID"),
    ]
    expected = {
        "values": dict(AGGREGATION_VALUES),
        "sum": sum(AGGREGATION_VALUES.values()),
        "missing": "NOT_FOUND",
    }
    return insert_at_positions(base, insertions), expected


def aggregation_question() -> str:
    return (
        "Return one-line strict JSON first with this schema and no markdown: "
        '{"values":{"A":193,"B":827,"C":441,"D":629},'
        '"sum":2090,"missing":"NOT_FOUND","evidence":'
        '{"A":"...","B":"...","C":"...","D":"..."}}. '
        "Use only AUTHORITATIVE records whose STATUS is VALID. Ignore OBSOLETE and "
        "INVALID records. KEY=E does not exist, so missing must be NOT_FOUND."
    )


def aggregation_prompt(
    target_tokens: int, chars_per_token: float, seed: int
) -> tuple[str, dict[str, Any]]:
    base_chars = max(4096, int(target_tokens * chars_per_token * 0.975))
    document, expected = embed_aggregation_records(generate_filler(base_chars, seed))
    return document + "\n\nAGGREGATION TASK\n" + aggregation_question(), expected


def retrieval_prompt(
    target_tokens: int, chars_per_token: float, seed: int
) -> tuple[str, dict[str, Any]]:
    rng = random.Random(seed)
    base_chars = max(4096, int(target_tokens * chars_per_token * 0.965))
    base = generate_filler(base_chars, seed)
    positions = [0.005, 0.05, 0.25, 0.50, 0.75, 0.95, 0.995]
    anchors: dict[str, str] = {}
    insertions: list[tuple[float, str]] = []
    for index, position in enumerate(positions):
        key = f"ANCHOR_{index + 1:02d}"
        value = f"V{rng.randrange(10**9):09d}"
        anchors[key] = value
        insertions.append(
            (position, f"AUTHORITATIVE RECORD: KEY={key}; VALUE={value}; STATUS=VALID")
        )
    bridge_node = f"NODE_{rng.randrange(10**7):07d}"
    bridge_secret = f"S{rng.randrange(10**9):09d}"
    insertions.extend(
        [
            (0.17, f"BRIDGE RECORD: BRIDGE_ALPHA points to {bridge_node}."),
            (0.83, f"NODE RECORD: {bridge_node} has secret {bridge_secret}."),
            (0.36, "DISTRACTOR RECORD: KEY=ANCHOR_04X; VALUE=INVALID000; STATUS=INVALID"),
            (0.62, f"OBSOLETE RECORD: KEY=ANCHOR_06; VALUE=OLD{anchors['ANCHOR_06']}; STATUS=INVALID"),
        ]
    )
    document = insert_at_positions(base, insertions)
    query = (
        "\nQUESTIONS:\n"
        "Return strict JSON with this schema and no prose: "
        '{"anchors":{"ANCHOR_01":"...","ANCHOR_02":"...","ANCHOR_03":"...",'
        '"ANCHOR_04":"...","ANCHOR_05":"...","ANCHOR_06":"...","ANCHOR_07":"..."},'
        '"missing":"NOT_FOUND","bridge_secret":"..."}. '
        "Use only records marked VALID or AUTHORITATIVE. KEY=ANCHOR_99 does not exist; "
        "set missing to NOT_FOUND. Follow BRIDGE_ALPHA to its node and return that node's secret."
    )
    return document + query, {
        "anchors": anchors,
        "missing": "NOT_FOUND",
        "bridge_secret": bridge_secret,
    }


def long_output_prompt(cap: int) -> str:
    label = "until stopped" if cap < 0 else f"until the token cap of {cap} is reached"
    return (
        "Generate a continuous numbered technical ledger "
        + label
        + ". Each line must use exactly this pattern: "
        "ROW 000000001 | subsystem | action | result | checksum. "
        "Increment the row number by one, vary the other fields, never summarize, "
        "never use markdown fences, and do not end voluntarily. Start at row 1."
    )


def fixture_files(root: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix in {".py", ".md"}:
            files[str(path.relative_to(root))] = path.read_text(encoding="utf-8")
    return files


def pack_files(files: dict[str, str]) -> str:
    parts: list[str] = []
    for name, content in files.items():
        parts.append(f"\n===== FILE: {name} =====\n{content}")
    return "".join(parts)
