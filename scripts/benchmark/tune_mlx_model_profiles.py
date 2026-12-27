"""Profile tuning helpers extracted from tune_mlx_model.py."""

from __future__ import annotations

import json
import statistics
import time
from pathlib import Path
from typing import Any

try:
    import scripts.benchmark.tune_mlx_model as _parent
except ModuleNotFoundError:
    import tune_mlx_model as _parent

def __getattr__(name: str):
    return getattr(_parent, name)

DEFAULT_OLLAMA_LOG = _parent.DEFAULT_OLLAMA_LOG
_apply_to_ollama = _parent._apply_to_ollama
_create_ollama_tag = _parent._create_ollama_tag
_remove_ollama_tag = _parent._remove_ollama_tag
atomic_write_json = _parent.atomic_write_json
check_backend_ready = _parent.check_backend_ready
has_repetition_loop = _parent.has_repetition_loop
load_speedbench_requests = _parent.load_speedbench_requests
pick_best_sampler = _parent.pick_best_sampler
resolve_template_str = _parent.resolve_template_str
resource_snapshot = _parent.resource_snapshot
start_managed_server = _parent.start_managed_server
stop_process_group = _parent.stop_process_group
stream_llama_server_chat_turn = _parent.stream_llama_server_chat_turn
stream_ollama_chat_turn = _parent.stream_ollama_chat_turn
utc_now = _parent.utc_now

def _start_managed_server(
    profile: dict[str, Any],
    env_defaults: dict[str, str],
    *,
    port: int,
    draft_block_size: int | None,
    warm_kv: bool,
    log_path: Path,
) -> tuple[Any, str]:
    proc, model_id, _ = start_managed_server(
        profile,
        env_defaults,
        port=port,
        draft_block_size=draft_block_size,
        warm_kv=warm_kv,
        log_path=log_path,
    )
    return proc, model_id


def _qualitative_row(request: dict[str, Any], turn: dict[str, Any], *, draft: bool = False) -> dict[str, Any]:
    fields = ("output_tokens", "decode_tok_s", "acceptance_length", "finish_reason")
    if draft:
        fields = ("output_tokens", "decode_tok_s", "prefill_tok_s", "acceptance_length",
                  "draft_acceptance_rate", "finish_reason")
    return {
        "question_id": request["question_id"],
        "category": request["category"],
        **{field: turn[field] for field in fields},
        "loop": has_repetition_loop(turn["content"]),
    }


def _speed_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    decode_rates = [row["decode_tok_s"] for row in rows if row["decode_tok_s"]]
    return {
        "avg_decode_tok_s": round(statistics.mean(decode_rates), 2) if decode_rates else None,
        "avg_al": round(statistics.mean(row["acceptance_length"] for row in rows), 4),
    }


def _draft_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        **_speed_summary(rows),
        "avg_draft_accept": round(statistics.mean(row["draft_acceptance_rate"] for row in rows), 4),
        "rows": rows,
    }


def _sampler_summary(profile: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "profile": profile["name"],
        "params": profile,
        "natural_stops": sum(1 for row in rows if row["finish_reason"] == "stop"),
        "loops": sum(1 for row in rows if row["loop"]),
        **_speed_summary(rows),
        "rows": rows,
    }


def _tune_ollama_profile(
    *,
    profile_name: str,
    profile: dict[str, Any],
    env_defaults: dict[str, str],
    run_dir: Path,
    base_url: str,
    model_name: str,
    num_ctx: int,
    draft_predicts: list[int],
    num_batches: list[int],
    qual_samples: int,
    apply_modelfile: bool,
) -> dict[str, Any]:
    check_backend_ready("ollama", base_url, model=model_name)
    sweep = profile.get("tuning_sweep") or {}
    sampler_profiles = sweep.get("sampler_candidates") or [profile.get("native_sampler") or {}]
    modelfile_cfg = profile.get("ollama_modelfile") or {}
    tag_prefix = model_name.split(":")[0]

    qual = load_speedbench_requests("qualitative", categories=sweep.get("qual_categories"), num_samples=qual_samples)
    long_reqs: list[tuple[str, dict[str, Any]]] = []
    for item in sweep.get("long_context_splits") or []:
        split_name = str(item["config"])
        loaded = load_speedbench_requests(split_name, num_samples=int(item.get("num_samples", 1)))
        long_reqs.extend((split_name, r) for r in loaded)

    mtp_results: list[dict[str, Any]] = []
    for d in draft_predicts:
        tag = f"{tag_prefix}:tune-d{d}"
        _create_ollama_tag(
            model_name, tag, num_ctx=num_ctx, num_batch=1024, draft_num_predict=d, modelfile_cfg=modelfile_cfg
        )
        rows = []
        try:
            for req in qual:
                tm = stream_ollama_chat_turn(
                    base_url,
                    tag,
                    [{"role": "user", "content": f"[tune-d{d}-{req['question_id']}] " + req["turns"][0]}],
                    max_tokens=4096,
                    temperature=0.0,
                    top_p=1.0,
                    top_k=1,
                    min_p=0.0,
                    repeat_penalty=1.0,
                    presence_penalty=0.0,
                    num_ctx=num_ctx,
                    num_batch=1024,
                    seed=380027,
                    keep_alive="1m",
                    ollama_log=DEFAULT_OLLAMA_LOG,
                )
                rows.append(_qualitative_row(req, tm, draft=True))
        finally:
            _remove_ollama_tag(tag)
        mtp_results.append({
            "draft_num_predict": d,
            **_draft_summary(rows),
        })

    valid_mtp = [m for m in mtp_results if m["avg_decode_tok_s"] is not None]
    best_mtp = max(valid_mtp, key=lambda x: x["avg_decode_tok_s"]) if valid_mtp else mtp_results[-1]

    batch_results: list[dict[str, Any]] = []
    for b in num_batches:
        tag = f"{tag_prefix}:tune-b{b}"
        _create_ollama_tag(
            model_name,
            tag,
            num_ctx=num_ctx,
            num_batch=b,
            draft_num_predict=best_mtp["draft_num_predict"],
            modelfile_cfg=modelfile_cfg,
        )
        rows = []
        try:
            for split_name, req in long_reqs:
                tm = stream_ollama_chat_turn(
                    base_url,
                    tag,
                    [{"role": "user", "content": f"[tune-b{b}-{req['question_id']}] " + req["turns"][0]}],
                    max_tokens=256,
                    temperature=0.0,
                    top_p=1.0,
                    top_k=1,
                    min_p=0.0,
                    repeat_penalty=1.0,
                    presence_penalty=0.0,
                    num_ctx=num_ctx,
                    num_batch=b,
                    seed=380027,
                    keep_alive="1m",
                    ollama_log=DEFAULT_OLLAMA_LOG,
                )
                rows.append({
                    "split": split_name,
                    "question_id": req["question_id"],
                    "prompt_tokens": tm["prompt_tokens"],
                    "prefill_tok_s": tm["prefill_tok_s"],
                    "decode_tok_s": tm["decode_tok_s"],
                    "ttft_seconds": tm["ttft_seconds"],
                    "acceptance_length": tm["acceptance_length"],
                })
        finally:
            _remove_ollama_tag(tag)
        pre_rates = [r["prefill_tok_s"] for r in rows if r["prefill_tok_s"]]
        batch_results.append({
            "num_batch": b,
            "avg_prefill_tok_s": round(statistics.mean(pre_rates), 2) if pre_rates else None,
            "rows": rows,
        })

    valid_batch = [b for b in batch_results if b["avg_prefill_tok_s"] is not None]
    best_batch = max(valid_batch, key=lambda x: x["avg_prefill_tok_s"]) if valid_batch else {"num_batch": 1024}

    sampler_results: list[dict[str, Any]] = []
    cache_probe: dict[str, Any] = {}
    eval_tag = f"{tag_prefix}:tune-sampler"
    _create_ollama_tag(
        model_name,
        eval_tag,
        num_ctx=num_ctx,
        num_batch=best_batch["num_batch"],
        draft_num_predict=best_mtp["draft_num_predict"],
        modelfile_cfg=modelfile_cfg,
    )
    try:
        qual_max_out = int((profile.get("output_policy") or {}).get("qualitative", 16384))
        for sp in sampler_profiles:
            rows = []
            for req in qual:
                tm = stream_ollama_chat_turn(
                    base_url,
                    eval_tag,
                    [{"role": "user", "content": req["turns"][0]}],
                    max_tokens=qual_max_out,
                    temperature=sp["temperature"],
                    top_p=sp["top_p"],
                    top_k=sp["top_k"],
                    min_p=sp["min_p"],
                    repeat_penalty=sp["repeat_penalty"],
                    presence_penalty=sp["presence_penalty"],
                    num_ctx=num_ctx,
                    num_batch=best_batch["num_batch"],
                    seed=380027,
                    keep_alive="5m",
                    ollama_log=DEFAULT_OLLAMA_LOG,
                )
                rows.append(_qualitative_row(req, tm))
            sampler_results.append(_sampler_summary(sp, rows))

        if sweep.get("cache_probe") == "ollama_prefix":
            sys_doc = long_reqs[0][1]["turns"][0][:12000] if long_reqs else ("Reference context line.\n" * 600)
            log_before = DEFAULT_OLLAMA_LOG.stat().st_size if DEFAULT_OLLAMA_LOG.exists() else 0
            msgs: list[dict[str, str]] = [
                {"role": "system", "content": sys_doc},
                {"role": "user", "content": "Acknowledge receipt in one short sentence."},
            ]
            turn1 = stream_ollama_chat_turn(
                base_url, eval_tag, msgs, max_tokens=64, num_ctx=num_ctx,
                num_batch=best_batch["num_batch"], seed=380027, keep_alive="5m", ollama_log=DEFAULT_OLLAMA_LOG,
            )
            msgs.append({"role": "assistant", "content": turn1["content"]})
            msgs.append({"role": "user", "content": "Now state one key constraint from that context in 10 words."})
            turn2 = stream_ollama_chat_turn(
                base_url, eval_tag, msgs, max_tokens=64, num_ctx=num_ctx,
                num_batch=best_batch["num_batch"], seed=380027, keep_alive="5m", ollama_log=DEFAULT_OLLAMA_LOG,
            )
            log_slice = ""
            if DEFAULT_OLLAMA_LOG.exists():
                with DEFAULT_OLLAMA_LOG.open("r", encoding="utf-8", errors="replace") as fh:
                    fh.seek(log_before)
                    log_slice = fh.read()
            cache_probe = {
                "turn1_prompt_tokens": turn1["prompt_tokens"],
                "turn1_ttft_seconds": turn1["ttft_seconds"],
                "turn2_prompt_tokens": turn2["prompt_tokens"],
                "turn2_ttft_seconds": turn2["ttft_seconds"],
                "cache_hit_logged": ('msg="cache hit"' in log_slice),
                "cache_log_lines": [ln for ln in log_slice.splitlines() if "prefix_cache.go" in ln],
            }
    finally:
        _remove_ollama_tag(eval_tag)

    best_sampler = pick_best_sampler(sampler_results)
    scorecard = {
        "tuned_at": utc_now(),
        "profile": profile_name,
        "backend": "ollama",
        "model": model_name,
        "num_ctx": num_ctx,
        "mtp_sweep": mtp_results,
        "batch_sweep_long_context": batch_results,
        "recommended_runtime": {
            "num_ctx": num_ctx,
            "draft_num_predict": best_mtp["draft_num_predict"],
            "num_batch": best_batch["num_batch"],
        },
        "sampler_sweep": sampler_results,
        "recommended_sampler": best_sampler["params"],
        "prefix_cache_probe": cache_probe,
        "resources": resource_snapshot(),
    }
    atomic_write_json(run_dir / "tuning_scorecard.json", scorecard)
    if apply_modelfile:
        _apply_to_ollama(
            model_name,
            num_ctx=num_ctx,
            num_batch=best_batch["num_batch"],
            draft_num_predict=best_mtp["draft_num_predict"],
            sampler=best_sampler["params"],
            modelfile_cfg=modelfile_cfg,
            env_defaults=env_defaults,
        )
    return {
        "profile": profile_name,
        "applied_to_ollama": apply_modelfile,
        "recommended_runtime": scorecard["recommended_runtime"],
        "recommended_sampler": scorecard["recommended_sampler"],
        "prefix_cache_probe": cache_probe,
    }


def _tune_managed_server_profile(
    *,
    profile_name: str,
    profile: dict[str, Any],
    env_defaults: dict[str, str],
    run_dir: Path,
    port: int,
    block_sizes: list[int],
    reasoning_effort: str | None,
    qual_samples: int,
) -> dict[str, Any]:
    sweep = profile.get("tuning_sweep") or {}
    sampler_profiles = sweep.get("sampler_candidates") or [profile.get("native_sampler") or {}]
    qual = load_speedbench_requests("qualitative", categories=sweep.get("qual_categories"), num_samples=qual_samples)
    long32 = load_speedbench_requests("throughput_32k", num_samples=1)
    base_url = f"http://127.0.0.1:{port}"
    qual_max_out = int((profile.get("output_policy") or {}).get("qualitative", 16384))

    mtp_profiles = [
        {"name": "mtp_off" if b == 0 else f"mtp_bs{b}", "block_size": (None if b == 0 else b)}
        for b in block_sizes
    ]

    mtp_results: list[dict[str, Any]] = []
    for prof in mtp_profiles:
        proc = None
        try:
            proc, model_id = _start_managed_server(
                profile, env_defaults, port=port, draft_block_size=prof["block_size"], warm_kv=False,
                log_path=run_dir / f"{prof['name']}.server.log",
            )
            rows = []
            for req in qual[:4]:
                tm = stream_llama_server_chat_turn(
                    base_url,
                    model_id,
                    [{"role": "user", "content": req["turns"][0]}],
                    max_tokens=4096,
                    temperature=0.0,
                    top_p=1.0,
                    top_k=1,
                    min_p=0.0,
                    repeat_penalty=1.0,
                    seed=380027,
                    presence_penalty=0.0,
                    reasoning_effort=reasoning_effort,
                    cache_prompt=False,
                )
                rows.append(_qualitative_row(req, tm, draft=True))
            mtp_results.append({
                "profile": prof["name"],
                "block_size": prof["block_size"],
                **_draft_summary(rows),
            })
        finally:
            stop_process_group(proc)
            time.sleep(2.0)

    valid_mtp = [m for m in mtp_results if m["avg_decode_tok_s"] is not None]
    best_mtp = max(valid_mtp, key=lambda x: x["avg_decode_tok_s"]) if valid_mtp else mtp_results[0]

    sampler_results: list[dict[str, Any]] = []
    proc = None
    try:
        proc, model_id = _start_managed_server(
            profile, env_defaults, port=port, draft_block_size=best_mtp["block_size"], warm_kv=False,
            log_path=run_dir / "sampler.server.log",
        )
        for sp in sampler_profiles:
            rows = []
            for req in qual:
                tm = stream_llama_server_chat_turn(
                    base_url,
                    model_id,
                    [{"role": "user", "content": req["turns"][0]}],
                    max_tokens=qual_max_out,
                    temperature=sp["temperature"],
                    top_p=sp["top_p"],
                    top_k=sp["top_k"],
                    min_p=sp["min_p"],
                    repeat_penalty=sp["repeat_penalty"],
                    seed=380027,
                    presence_penalty=sp["presence_penalty"],
                    reasoning_effort=reasoning_effort,
                    cache_prompt=False,
                )
                rows.append(_qualitative_row(req, tm))
            sampler_results.append(_sampler_summary(sp, rows))
    finally:
        stop_process_group(proc)
        time.sleep(2.0)

    best_sampler = pick_best_sampler(sampler_results)

    apc_probe: dict[str, Any] = {}
    long_32k_res: dict[str, Any] = {}
    if sweep.get("cache_probe") == "apc":
        proc = None
        try:
            proc, model_id = _start_managed_server(
                profile, env_defaults, port=port, draft_block_size=best_mtp["block_size"], warm_kv=True,
                log_path=run_dir / "apc_probe.server.log",
            )
            prefix = f"{profile_name} APC probe reference entry.\n" * 250
            sp = best_sampler["params"]
            cold = stream_llama_server_chat_turn(
                base_url, model_id, [{"role": "user", "content": prefix + "\n\nQuestion A: Reply only OK."}],
                max_tokens=32, temperature=sp["temperature"], top_p=sp["top_p"], top_k=sp["top_k"],
                min_p=sp["min_p"], repeat_penalty=sp["repeat_penalty"], presence_penalty=sp["presence_penalty"],
                reasoning_effort=reasoning_effort, seed=380027, cache_prompt=True,
            )
            warm = stream_llama_server_chat_turn(
                base_url, model_id, [{"role": "user", "content": prefix + "\n\nQuestion B: Reply only YES."}],
                max_tokens=32, temperature=sp["temperature"], top_p=sp["top_p"], top_k=sp["top_k"],
                min_p=sp["min_p"], repeat_penalty=sp["repeat_penalty"], presence_penalty=sp["presence_penalty"],
                reasoning_effort=reasoning_effort, seed=380027, cache_prompt=True,
            )
            if long32:
                tm32 = stream_llama_server_chat_turn(
                    base_url, model_id, [{"role": "user", "content": long32[0]["turns"][0]}],
                    max_tokens=256, temperature=sp["temperature"], top_p=sp["top_p"], top_k=sp["top_k"],
                    min_p=sp["min_p"], repeat_penalty=sp["repeat_penalty"], presence_penalty=sp["presence_penalty"],
                    reasoning_effort=reasoning_effort, seed=380027, cache_prompt=False,
                )
                long_32k_res = {
                    "question_id": long32[0]["question_id"],
                    "prompt_tokens": tm32["prompt_tokens"],
                    "prefill_tok_s": tm32["prefill_tok_s"],
                    "decode_tok_s": tm32["decode_tok_s"],
                    "ttft_seconds": tm32["ttft_seconds"],
                    "acceptance_length": tm32["acceptance_length"],
                }
            apc_probe = {
                "cold_prompt_tokens": cold["prompt_tokens"],
                "cold_cached_tokens": cold["cached_tokens"],
                "cold_ttft_seconds": cold["ttft_seconds"],
                "warm_prompt_tokens": warm["prompt_tokens"],
                "warm_cached_tokens": warm["cached_tokens"],
                "warm_ttft_seconds": warm["ttft_seconds"],
            }
        finally:
            stop_process_group(proc)
            time.sleep(2.0)

    resolved_model = resolve_template_str(str(profile["model"]), env_defaults)
    scorecard = {
        "tuned_at": utc_now(),
        "profile": profile_name,
        "backend": profile["backend"],
        "model": resolved_model,
        "reasoning_effort": reasoning_effort,
        "mtp_sweep": mtp_results,
        "recommended_mtp": {"block_size": best_mtp["block_size"], "profile": best_mtp["profile"]},
        "recommended_runtime": {
            "num_ctx": int(profile.get("context_tokens", 262144)),
            "block_size": best_mtp["block_size"],
        },
        "sampler_sweep": sampler_results,
        "recommended_sampler": best_sampler["params"],
        "apc_probe": apc_probe,
        "long_32k_check": long_32k_res,
        "resources": resource_snapshot(),
    }
    atomic_write_json(run_dir / "tuning_scorecard.json", scorecard)
    return {
        "profile": profile_name,
        "recommended_mtp": scorecard["recommended_mtp"],
        "recommended_sampler": scorecard["recommended_sampler"],
        "apc_probe": apc_probe,
    }

