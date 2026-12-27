#!/usr/bin/env python3
"""NVIDIA SPEED-Bench suite runner for local macOS LLM runtimes (Ollama & llama-server)."""

from __future__ import annotations

import argparse
from collections.abc import Iterator
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import signal
import statistics
from typing import Any
import urllib.error
import urllib.request  # noqa: F401

try:
    from scripts.benchmark import benchmark_io, benchmark_memory, speedbench_backends, speedbench_metrics
except ModuleNotFoundError:
    import benchmark_io  # type: ignore[no-redef]
    import benchmark_memory  # type: ignore[no-redef]
    import speedbench_backends  # type: ignore[no-redef]
    import speedbench_metrics  # type: ignore[no-redef]

utc_now = benchmark_io.utc_now
atomic_json = benchmark_io.atomic_json
atomic_write_json = benchmark_io.atomic_write_json
atomic_csv = benchmark_io.atomic_csv
atomic_text = benchmark_io.atomic_text
append_jsonl = benchmark_io.append_jsonl
read_json = benchmark_io.read_json
read_jsonl = benchmark_io.read_jsonl
run_command = benchmark_io.run_command

ROOT = Path(__file__).resolve().parents[2]
LOCAL_DATA_DIR = speedbench_metrics.LOCAL_DATA_DIR
SPEC_LOG_RE = speedbench_backends.SPEC_LOG_RE
TURNS_PLACEHOLDER = speedbench_metrics.TURNS_PLACEHOLDER
DEFAULT_OLLAMA_LOG = speedbench_backends.DEFAULT_OLLAMA_LOG
SPEEDBENCH_CONFIGS = speedbench_metrics.SPEEDBENCH_CONFIGS
QUICK_DEFAULTS = speedbench_metrics.QUICK_DEFAULTS

resolve_split_file = speedbench_metrics.resolve_split_file
stratified_select = speedbench_metrics.stratified_select
_compute_stats = speedbench_metrics._compute_stats
aggregate_speedbench_metrics = speedbench_metrics.aggregate_speedbench_metrics
render_report_cn = speedbench_metrics.render_report_cn
parse_ollama_spec_stats = speedbench_backends.parse_ollama_spec_stats


def resolve_data_dir(explicit: str | Path | None = None) -> Path:
    return speedbench_metrics.resolve_data_dir(explicit, root=ROOT)


def load_speedbench_requests(
    config_or_path: str | Path,
    *,
    data_dir: str | Path | None = None,
    num_samples: int | None = None,
    categories: list[str] | None = None,
    max_turns: int | None = None,
) -> list[dict[str, Any]]:
    resolved_dir = Path(data_dir) if data_dir is not None else resolve_data_dir(None)
    return speedbench_metrics.load_speedbench_requests(
        config_or_path,
        data_dir=resolved_dir,
        num_samples=num_samples,
        categories=categories,
        max_turns=max_turns,
    )


def _http_get_json(url: str, timeout: float = 15.0, headers: dict[str, str] | None = None) -> Any:
    return speedbench_backends.http_get_json(url, timeout=timeout, headers=headers)


def check_backend_ready(
    backend: str,
    base_url: str,
    model: str | None = None,
    api_key: str | None = None,
) -> dict[str, Any]:
    return speedbench_backends.check_backend_ready(backend, base_url, model=model, api_key=api_key, get_json_fn=_http_get_json)


def resource_snapshot() -> dict[str, Any]:
    return benchmark_memory.raw_resource_snapshot()


def stream_ollama_chat_turn(
    base_url: str,
    model: str,
    messages: list[dict[str, str]],
    **kwargs: Any,
) -> dict[str, Any]:
    return speedbench_backends.stream_ollama_chat_turn(base_url, model, messages, **kwargs)


def stream_llama_server_chat_turn(
    base_url: str,
    model: str,
    messages: list[dict[str, str]],
    **kwargs: Any,
) -> dict[str, Any]:
    return speedbench_backends.stream_llama_server_chat_turn(base_url, model, messages, **kwargs)


# Compare the experiment contract, not incidental provenance like the script
# SHA or platform display string. Older snapshots lack some recorded settings.
try:
    from scripts.benchmark.speedbench_resume import (
        _RESUME_FIELDS,
        _index_selected_requests,
        _is_text_list,
        _journal_rows,
        _read_resume_journals,
        _require_record_fields,
        _verify_prefill_basis,
        _verify_response,
        _verify_result,
        _verify_resume_config,
        _verify_resume_state,
    )
except ModuleNotFoundError:
    from speedbench_resume import (
        _RESUME_FIELDS,
        _index_selected_requests,
        _is_text_list,
        _journal_rows,
        _read_resume_journals,
        _require_record_fields,
        _verify_prefill_basis,
        _verify_response,
        _verify_result,
        _verify_resume_config,
        _verify_resume_state,
    )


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
        "keep_alive": keep_alive,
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

    run_dir = ROOT / "runs" / run_id
    results_path = run_dir / "results.jsonl"
    responses_path = run_dir / "specbench_responses.jsonl"
    state_path = run_dir / "state.json"

    saved_cfg = None
    if run_dir.exists():
        if not resume:
            raise FileExistsError(f"Run directory already exists: {run_dir} (pass --resume to continue)")
        saved_cfg = json.loads((run_dir / "configuration.json").read_text(encoding="utf-8"))
        if not isinstance(saved_cfg, dict):
            raise ValueError("Resume configuration mismatch: configuration.json is not an object")
        _verify_resume_config(saved_cfg, config_snapshot)
    elif resume:
        raise FileNotFoundError(f"Cannot --resume missing run directory: {run_dir}")

    requests = load_speedbench_requests(
        dataset_path if dataset_path is not None else config_name,
        data_dir=data_dir,
        num_samples=effective_samples,
        categories=categories,
        max_turns=max_turns,
    )
    selected, fingerprint = _index_selected_requests(requests)
    config_snapshot["request_set_sha256"] = fingerprint
    completed_ids: set[str] = set()
    existing_rows: list[dict[str, Any]] = []
    if saved_cfg is not None:
        legacy = "request_set_sha256" not in saved_cfg
        if not legacy and saved_cfg["request_set_sha256"] != fingerprint:
            raise ValueError("Resume configuration mismatch (request_set_sha256) against existing configuration.json")
        existing_rows, completed_ids = _read_resume_journals(
            results_path, responses_path, state_path, selected, legacy=legacy,
        )
        if backend == "llama-server":
            _verify_prefill_basis(existing_rows)

    # Refuse drift before reaching even the read-only backend preflight.
    preflight = check_backend_ready(backend, base_url, model=model if backend == "ollama" else None, api_key=api_key)
    if saved_cfg is None:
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
            total_processed_prompt = sum(
                t.get("processed_prompt_tokens", t["prompt_tokens"]) for t in turn_metrics
            )
            total_out = sum(t["output_tokens"] for t in turn_metrics)
            # Missing per-turn time is encoded as zero. A fully cached turn may
            # legitimately contribute no work and no time; a processed turn may not.
            valid_prefill = all(
                math.isfinite(t["prefill_seconds"]) and
                (t["prefill_seconds"] > 0 or (
                    t["prefill_seconds"] == 0 and t.get("processed_prompt_tokens", t["prompt_tokens"]) == 0
                ))
                for t in turn_metrics
            )
            total_pre_s = sum(t["prefill_seconds"] for t in turn_metrics) if valid_prefill else 0.0
            # A zero time is the adapter's missing-decode sentinel. Do not divide
            # all generated tokens by only the durations we happened to observe.
            total_dec_s = (
                sum(t["decode_seconds"] for t in turn_metrics)
                if all(0 < t["decode_seconds"] < math.inf for t in turn_metrics if t["output_tokens"] > 0)
                else 0.0
            )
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
                "prefill_tok_s": (total_processed_prompt / total_pre_s) if total_pre_s > 0 else None,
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
        atomic_text(
            run_dir / "REPORT_CN.md",
            render_report_cn(run_id, config_snapshot, aggregated),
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
        atomic_csv(run_dir / "summary.csv", csv_fields, completed_rows)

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
