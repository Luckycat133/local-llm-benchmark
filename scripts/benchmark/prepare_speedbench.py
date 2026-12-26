#!/usr/bin/env python3
"""Download and resolve NVIDIA SPEED-Bench v1.1 splits into local JSONL files.

Stores HuggingFace caches and resolved JSONL splits under ``--output-dir``
(defaulting to ``data/speed-bench`` inside the repository, gitignored) so
Darkbloom's default ``~/.cache/huggingface`` is never touched.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from benchmark_io import atomic_write_json  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
LOCAL_DATA_DIR = ROOT / "data" / "speed-bench"

SPEEDBENCH_CONFIGS = (
    "qualitative",
    "throughput_1k",
    "throughput_2k",
    "throughput_8k",
    "throughput_16k",
    "throughput_32k",
    "throughput_100k",
)
TURNS_PLACEHOLDER = "FULL BENCHMARK DATA SHOULD BE FETCHED FROM THE SOURCE USING SPECDEC_BENCH"
SPECDEC_SPEED_URL = (
    "https://raw.githubusercontent.com/NVIDIA/Model-Optimizer/main/"
    "examples/specdec_bench/specdec_bench/datasets/speed.py"
)


def default_output_dir() -> Path:
    """Default to ``data/speed-bench`` inside the local-llm-benchmark repo."""
    return LOCAL_DATA_DIR


def _has_hf_deps() -> bool:
    for mod in ("datasets", "tiktoken", "pyarrow", "pandas", "huggingface_hub", "requests", "aiohttp"):
        try:
            __import__(mod)
        except ImportError:
            return False
    return True


def _reexec_with_uvx(argv: list[str], hf_home: Path) -> int:
    uvx = Path.home() / ".local" / "bin" / "uvx"
    uvx_bin = shutil.which("uvx") or (str(uvx) if uvx.exists() else "uvx")
    env = os.environ.copy()
    env["HF_HOME"] = str(hf_home)
    default_token = Path.home() / ".cache" / "huggingface" / "token"
    if "HF_TOKEN" not in env and "HF_TOKEN_PATH" not in env and default_token.exists():
        env["HF_TOKEN_PATH"] = str(default_token)
    env["HF_HUB_DISABLE_TELEMETRY"] = "1"
    env["SPEEDBENCH_IN_UVX"] = "1"
    cmd = [
        uvx_bin,
        "--from",
        "datasets>=3.1.0",
        "--with",
        "pyarrow",
        "--with",
        "pandas",
        "--with",
        "tiktoken",
        "--with",
        "huggingface_hub",
        "--with",
        "requests",
        "--with",
        "aiohttp",
        "python",
        str(Path(__file__).resolve()),
        *argv,
    ]
    return subprocess.run(cmd, env=env, check=False).returncode


def _stratified_indices(categories: list[str], limit: int | None) -> list[int]:
    if limit is None or limit >= len(categories):
        return list(range(len(categories)))
    buckets: dict[str, list[int]] = {}
    for idx, cat in enumerate(categories):
        buckets.setdefault(cat, []).append(idx)
    if len(buckets) <= 1:
        return list(range(limit))
    lists = list(buckets.values())
    selected: list[int] = []
    max_len = max(len(items) for items in lists)
    for pos in range(max_len):
        for items in lists:
            if pos < len(items):
                selected.append(items[pos])
                if len(selected) == limit:
                    return selected
    return selected


def _require_turns(row: dict[str, Any]) -> list[str]:
    """Do not coerce one string, or a mapping's keys, into a conversation."""
    turns = row.get("turns")
    if not isinstance(turns, list) or not turns or not all(isinstance(t, str) for t in turns):
        raise ValueError(f"Invalid SPEED-Bench turns for question_id={row.get('question_id')!r}")
    return turns


def _resolve_single_config(config_name: str, output_dir: Path, limit: int | None) -> dict[str, Any]:
    """Download and resolve one SPEED-Bench v1.1 split into JSONL + meta.json."""
    from datasets import load_dataset
    import urllib.request

    hf_home = output_dir / ".hf_cache"
    hf_home.mkdir(parents=True, exist_ok=True)
    default_token = Path.home() / ".cache" / "huggingface" / "token"
    if "HF_TOKEN" not in os.environ and "HF_TOKEN_PATH" not in os.environ and default_token.exists():
        os.environ["HF_TOKEN_PATH"] = str(default_token)
    os.environ["HF_HOME"] = str(hf_home)

    dataset = load_dataset("nvidia/SPEED-Bench", config_name, split="test", revision="v1.1")

    # Load upstream NVIDIA resolver lazily so its 13 external dataset mappings stay exact.
    helper_dir = hf_home / "_specdec_helper"
    helper_dir.mkdir(parents=True, exist_ok=True)
    speed_py = helper_dir / "speed.py"
    base_py = helper_dir / "base.py"
    init_py = helper_dir / "__init__.py"
    if not speed_py.exists():
        speed_text = urllib.request.urlopen(SPECDEC_SPEED_URL, timeout=20).read().decode("utf-8")
        speed_py.write_text(speed_text, encoding="utf-8")
    if not base_py.exists():
        base_py.write_text(
            "from dataclasses import dataclass\n"
            "@dataclass\n"
            "class Request:\n"
            "    system_prompt: str | None\n"
            "    turns: list[str]\n"
            "    category: str\n"
            "    question_id: str\n"
            "class Dataset:\n"
            "    pass\n",
            encoding="utf-8",
        )
    if not init_py.exists():
        init_py.write_text("", encoding="utf-8")

    sys.path.insert(0, str(hf_home))
    from _specdec_helper.speed import SPEEDBench  # type: ignore

    resolver = object.__new__(SPEEDBench)
    resolver.data = []
    resolver.num_samples = limit
    resolver.external_datasets = {}
    resolver._config_name = config_name
    resolver._resolved_dataset = None

    split_dir = output_dir / config_name
    split_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = split_dir / "test.jsonl"

    resolved_count = 0
    seen_source_rows = 0
    skipped_gated: list[dict[str, str]] = []
    categories: dict[str, int] = {}

    buckets: dict[str, list[int]] = {}
    for idx, cat in enumerate(dataset["category"]):
        buckets.setdefault(str(cat), []).append(idx)
    cursors = {cat: 0 for cat in buckets}
    active_cats = list(buckets.keys())

    with tempfile.TemporaryDirectory(dir=split_dir, prefix=".speedbench-") as staging:
        tmp_path = Path(staging) / "test.jsonl"
        with tmp_path.open("w", encoding="utf-8") as handle:
            while active_cats and (limit is None or resolved_count < limit):
                next_active: list[str] = []
                for cat in active_cats:
                    if limit is not None and resolved_count >= limit:
                        break
                    indices = buckets[cat]
                    resolved_this_round = False
                    while cursors[cat] < len(indices):
                        row_idx = indices[cursors[cat]]
                        cursors[cat] += 1
                        seen_source_rows += 1
                        row = dict(dataset[row_idx])
                        turns = _require_turns(row)
                        needs_fetch = any(t.startswith(TURNS_PLACEHOLDER) for t in turns)
                        if needs_fetch:
                            try:
                                row = resolver._fetch_all_turns_data(row, config_name)
                            except Exception as exc:
                                skipped_gated.append(
                                    {
                                        "question_id": str(row.get("question_id", "")),
                                        "category": str(row.get("category", "")),
                                        "source": str(row.get("source", "")),
                                        "reason": f"{type(exc).__name__}: {exc}",
                                    }
                                )
                                continue
                            turns = _require_turns(row)
                        if any(t.startswith(TURNS_PLACEHOLDER) for t in turns):
                            skipped_gated.append(
                                {
                                    "question_id": str(row.get("question_id", "")),
                                    "category": str(row.get("category", "")),
                                    "source": str(row.get("source", "")),
                                    "reason": "placeholder remained after resolution",
                                }
                            )
                            continue
                        record = {
                            "question_id": str(row["question_id"]),
                            "category": str(row["category"]),
                            "sub_category": str(row.get("sub_category") or ""),
                            "turns": turns,
                            "source": str(row.get("source") or ""),
                            "src_id": str(row.get("src_id") or ""),
                            "difficulty": str(row.get("difficulty") or ""),
                            "multiturn": bool(row.get("multiturn", len(turns) > 1)),
                        }
                        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                        resolved_count += 1
                        categories[record["category"]] = categories.get(record["category"], 0) + 1
                        resolved_this_round = True
                        break
                    if resolved_this_round and cursors[cat] < len(indices):
                        next_active.append(cat)
                active_cats = next_active
            handle.flush()
            os.fsync(handle.fileno())
        # Source lookup failures are skippable per row, not a successful empty refresh.
        if not resolved_count:
            raise RuntimeError(
                f"No SPEED-Bench rows resolved for {config_name} "
                f"({seen_source_rows} examined, {len(skipped_gated)} skipped); split files unchanged"
            )
        os.replace(tmp_path, jsonl_path)
    meta = {
        "dataset": "nvidia/SPEED-Bench",
        "revision": "v1.1",
        "config": config_name,
        "prepared_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "total_source_rows": seen_source_rows,
        "resolved_rows": resolved_count,
        "skipped_gated_count": len(skipped_gated),
        "skipped_gated_sample": skipped_gated[:20],
        "categories": categories,
        "jsonl_path": str(jsonl_path),
    }
    meta_path = split_dir / "meta.json"
    atomic_write_json(meta_path, meta)
    return meta


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        choices=(*SPEEDBENCH_CONFIGS, "all"),
        default="qualitative",
        help="SPEED-Bench v1.1 config to prepare (default: qualitative)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=default_output_dir(),
        help="Target directory for prepared JSONL files and HF cache",
    )
    parser.add_argument(
        "--num-samples",
        type=int,
        default=None,
        help="Optional stratified sample cap per config (downloads only selected rows)",
    )
    parser.add_argument("--plan", action="store_true", help="Print offline preparation plan without network")
    args = parser.parse_args(argv)
    if args.num_samples is not None and args.num_samples <= 0:
        parser.error("--num-samples must be positive")

    configs = list(SPEEDBENCH_CONFIGS) if args.config == "all" else [args.config]
    if args.plan:
        print(
            json.dumps(
                {
                    "mode": "offline_plan",
                    "dataset": "nvidia/SPEED-Bench",
                    "revision": "v1.1",
                    "configs": configs,
                    "output_dir": str(args.output_dir),
                    "hf_home": str(args.output_dir / ".hf_cache"),
                    "num_samples": args.num_samples,
                    "network_requests": 0,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if not _has_hf_deps():
        if os.environ.get("SPEEDBENCH_IN_UVX") == "1":
            raise RuntimeError("datasets/pyarrow/pandas/tiktoken unavailable even inside uvx")
        raw_argv = argv if argv is not None else sys.argv[1:]
        return _reexec_with_uvx(raw_argv, args.output_dir / ".hf_cache")

    results = [_resolve_single_config(cfg, args.output_dir, args.num_samples) for cfg in configs]
    print(json.dumps({"prepared": results}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
