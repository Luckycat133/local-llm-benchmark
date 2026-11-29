#!/usr/bin/env python3
"""SPEED-Bench v1.1 runner, backend adapters, and metrics aggregator.

Supports both local HTTP backends used in this workspace:
  - ``ollama``: Ollama API (``/api/chat`` NDJSON + ``~/.ollama/logs/server.log``
    MTP/DFlash speculative stats, or OpenAI ``/v1/chat/completions`` gateway)
  - ``llama-server``: PrismML / llama.cpp ``llama-server`` (``/v1/chat/completions``
    SSE with ``timings`` including ``draft_n`` / ``draft_n_accepted`` / ``cache_n``)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import platform
import re
import signal
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from pathlib import Path
from typing import Any

try:
    from scripts.benchmark.benchmark_io import utc_now
except ModuleNotFoundError:  # Direct script invocation.
    from benchmark_io import utc_now

ROOT = Path(__file__).resolve().parents[2]
LOCAL_DATA_DIR = ROOT / "data" / "speed-bench"
DEFAULT_OLLAMA_LOG = Path.home() / ".ollama" / "logs" / "server.log"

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

QUICK_DEFAULTS = {
    "qualitative": 22,     # 2 prompts x 11 semantic categories
    "throughput_1k": 9,    # 3 prompts x 3 entropy buckets
    "throughput_2k": 9,
    "throughput_8k": 9,
    "throughput_16k": 9,
    "throughput_32k": 9,
    "throughput_100k": 6,  # 2 prompts x 3 entropy buckets
}

SPEC_LOG_RE = re.compile(
    r'msg="speculative decode stats"\s+'
    r"iterations=(\d+)\s+drafted=(\d+)\s+accepted=(\d+)\s+"
    r"acceptance=([0-9.]+)\s+avg_draft=([0-9.]+)\s+max_draft=(\d+)\s+avg_accepted=([0-9.]+)"
)


def atomic_write_json(path: Path, payload: Any) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def append_jsonl(path: Path, payload: Any) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def resolve_data_dir(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit
    return LOCAL_DATA_DIR


def resolve_split_file(config_or_path: str | Path, data_dir: Path | None = None) -> Path:
    """Resolve a SPEED-Bench config name or explicit JSONL/parquet path."""
    candidate = Path(config_or_path)
    if candidate.exists():
        if candidate.is_dir():
            jsonl = candidate / "test.jsonl"
            if jsonl.exists():
                return jsonl
            parquet = candidate / "test.parquet"
            if parquet.exists():
                return parquet
        return candidate
    base = resolve_data_dir(data_dir)
    jsonl = base / str(config_or_path) / "test.jsonl"
    if jsonl.exists():
        return jsonl
    parquet = base / str(config_or_path) / "test.parquet"
    if parquet.exists():
        return parquet
    raise FileNotFoundError(
        f"SPEED-Bench split '{config_or_path}' not found under {base}. "
        f"Run `python3 scripts/benchmark/prepare_speedbench.py --config {config_or_path}` first."
    )


def stratified_select(records: list[dict[str, Any]], limit: int | None) -> list[dict[str, Any]]:
    """Deterministic round-robin stratified sampling across ``category``."""
    if limit is None or limit >= len(records):
        return list(records)
    if limit <= 0:
        return []
    buckets: dict[str, list[dict[str, Any]]] = {}
    for row in records:
        buckets.setdefault(str(row.get("category") or "default"), []).append(row)
    if len(buckets) <= 1:
        return list(records[:limit])
    active = deque(iter(items) for items in buckets.values())
    selected: list[dict[str, Any]] = []
    while active and len(selected) < limit:
        category = active.popleft()
        record = next(category, None)
        if record is not None:
            selected.append(record)
            active.append(category)
    return selected


def load_speedbench_requests(
    config_or_path: str | Path,
    *,
    data_dir: Path | None = None,
    num_samples: int | None = None,
    categories: list[str] | None = None,
    max_turns: int | None = None,
) -> list[dict[str, Any]]:
    """Load resolved SPEED-Bench requests from JSONL (or parquet fallback)."""
    split_file = resolve_split_file(config_or_path, data_dir=data_dir)
    records: list[dict[str, Any]] = []
    if split_file.suffix == ".jsonl":
        for line_no, line in enumerate(split_file.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            row = json.loads(line)
            records.append(row)
    elif split_file.suffix == ".parquet":
        try:
            import pyarrow.parquet as pq  # type: ignore

            table = pq.read_table(split_file)
            records = table.to_pylist()
        except ImportError as exc:
            raise RuntimeError(
                f"Cannot read {split_file} without pyarrow; run prepare_speedbench.py to export test.jsonl"
            ) from exc
    else:
        raise ValueError(f"Unsupported SPEED-Bench split format: {split_file}")

    for row in records:
        turns = list(row.get("turns") or [])
        if not turns:
            raise ValueError(f"Empty turns in question_id={row.get('question_id')}")
        for turn in turns:
            if isinstance(turn, str) and turn.startswith(TURNS_PLACEHOLDER):
                raise ValueError(
                    f"Unresolved SPEED-Bench placeholder in question_id={row.get('question_id')}. "
                    "Re-run prepare_speedbench.py first."
                )
        if max_turns is not None and max_turns > 0:
            row["turns"] = turns[:max_turns]

    if categories:
        allowed = set(categories)
        records = [r for r in records if r.get("category") in allowed]

    return stratified_select(records, num_samples)


def parse_ollama_spec_stats(log_text: str) -> dict[str, Any] | None:
    """Aggregate speculative decode stats from an Ollama server.log slice."""
    matches = SPEC_LOG_RE.findall(log_text)
    if not matches:
        return None
    iterations = sum(int(m[0]) for m in matches)
    drafted = sum(int(m[1]) for m in matches)
    accepted = sum(int(m[2]) for m in matches)
    max_draft = max(int(m[5]) for m in matches)
    acceptance_rate = (accepted / drafted) if drafted > 0 else 0.0
    avg_accepted = (accepted / iterations) if iterations > 0 else 0.0
    avg_draft = (drafted / iterations) if iterations > 0 else 0.0
    # Each verification iteration emits 1 target token + avg_accepted draft tokens.
    acceptance_length = 1.0 + avg_accepted
    return {
        "iterations": iterations,
        "drafted": drafted,
        "accepted": accepted,
        "draft_acceptance_rate": acceptance_rate,
        "acceptance_length": acceptance_length,
        "avg_draft": avg_draft,
        "max_draft": max_draft,
        "avg_accepted": avg_accepted,
    }


def _http_get_json(url: str, headers: dict[str, str] | None = None, timeout: float = 10.0) -> Any:
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def check_backend_ready(
    backend: str,
    base_url: str,
    model: str | None = None,
    api_key: str | None = None,
) -> dict[str, Any]:
    """Read-only health/model preflight without mutating server state or loading weights."""
    base = base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    if backend == "ollama":
        tags = _http_get_json(f"{base}/api/tags", headers=headers)
        ps = _http_get_json(f"{base}/api/ps", headers=headers)
        available = [m.get("name") for m in tags.get("models", [])]
        if model and model not in available:
            raise RuntimeError(f"Ollama model '{model}' not found in /api/tags: {available}")
        return {
            "backend": "ollama",
            "base_url": base,
            "available_models": available,
            "loaded_models": [m.get("name") for m in ps.get("models", [])],
        }
    if backend == "llama-server":
        try:
            props = _http_get_json(f"{base}/props", headers=headers)
            slots = _http_get_json(f"{base}/slots", headers=headers)
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise
            health = _http_get_json(f"{base}/health", headers=headers)
            models_doc = _http_get_json(f"{base}/v1/models", headers=headers)
            model_ids = [m.get("id") for m in (models_doc.get("data") or []) if m.get("id")]
            return {
                "backend": "llama-server",
                "server_flavor": "openai-compatible",
                "base_url": base,
                "health": health,
                "available_models": model_ids,
                "idle": True,
            }
        busy = any(s.get("is_processing") is True for s in slots)
        if busy:
            raise RuntimeError(f"llama-server at {base} has an active slot; wait until idle")
        return {
            "backend": "llama-server",
            "server_flavor": "llama-server",
            "base_url": base,
            "default_generation_settings": props.get("default_generation_settings"),
            "total_slots": len(slots),
            "idle": True,
        }
    raise ValueError(f"Unsupported backend: {backend}")


def _compute_stats(values: list[float]) -> dict[str, Any]:
    if not values:
        return {"count": 0, "min": None, "max": None, "mean": None, "std": None, "quantiles": {}}
    ordered = sorted(values)
    n = len(ordered)

    def percentile(q: float) -> float:
        if n == 1:
            return ordered[0]
        pos = q * (n - 1)
        lo = int(math.floor(pos))
        hi = int(math.ceil(pos))
        if lo == hi:
            return ordered[lo]
        return ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)

    mean_v = statistics.mean(ordered)
    std_v = statistics.pstdev(ordered) if n > 1 else 0.0
    return {
        "count": n,
        "min": round(ordered[0], 4),
        "max": round(ordered[-1], 4),
        "mean": round(mean_v, 4),
        "std": round(std_v, 4),
        "quantiles": {
            "0.25": round(percentile(0.25), 4),
            "0.5": round(percentile(0.5), 4),
            "0.75": round(percentile(0.75), 4),
        },
    }


def resource_snapshot(pid: int | None = None) -> dict[str, Any]:
    snap: dict[str, Any] = {"time": utc_now()}
    commands: list[tuple[str, list[str]]] = [
        ("vm_stat", ["vm_stat"]),
        ("swap", ["sysctl", "vm.swapusage"]),
        ("pressure", ["sysctl", "kern.memorystatus_vm_pressure_level"]),
    ]
    if pid is not None:
        commands.insert(0, ("process", ["ps", "-p", str(pid), "-o", "pid=,rss=,%cpu="]))
    for name, cmd in commands:
        try:
            snap[name] = subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT).strip()
        except (OSError, subprocess.CalledProcessError) as exc:
            snap[name] = f"unavailable:{type(exc).__name__}"
    return snap


def stream_ollama_chat_turn(
    base_url: str,
    model: str,
    messages: list[dict[str, str]],
    *,
    max_tokens: int,
    temperature: float | None = None,
    top_p: float | None = None,
    top_k: int | None = None,
    min_p: float | None = None,
    repeat_penalty: float | None = None,
    seed: int = 380027,
    presence_penalty: float | None = None,
    num_ctx: int | None = None,
    num_batch: int | None = None,
    keep_alive: str | int = "5m",
    ollama_log: Path = DEFAULT_OLLAMA_LOG,
    log_wait_seconds: float = 0.25,
    clock: Any = time.monotonic,
) -> dict[str, Any]:
    """Execute one streaming ``/api/chat`` turn and parse Ollama timings + spec stats."""
    options: dict[str, Any] = {
        "num_predict": max_tokens,
        "seed": seed,
    }
    optional_options = {
        "temperature": temperature,
        "top_p": top_p,
        "top_k": top_k,
        "min_p": min_p,
        "repeat_penalty": repeat_penalty,
        "presence_penalty": presence_penalty,
        "num_ctx": num_ctx,
        "num_batch": num_batch,
    }
    for key, value in optional_options.items():
        if value is not None:
            options[key] = value
    payload = {
        "model": model,
        "messages": messages,
        "stream": True,
        "keep_alive": keep_alive,
        "options": options,
    }
    log_offset = ollama_log.stat().st_size if ollama_log.exists() else 0

    req = urllib.request.Request(
        base_url.rstrip("/") + "/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    started = clock()
    ttft: float | None = None
    content_parts: list[str] = []
    thinking_parts: list[str] = []
    token_times: list[float] = [started]
    terminal: dict[str, Any] | None = None

    with urllib.request.urlopen(req, timeout=None) as resp:
        for raw_line in resp:
            text = raw_line.decode("utf-8", errors="replace").strip()
            if not text:
                continue
            chunk = json.loads(text)
            if "error" in chunk:
                raise RuntimeError(f"Ollama error: {chunk['error']}")
            msg = chunk.get("message") or {}
            piece = msg.get("content") or ""
            think_piece = msg.get("thinking") or ""
            now = clock()
            if piece or think_piece:
                if ttft is None:
                    ttft = now - started
                token_times.append(now)
                if piece:
                    content_parts.append(piece)
                if think_piece:
                    thinking_parts.append(think_piece)
            if chunk.get("done") is True:
                terminal = chunk

    ended = clock()
    if terminal is None:
        raise RuntimeError("Ollama /api/chat stream ended without done=true")

    prompt_tokens = int(terminal.get("prompt_eval_count") or 0)
    prompt_ns = int(terminal.get("prompt_eval_duration") or 0)
    output_tokens = int(terminal.get("eval_count") or 0)
    eval_ns = int(terminal.get("eval_duration") or 0)
    load_ns = int(terminal.get("load_duration") or 0)
    prefill_s = prompt_ns / 1e9 if prompt_ns > 0 else 0.0
    decode_s = eval_ns / 1e9 if eval_ns > 0 else 0.0

    spec_stats = None
    if ollama_log.exists():
        deadline = time.monotonic() + max(0.0, log_wait_seconds)
        while True:
            size_now = ollama_log.stat().st_size
            read_from = 0 if size_now < log_offset else log_offset
            if size_now > read_from:
                with ollama_log.open("r", encoding="utf-8", errors="replace") as handle:
                    handle.seek(read_from)
                    spec_stats = parse_ollama_spec_stats(handle.read())
            if spec_stats is not None or time.monotonic() >= deadline:
                break
            time.sleep(0.05)

    acceptance_length = spec_stats["acceptance_length"] if spec_stats else 1.0
    draft_acceptance = spec_stats["draft_acceptance_rate"] if spec_stats else 0.0

    return {
        "content": "".join(content_parts),
        "thinking": "".join(thinking_parts),
        "finish_reason": terminal.get("done_reason") or "stop",
        "prompt_tokens": prompt_tokens,
        "output_tokens": output_tokens,
        "cached_tokens": 0,
        "load_seconds": load_ns / 1e9,
        "prefill_seconds": prefill_s,
        "decode_seconds": decode_s,
        "prefill_tok_s": (prompt_tokens / prefill_s) if prefill_s > 0 else None,
        "decode_tok_s": (output_tokens / decode_s) if decode_s > 0 else None,
        "ttft_seconds": ttft if ttft is not None else (ended - started),
        "wall_seconds": ended - started,
        "token_times": token_times,
        "acceptance_length": acceptance_length,
        "draft_acceptance_rate": draft_acceptance,
        "spec_stats": spec_stats,
    }


def stream_llama_server_chat_turn(
    base_url: str,
    model: str,
    messages: list[dict[str, str]],
    *,
    max_tokens: int,
    temperature: float | None = None,
    top_p: float | None = None,
    top_k: int | None = None,
    min_p: float | None = None,
    repeat_penalty: float | None = None,
    seed: int = 380027,
    presence_penalty: float | None = None,
    reasoning_effort: str | None = None,
    cache_prompt: bool = False,
    api_key: str | None = None,
    clock: Any = time.monotonic,
) -> dict[str, Any]:
    """Execute one streaming OpenAI ``/v1/chat/completions`` turn on llama-server."""
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": True,
        "stream_options": {"include_usage": True},
        "max_tokens": max_tokens,
        "seed": seed,
        "cache_prompt": cache_prompt,
        "timings_per_token": True,
    }
    if temperature is not None:
        payload["temperature"] = temperature
    if top_p is not None:
        payload["top_p"] = top_p
    if top_k is not None:
        payload["top_k"] = top_k
    if min_p is not None:
        payload["min_p"] = min_p
    if repeat_penalty is not None:
        payload["repeat_penalty"] = repeat_penalty
        payload["repetition_penalty"] = repeat_penalty
    if presence_penalty is not None:
        payload["presence_penalty"] = presence_penalty
    if reasoning_effort is not None:
        payload["reasoning_effort"] = reasoning_effort
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(
        base_url.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
    )
    started = clock()
    ttft: float | None = None
    content_parts: list[str] = []
    thinking_parts: list[str] = []
    token_times: list[float] = [started]
    finish_reason: str | None = None
    timings: dict[str, Any] = {}
    usage: dict[str, Any] = {}

    with urllib.request.urlopen(req, timeout=None) as resp:
        for raw_line in resp:
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line or line.startswith(":") or line.startswith("event:"):
                continue
            if line.startswith("data:"):
                line = line[5:].strip()
            if line == "[DONE]":
                break
            obj = json.loads(line)
            if "error" in obj:
                raise RuntimeError(f"llama-server error: {obj['error']}")
            if isinstance(obj.get("timings"), dict):
                for key, value in obj["timings"].items():
                    if value is not None:
                        timings[key] = value
            if obj.get("usage"):
                usage = obj["usage"]
            choices = obj.get("choices") or []
            if choices:
                choice = choices[0]
                if choice.get("finish_reason"):
                    finish_reason = choice["finish_reason"]
                delta = choice.get("delta") or {}
                piece = delta.get("content") or ""
                think_piece = delta.get("reasoning_content") or delta.get("reasoning") or ""
                now = clock()
                if piece or think_piece:
                    if ttft is None:
                        ttft = now - started
                    token_times.append(now)
                    if piece:
                        content_parts.append(piece)
                    if think_piece:
                        thinking_parts.append(think_piece)

    ended = clock()
    if finish_reason is None and not timings and not usage:
        raise RuntimeError("llama-server SSE closed without terminal finish_reason or timings")

    prompt_n = int(timings.get("prompt_n") or usage.get("prompt_tokens") or 0)
    cache_n = int(timings.get("cache_n") or 0)
    output_n = int(timings.get("predicted_n") or usage.get("completion_tokens") or 0)
    prompt_ms = float(timings.get("prompt_ms") or 0.0)
    predicted_ms = float(timings.get("predicted_ms") or 0.0)
    prefill_s = prompt_ms / 1000.0
    decode_s = predicted_ms / 1000.0
    timing_source = "timings"
    if decode_s <= 0.0 and output_n > 0:
        pred_tps = float(timings.get("predicted_per_second") or 0.0)
        if pred_tps > 0.0:
            decode_s = output_n / pred_tps
            timing_source = "predicted_per_second"
        elif len(token_times) >= 3 and token_times[-1] > token_times[1]:
            decode_s = token_times[-1] - token_times[1]
            timing_source = "stream_fallback"
    draft_n = int(timings.get("draft_n") or 0)
    draft_accepted = int(timings.get("draft_n_accepted") or 0)

    if draft_n > 0 and output_n > 0:
        # Each verification iteration emits at least 1 target token + accepted drafts.
        est_iters = max(1, output_n - draft_accepted)
        acceptance_length = output_n / est_iters
        draft_acceptance = draft_accepted / draft_n
    else:
        acceptance_length = 1.0
        draft_acceptance = 0.0

    return {
        "content": "".join(content_parts),
        "thinking": "".join(thinking_parts),
        "finish_reason": finish_reason or "stop",
        "timing_source": timing_source,
        "prompt_tokens": prompt_n + cache_n,
        "processed_prompt_tokens": prompt_n,
        "output_tokens": output_n,
        "cached_tokens": cache_n,
        "load_seconds": 0.0,
        "prefill_seconds": prefill_s,
        "decode_seconds": decode_s,
        "prefill_tok_s": (prompt_n / prefill_s) if prefill_s > 0 else None,
        "decode_tok_s": (output_n / decode_s) if decode_s > 0 else None,
        "ttft_seconds": ttft if ttft is not None else (ended - started),
        "wall_seconds": ended - started,
        "token_times": token_times,
        "acceptance_length": acceptance_length,
        "draft_acceptance_rate": draft_acceptance,
        "spec_stats": {
            "drafted": draft_n,
            "accepted": draft_accepted,
            "draft_acceptance_rate": draft_acceptance,
            "acceptance_length": acceptance_length,
        }
        if draft_n > 0
        else None,
    }


def aggregate_speedbench_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute SPEED-Bench timing, acceptance rate, and domain/entropy summaries."""
    completed = [r for r in rows if r.get("event") == "request_end" and r.get("status") == "ok"]
    if not completed:
        return {"timing": {}, "acceptance_rate": {}, "specbench": {"completed_requests": 0}}

    total_output_tokens = sum(r["output_tokens"] for r in completed)
    total_wall = sum(r["wall_seconds"] for r in completed)
    e2e_times = [r["wall_seconds"] for r in completed]
    ttft_times = [r["ttft_seconds"] for r in completed]
    prefill_rates = [r["prefill_tok_s"] for r in completed if r.get("prefill_tok_s")]
    decode_rates = [r["decode_tok_s"] for r in completed if r.get("decode_tok_s")]
    tpot_ms = [
        (r["decode_seconds"] * 1000.0 / r["output_tokens"])
        for r in completed
        if r.get("decode_seconds", 0) > 0 and r.get("output_tokens", 0) > 0
    ]

    timing = {
        "Output TPS": round(total_output_tokens / total_wall, 4) if total_wall > 0 else None,
        "E2E Request Time": _compute_stats(e2e_times),
        "TTFT Time": _compute_stats(ttft_times),
        "Prefill Tokens Per Second": _compute_stats(prefill_rates),
        "Request Generation Tokens Per Second": _compute_stats(decode_rates),
        "Request Generation Step Time (ms)": _compute_stats(tpot_ms),
        "Number of Output Tokens": _compute_stats([float(r["output_tokens"]) for r in completed]),
    }

    req_al = {r["question_id"]: round(r["acceptance_length"], 4) for r in completed}
    req_ar = {r["question_id"]: round(r["draft_acceptance_rate"], 4) for r in completed}
    by_cat: dict[str, list[dict[str, Any]]] = {}
    for r in completed:
        by_cat.setdefault(r["category"], []).append(r)

    category_summary: dict[str, Any] = {}
    category_al: dict[str, float] = {}
    category_ar: dict[str, float] = {}
    for cat, items in sorted(by_cat.items()):
        cat_al = statistics.mean(i["acceptance_length"] for i in items)
        cat_ar = statistics.mean(i["draft_acceptance_rate"] for i in items)
        cat_dec = [i["decode_tok_s"] for i in items if i.get("decode_tok_s")]
        cat_pre = [i["prefill_tok_s"] for i in items if i.get("prefill_tok_s")]
        category_al[cat] = round(cat_al, 4)
        category_ar[cat] = round(cat_ar, 4)
        category_summary[cat] = {
            "count": len(items),
            "avg_prompt_tokens": round(statistics.mean(i["prompt_tokens"] for i in items), 1),
            "avg_output_tokens": round(statistics.mean(i["output_tokens"] for i in items), 1),
            "avg_acceptance_length": round(cat_al, 4),
            "avg_draft_acceptance_rate": round(cat_ar, 4),
            "avg_ttft_seconds": round(statistics.mean(i["ttft_seconds"] for i in items), 4),
            "avg_prefill_tok_s": round(statistics.mean(cat_pre), 2) if cat_pre else None,
            "avg_decode_tok_s": round(statistics.mean(cat_dec), 2) if cat_dec else None,
        }

    avg_al = statistics.mean(r["acceptance_length"] for r in completed)
    avg_ar = statistics.mean(r["draft_acceptance_rate"] for r in completed)
    acceptance_rate = {
        "Average_AL": round(avg_al, 4),
        "Average_Draft_Acceptance": round(avg_ar, 4),
        "Category_AL": category_al,
        "Category_Draft_Acceptance": category_ar,
        "Request_AL": req_al,
        "Request_Draft_Acceptance": req_ar,
    }
    specbench = {
        "completed_requests": len(completed),
        "Average_AL": round(avg_al, 4),
        "Average_Draft_Acceptance": round(avg_ar, 4),
        "Output_TPS": timing["Output TPS"],
        "Category_Breakdown": category_summary,
    }
    return {"timing": timing, "acceptance_rate": acceptance_rate, "specbench": specbench}


def render_report_cn(
    run_id: str,
    cfg: dict[str, Any],
    aggregated: dict[str, Any],
) -> str:
    spec = aggregated.get("specbench", {})
    timing = aggregated.get("timing", {})
    lines = [
        f"# SPEED-Bench 评测报告 (`{run_id}`)",
        "",
        f"- **数据集**：`nvidia/SPEED-Bench` (`{cfg.get('config')}`)，样本数 `{spec.get('completed_requests', 0)}`",
        f"- **后端 / 模型**：`{cfg.get('backend')}` / `{cfg.get('model')}` (`{cfg.get('base_url')}`)",
        f"- **平均 Acceptance Length (AL)**：`{spec.get('Average_AL')}` tokens/step",
        f"- **平均 Draft 接受率**：`{spec.get('Average_Draft_Acceptance')}`",
        f"- **端到端 Output TPS**：`{timing.get('Output TPS')}` tok/s",
        "",
        "## 分类统计（Domain / Entropy）",
        "",
        "| Category | N | Avg Prompt | Avg Output | AL (tok/step) | Draft Accept | TTFT (s) | Prefill (tok/s) | Decode (tok/s) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for cat, item in spec.get("Category_Breakdown", {}).items():
        lines.append(
            f"| {cat} | {item['count']} | {item['avg_prompt_tokens']} | {item['avg_output_tokens']} | "
            f"{item['avg_acceptance_length']} | {item['avg_draft_acceptance_rate']} | "
            f"{item['avg_ttft_seconds']} | {item['avg_prefill_tok_s']} | {item['avg_decode_tok_s']} |"
        )
    return "\n".join(lines) + "\n"


def run_speedbench_suite(
    *,
    run_id: str,
    backend: str,
    base_url: str,
    model: str,
    config_name: str,
    dataset_path: Path | None = None,
    data_dir: Path | None = None,
    num_samples: int | None = None,
    quick: bool = False,
    categories: list[str] | None = None,
    max_turns: int | None = None,
    output_tokens: int = 16384,
    temperature: float | None = None,
    top_p: float | None = None,
    top_k: int | None = None,
    min_p: float | None = None,
    repeat_penalty: float | None = None,
    presence_penalty: float | None = None,
    reasoning_effort: str | None = None,
    seed: int = 380027,
    num_ctx: int | None = None,
    num_batch: int | None = None,
    cold_kv: bool = True,
    keep_alive: str | int = "5m",
    api_key: str | None = None,
    resume: bool = False,
    plan: bool = False,
    ollama_log: Path = DEFAULT_OLLAMA_LOG,
) -> dict[str, Any]:
    """Run or plan a full/quick SPEED-Bench evaluation and persist canonical outputs."""
    if Path(run_id).name != run_id:
        raise ValueError(f"run-id must be a single directory name, got: {run_id}")

    effective_samples = num_samples
    if quick and effective_samples is None:
        effective_samples = QUICK_DEFAULTS.get(config_name, 12)

    sampling_snapshot: dict[str, Any] = {
        "max_tokens": output_tokens,
        "seed": seed,
    }
    overrides = {
        "temperature": temperature,
        "top_p": top_p,
        "top_k": top_k,
        "min_p": min_p,
        "repeat_penalty": repeat_penalty,
        "presence_penalty": presence_penalty,
    }
    has_sampler_override = False
    for k, v in overrides.items():
        if v is not None:
            sampling_snapshot[k] = v
            has_sampler_override = True
    if not has_sampler_override:
        sampling_snapshot["use_model_defaults"] = True
    if reasoning_effort is not None:
        sampling_snapshot["reasoning_effort"] = reasoning_effort

    config_snapshot = {
        "schema": "speedbench/v1.1",
        "backend": backend,
        "base_url": base_url.rstrip("/"),
        "model": model,
        "config": config_name,
        "dataset_path": str(dataset_path) if dataset_path else None,
        "num_samples": effective_samples,
        "quick": quick,
        "categories": categories,
        "max_turns": max_turns,
        "sampling": sampling_snapshot,
        "num_ctx": num_ctx,
        "num_batch": num_batch,
        "cold_kv": cold_kv,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }

    if plan:
        return {
            "mode": "offline_plan",
            "run_id": run_id,
            "configuration": config_snapshot,
            "network_requests": 0,
        }

    requests = load_speedbench_requests(
        dataset_path if dataset_path is not None else config_name,
        data_dir=data_dir,
        num_samples=effective_samples,
        categories=categories,
        max_turns=max_turns,
    )
    preflight = check_backend_ready(backend, base_url, model=model if backend == "ollama" else None, api_key=api_key)

    run_dir = ROOT / "runs" / run_id
    results_path = run_dir / "results.jsonl"
    responses_path = run_dir / "specbench_responses.jsonl"
    state_path = run_dir / "state.json"

    completed_ids: set[str] = set()
    existing_rows: list[dict[str, Any]] = []
    if run_dir.exists():
        if not resume:
            raise FileExistsError(f"Run directory already exists: {run_dir} (pass --resume to continue)")
        saved_cfg = json.loads((run_dir / "configuration.json").read_text(encoding="utf-8"))
        if saved_cfg.get("sampling") != config_snapshot["sampling"] or saved_cfg.get("config") != config_snapshot["config"]:
            raise ValueError("Resume configuration mismatch against existing configuration.json")
        if results_path.exists():
            for line in results_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                existing_rows.append(row)
                if row.get("event") == "request_end" and row.get("status") == "ok":
                    completed_ids.add(row["question_id"])
    else:
        if resume:
            raise FileNotFoundError(f"Cannot --resume missing run directory: {run_dir}")
        run_dir.mkdir(parents=True)
        (run_dir / "raw").mkdir()
        atomic_write_json(run_dir / "configuration.json", config_snapshot)
        atomic_write_json(run_dir / "preflight.json", preflight)

    state = {
        "status": "running",
        "pid": os.getpid(),
        "total_requests": len(requests),
        "completed_count": len(completed_ids),
        "updated_at": utc_now(),
    }
    atomic_write_json(state_path, state)

    stop_flag = False

    def _on_sig(signum: int, _frame: Any) -> None:
        nonlocal stop_flag
        stop_flag = True
        raise KeyboardInterrupt(f"signal {signum}")

    prev_sigterm = signal.signal(signal.SIGTERM, _on_sig)
    try:
        for req in requests:
            qid = str(req["question_id"])
            if qid in completed_ids:
                continue

            append_jsonl(
                results_path,
                {
                    "event": "request_start",
                    "time": utc_now(),
                    "question_id": qid,
                    "category": req["category"],
                    "turns_count": len(req["turns"]),
                },
            )
            messages: list[dict[str, str]] = []
            turn_metrics: list[dict[str, Any]] = []
            nonce_prefix = f"[run={run_id} qid={qid}] " if cold_kv else ""

            for turn_idx, user_text in enumerate(req["turns"]):
                prompt_text = (nonce_prefix + user_text) if (turn_idx == 0 and cold_kv and backend == "ollama") else user_text
                messages.append({"role": "user", "content": prompt_text})
                if backend == "ollama":
                    tm = stream_ollama_chat_turn(
                        base_url,
                        model,
                        messages,
                        max_tokens=output_tokens,
                        temperature=temperature,
                        top_p=top_p,
                        top_k=top_k,
                        min_p=min_p,
                        repeat_penalty=repeat_penalty,
                        seed=seed,
                        presence_penalty=presence_penalty,
                        num_ctx=num_ctx,
                        num_batch=num_batch,
                        keep_alive=keep_alive,
                        ollama_log=ollama_log,
                    )
                else:
                    tm = stream_llama_server_chat_turn(
                        base_url,
                        model,
                        messages,
                        max_tokens=output_tokens,
                        temperature=temperature,
                        top_p=top_p,
                        top_k=top_k,
                        min_p=min_p,
                        repeat_penalty=repeat_penalty,
                        seed=seed,
                        presence_penalty=presence_penalty,
                        reasoning_effort=reasoning_effort,
                        cache_prompt=(not cold_kv) or (turn_idx > 0),
                        api_key=api_key,
                    )
                messages.append({"role": "assistant", "content": tm["content"]})
                turn_metrics.append({k: v for k, v in tm.items() if k != "token_times"})

            # Aggregate multi-turn record for this request
            total_prompt = sum(t["prompt_tokens"] for t in turn_metrics)
            total_out = sum(t["output_tokens"] for t in turn_metrics)
            total_pre_s = sum(t["prefill_seconds"] for t in turn_metrics)
            total_dec_s = sum(t["decode_seconds"] for t in turn_metrics)
            total_wall_s = sum(t["wall_seconds"] for t in turn_metrics)
            row = {
                "event": "request_end",
                "status": "ok",
                "time": utc_now(),
                "question_id": qid,
                "category": req["category"],
                "sub_category": req.get("sub_category", ""),
                "turns_count": len(turn_metrics),
                "prompt_tokens": total_prompt,
                "output_tokens": total_out,
                "cached_tokens": sum(t.get("cached_tokens", 0) for t in turn_metrics),
                "prefill_seconds": total_pre_s,
                "decode_seconds": total_dec_s,
                "prefill_tok_s": (total_prompt / total_pre_s) if total_pre_s > 0 else None,
                "decode_tok_s": (total_out / total_dec_s) if total_dec_s > 0 else None,
                "ttft_seconds": turn_metrics[0]["ttft_seconds"],
                "wall_seconds": total_wall_s,
                "acceptance_length": statistics.mean(t["acceptance_length"] for t in turn_metrics),
                "draft_acceptance_rate": statistics.mean(t["draft_acceptance_rate"] for t in turn_metrics),
                "finish_reason": turn_metrics[-1]["finish_reason"],
                "resources": resource_snapshot(),
            }
            append_jsonl(results_path, row)
            append_jsonl(
                responses_path,
                {
                    "question_id": qid,
                    "category": req["category"],
                    "turns": req["turns"],
                    "choices": [{"index": 0, "turns": [m["content"] for m in messages if m["role"] == "assistant"]}],
                },
            )
            existing_rows.append(row)
            completed_ids.add(qid)
            state.update(completed_count=len(completed_ids), last_question_id=qid, updated_at=utc_now())
            atomic_write_json(state_path, state)

        aggregated = aggregate_speedbench_metrics(existing_rows)
        atomic_write_json(run_dir / "timing.json", aggregated["timing"])
        atomic_write_json(run_dir / "acceptance_rate.json", aggregated["acceptance_rate"])
        atomic_write_json(run_dir / "specbench.json", aggregated["specbench"])
        atomic_write_json(run_dir / "scorecard.json", aggregated)
        (run_dir / "REPORT_CN.md").write_text(
            render_report_cn(run_id, config_snapshot, aggregated), encoding="utf-8"
        )
        completed_rows = [r for r in existing_rows if r.get("event") == "request_end" and r.get("status") == "ok"]
        csv_fields = [
            "question_id",
            "category",
            "sub_category",
            "turns_count",
            "prompt_tokens",
            "output_tokens",
            "ttft_seconds",
            "prefill_tok_s",
            "decode_tok_s",
            "wall_seconds",
            "acceptance_length",
            "draft_acceptance_rate",
            "finish_reason",
        ]
        csv_tmp = run_dir / "summary.csv.tmp"
        with csv_tmp.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=csv_fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(completed_rows)
        os.replace(csv_tmp, run_dir / "summary.csv")

        state.update(status="complete", updated_at=utc_now())
        atomic_write_json(state_path, state)
        return {"run_dir": str(run_dir), "state": state, **aggregated}
    except BaseException as exc:
        state.update(
            status="interrupted" if isinstance(exc, KeyboardInterrupt) or stop_flag else "failed",
            error=f"{type(exc).__name__}: {exc}",
            updated_at=utc_now(),
        )
        atomic_write_json(state_path, state)
        raise
    finally:
        signal.signal(signal.SIGTERM, prev_sigterm)


def build_common_parser(description: str) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--backend", choices=("ollama", "llama-server"), default="ollama")
    parser.add_argument("--base-url", default=None, help="Server base URL (defaults: 11434 for ollama, 8080 for llama-server)")
    parser.add_argument("--model", default="inkling-2-mini:latest")
    parser.add_argument("--config", choices=SPEEDBENCH_CONFIGS, default="qualitative")
    parser.add_argument("--dataset-path", type=Path, default=None, help="Explicit local SPEED-Bench JSONL/parquet path")
    parser.add_argument("--data-dir", type=Path, default=None, help="Root folder containing prepared SPEED-Bench splits")
    parser.add_argument("--quick", action="store_true", help="Run stratified quick subset suited for Apple Silicon")
    parser.add_argument("--num-samples", type=int, default=None, help="Explicit stratified sample count")
    parser.add_argument("--categories", nargs="+", default=None, help="Filter specific SPEED-Bench categories")
    parser.add_argument("--max-turns", type=int, default=None, help="Cap turns per multi-turn conversation")
    parser.add_argument("--output-tokens", type=int, default=16384)
    parser.add_argument("--temperature", type=float, default=None)
    parser.add_argument("--top-p", type=float, default=None)
    parser.add_argument("--top-k", type=int, default=None)
    parser.add_argument("--min-p", type=float, default=None)
    parser.add_argument("--repeat-penalty", type=float, default=None)
    parser.add_argument("--presence-penalty", type=float, default=None)
    parser.add_argument("--reasoning-effort", default=None)
    parser.add_argument("--seed", type=int, default=380027)
    parser.add_argument("--num-ctx", type=int, default=None)
    parser.add_argument("--num-batch", type=int, default=None)
    parser.add_argument("--warm-kv", action="store_true", help="Allow cross-request prefix reuse (default: cold KV)")
    parser.add_argument("--keep-alive", default="5m")
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--plan", action="store_true", help="Print offline SPEED-Bench execution plan")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_common_parser(__doc__ or "SPEED-Bench runner")
    args = parser.parse_args(argv)
    base_url = args.base_url or ("http://127.0.0.1:11434" if args.backend == "ollama" else "http://127.0.0.1:8080")
    result = run_speedbench_suite(
        run_id=args.run_id,
        backend=args.backend,
        base_url=base_url,
        model=args.model,
        config_name=args.config,
        dataset_path=args.dataset_path,
        data_dir=args.data_dir,
        num_samples=args.num_samples,
        quick=args.quick,
        categories=args.categories,
        max_turns=args.max_turns,
        output_tokens=args.output_tokens,
        temperature=args.temperature,
        top_p=args.top_p,
        top_k=args.top_k,
        min_p=args.min_p,
        repeat_penalty=args.repeat_penalty,
        presence_penalty=args.presence_penalty,
        reasoning_effort=args.reasoning_effort,
        seed=args.seed,
        num_ctx=args.num_ctx,
        num_batch=args.num_batch,
        cold_kv=not args.warm_kv,
        keep_alive=args.keep_alive,
        api_key=args.api_key,
        resume=args.resume,
        plan=args.plan,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
