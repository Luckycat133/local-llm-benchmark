#!/usr/bin/env python3
"""Unified config-driven parameter tuning sweep for local MLX / Ollama models.

Reads model backend, server launch, MTP/draft sweep, batch sweep, sampler
candidates, and cache-probe policies from ``configs/mlx_speedbench_profiles.json``
so adding a new model requires only a JSON profile entry—not a new Python script.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from speedbench import (  # noqa: E402
    DEFAULT_OLLAMA_LOG,
    ROOT,
    atomic_write_json,
    check_backend_ready,
    load_speedbench_requests,
    resource_snapshot,
    stream_llama_server_chat_turn,
    stream_ollama_chat_turn,
    utc_now,
)

DEFAULT_PROFILES_PATH = ROOT / "configs" / "mlx_speedbench_profiles.json"


def build_runtime_path() -> str:
    """Build a portable PATH including user-local and Homebrew/Ollama bins."""
    entries = [
        str(Path.home() / ".local" / "bin"),
        "/opt/homebrew/bin",
        "/usr/local/bin",
        "/Applications/Ollama.app/Contents/Resources",
        "/usr/bin",
        "/bin",
        "/usr/sbin",
        "/sbin",
    ]
    existing = os.environ.get("PATH", "")
    return ":".join(entries + ([existing] if existing else []))


def load_profiles_registry(profiles_path: Path = DEFAULT_PROFILES_PATH) -> dict[str, Any]:
    return json.loads(profiles_path.read_text(encoding="utf-8"))


def resolve_template_str(value: str, env_defaults: dict[str, str] | None = None) -> str:
    """Expand ``${VAR}`` and ``~`` using live env first, then profile defaults."""
    merged = dict(env_defaults or {})
    for k, v in merged.items():
        if k in os.environ and os.environ[k]:
            merged[k] = os.environ[k]
        else:
            raw = os.path.expanduser(v)
            if not os.path.isabs(raw):
                raw = str((ROOT / raw).resolve())
            merged[k] = raw
    result = value
    for k, v in merged.items():
        result = result.replace(f"${{{k}}}", v)
    return os.path.expanduser(os.path.expandvars(result))


def resolve_profile(
    profile_name: str,
    profiles_path: Path = DEFAULT_PROFILES_PATH,
) -> tuple[dict[str, Any], dict[str, str]]:
    registry = load_profiles_registry(profiles_path)
    models = registry.get("models") or {}
    if profile_name not in models:
        available = ", ".join(sorted(models.keys()))
        raise KeyError(f"Unknown profile {profile_name!r}; available: {available}")
    env_defaults = registry.get("env_defaults") or {}
    return models[profile_name], env_defaults


def has_repetition_loop(text: str, window: int = 32) -> bool:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) >= 12 and (len(set(lines)) / len(lines)) < 0.55:
        return True
    tokens = text.split()
    if len(tokens) >= window * 3:
        chunks = [tuple(tokens[i : i + window]) for i in range(0, len(tokens) - window, window)]
        if chunks and (len(set(chunks)) / len(chunks)) < 0.5:
            return True
    return False


def pick_best_sampler(sampler_results: list[dict[str, Any]]) -> dict[str, Any]:
    clean = [s for s in sampler_results if s["loops"] == 0]
    return max(
        clean or sampler_results,
        key=lambda s: (s["natural_stops"], s["avg_decode_tok_s"] or 0.0),
    )


def _ollama_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PATH"] = build_runtime_path()
    return env


def _render_modelfile(
    base_model: str,
    *,
    num_ctx: int,
    num_batch: int,
    draft_num_predict: int,
    sampler: dict[str, Any],
    modelfile_cfg: dict[str, Any] | None = None,
) -> str:
    mf = modelfile_cfg or {}
    lines = [f"FROM {base_model}"]
    if mf.get("template"):
        lines.append(f"TEMPLATE {mf['template']}")
    if mf.get("renderer"):
        lines.append(f"RENDERER {mf['renderer']}")
    if mf.get("parser"):
        lines.append(f"PARSER {mf['parser']}")
    lines.extend([
        f"PARAMETER num_ctx {num_ctx}",
        f"PARAMETER num_batch {num_batch}",
        f"PARAMETER draft_num_predict {draft_num_predict}",
        f"PARAMETER temperature {sampler.get('temperature', 1.0)}",
        f"PARAMETER top_p {sampler.get('top_p', 1.0)}",
        f"PARAMETER top_k {sampler.get('top_k', 0)}",
        f"PARAMETER min_p {sampler.get('min_p', 0.0)}",
        f"PARAMETER repeat_penalty {sampler.get('repeat_penalty', 1.0)}",
        f"PARAMETER presence_penalty {sampler.get('presence_penalty', 0.0)}",
        f"PARAMETER frequency_penalty {sampler.get('frequency_penalty', 0.0)}",
        f"PARAMETER repeat_last_n {sampler.get('repeat_last_n', 64)}",
    ])
    return "\n".join(lines) + "\n"


def _create_ollama_tag(
    base_model: str,
    tag: str,
    *,
    num_ctx: int,
    num_batch: int,
    draft_num_predict: int,
    sampler: dict[str, Any] | None = None,
    modelfile_cfg: dict[str, Any] | None = None,
) -> None:
    content = _render_modelfile(
        base_model,
        num_ctx=num_ctx,
        num_batch=num_batch,
        draft_num_predict=draft_num_predict,
        sampler=sampler or {},
        modelfile_cfg=modelfile_cfg,
    )
    with tempfile.NamedTemporaryFile("w", suffix=".Modelfile", encoding="utf-8", delete=False) as tf:
        tf.write(content)
        mf_path = Path(tf.name)
    try:
        subprocess.run(
            ["ollama", "create", tag, "-f", str(mf_path)],
            env=_ollama_env(),
            check=True,
            capture_output=True,
            text=True,
        )
    finally:
        mf_path.unlink(missing_ok=True)


def _remove_ollama_tag(tag: str) -> None:
    subprocess.run(["ollama", "stop", tag], env=_ollama_env(), check=False, capture_output=True, text=True)
    subprocess.run(["ollama", "rm", tag], env=_ollama_env(), check=False, capture_output=True, text=True)


def _apply_to_ollama(
    base_model: str,
    *,
    num_ctx: int,
    num_batch: int,
    draft_num_predict: int,
    sampler: dict[str, Any],
    modelfile_cfg: dict[str, Any] | None = None,
    env_defaults: dict[str, str] | None = None,
) -> None:
    subprocess.run(["ollama", "stop", base_model], env=_ollama_env(), check=False, capture_output=True, text=True)
    _create_ollama_tag(
        base_model,
        base_model,
        num_ctx=num_ctx,
        num_batch=num_batch,
        draft_num_predict=draft_num_predict,
        sampler=sampler,
        modelfile_cfg=modelfile_cfg,
    )
    mf_out = (modelfile_cfg or {}).get("apply_modelfile_path")
    if mf_out:
        target = Path(resolve_template_str(str(mf_out), env_defaults))
        if target.parent.exists():
            target.write_text(
                _render_modelfile(
                    base_model,
                    num_ctx=num_ctx,
                    num_batch=num_batch,
                    draft_num_predict=draft_num_predict,
                    sampler=sampler,
                    modelfile_cfg=modelfile_cfg,
                ),
                encoding="utf-8",
            )


def _start_managed_server(
    profile: dict[str, Any],
    env_defaults: dict[str, str],
    *,
    port: int,
    draft_block_size: int | None,
    warm_kv: bool,
    log_path: Path,
) -> tuple[subprocess.Popen[Any], str]:
    launch = profile["server_launch"]
    env = os.environ.copy()
    env["PATH"] = build_runtime_path()
    for k, v in (launch.get("env") or {}).items():
        env[k] = resolve_template_str(str(v), env_defaults)
    kv_env = launch.get("warm_kv_env") if warm_kv else launch.get("cold_kv_env")
    for k, v in (kv_env or {}).items():
        env[k] = str(v)
    env["PORT"] = str(port)

    cmd = [resolve_template_str(str(tok), env_defaults) for tok in launch["command"]]
    cwd = Path(resolve_template_str(str(launch.get("cwd", ".")), env_defaults))
    mtp_cfg = profile.get("mtp") or {}
    sidecar_raw = mtp_cfg.get("sidecar_path")
    sidecar_path = resolve_template_str(str(sidecar_raw), env_defaults) if sidecar_raw else None
    draft_kind = str(mtp_cfg.get("draft_kind", "mtp"))
    draft_keys = launch.get("draft_env_keys") or {}

    if draft_block_size is not None and sidecar_path:
        if draft_keys.get("model"):
            env[draft_keys["model"]] = sidecar_path
        if draft_keys.get("kind"):
            env[draft_keys["kind"]] = draft_kind
        if draft_keys.get("block_size"):
            env[draft_keys["block_size"]] = str(draft_block_size)
        for arg in launch.get("draft_cli_args") or []:
            cmd.append(arg.format(sidecar_path=sidecar_path, draft_kind=draft_kind, block_size=draft_block_size))
    else:
        for key in draft_keys.values():
            env.pop(key, None)

    handle = log_path.open("a", encoding="utf-8")
    proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=handle, stderr=subprocess.STDOUT, start_new_session=True)
    base_url = f"http://127.0.0.1:{port}"
    fallback_model = resolve_template_str(str(profile["model"]), env_defaults)
    deadline = time.monotonic() + 300.0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            handle.close()
            raise RuntimeError(f"managed server exited early with code {proc.returncode}")
        try:
            with urllib.request.urlopen(f"{base_url}/health", timeout=3.0) as resp:
                if resp.status == 200:
                    with urllib.request.urlopen(f"{base_url}/v1/models", timeout=3.0) as mr:
                        data = json.load(mr).get("data") or []
                        model_id = str(data[0]["id"]) if data and data[0].get("id") else fallback_model
                        return proc, model_id
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            pass
        time.sleep(2.0)
    raise TimeoutError(f"managed server on {base_url} failed readiness")


def _stop_managed_server(proc: subprocess.Popen[Any] | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        proc.wait(timeout=15)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait(timeout=10)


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
                rows.append({
                    "question_id": req["question_id"],
                    "category": req["category"],
                    "output_tokens": tm["output_tokens"],
                    "decode_tok_s": tm["decode_tok_s"],
                    "prefill_tok_s": tm["prefill_tok_s"],
                    "acceptance_length": tm["acceptance_length"],
                    "draft_acceptance_rate": tm["draft_acceptance_rate"],
                    "finish_reason": tm["finish_reason"],
                    "loop": has_repetition_loop(tm["content"]),
                })
        finally:
            _remove_ollama_tag(tag)
        dec_rates = [r["decode_tok_s"] for r in rows if r["decode_tok_s"]]
        mtp_results.append({
            "draft_num_predict": d,
            "avg_decode_tok_s": round(statistics.mean(dec_rates), 2) if dec_rates else None,
            "avg_al": round(statistics.mean(r["acceptance_length"] for r in rows), 4),
            "avg_draft_accept": round(statistics.mean(r["draft_acceptance_rate"] for r in rows), 4),
            "rows": rows,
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
                rows.append({
                    "question_id": req["question_id"],
                    "category": req["category"],
                    "output_tokens": tm["output_tokens"],
                    "decode_tok_s": tm["decode_tok_s"],
                    "acceptance_length": tm["acceptance_length"],
                    "finish_reason": tm["finish_reason"],
                    "loop": has_repetition_loop(tm["content"]),
                })
            dec_rates = [r["decode_tok_s"] for r in rows if r["decode_tok_s"]]
            sampler_results.append({
                "profile": sp["name"],
                "params": sp,
                "natural_stops": sum(1 for r in rows if r["finish_reason"] == "stop"),
                "loops": sum(1 for r in rows if r["loop"]),
                "avg_decode_tok_s": round(statistics.mean(dec_rates), 2) if dec_rates else None,
                "avg_al": round(statistics.mean(r["acceptance_length"] for r in rows), 4),
                "rows": rows,
            })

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
                rows.append({
                    "question_id": req["question_id"],
                    "category": req["category"],
                    "output_tokens": tm["output_tokens"],
                    "decode_tok_s": tm["decode_tok_s"],
                    "prefill_tok_s": tm["prefill_tok_s"],
                    "acceptance_length": tm["acceptance_length"],
                    "draft_acceptance_rate": tm["draft_acceptance_rate"],
                    "finish_reason": tm["finish_reason"],
                    "loop": has_repetition_loop(tm["content"]),
                })
            dec_rates = [r["decode_tok_s"] for r in rows if r["decode_tok_s"]]
            mtp_results.append({
                "profile": prof["name"],
                "block_size": prof["block_size"],
                "avg_decode_tok_s": round(statistics.mean(dec_rates), 2) if dec_rates else None,
                "avg_al": round(statistics.mean(r["acceptance_length"] for r in rows), 4),
                "avg_draft_accept": round(statistics.mean(r["draft_acceptance_rate"] for r in rows), 4),
                "rows": rows,
            })
        finally:
            _stop_managed_server(proc)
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
                rows.append({
                    "question_id": req["question_id"],
                    "category": req["category"],
                    "output_tokens": tm["output_tokens"],
                    "decode_tok_s": tm["decode_tok_s"],
                    "acceptance_length": tm["acceptance_length"],
                    "finish_reason": tm["finish_reason"],
                    "loop": has_repetition_loop(tm["content"]),
                })
            dec_rates = [r["decode_tok_s"] for r in rows if r["decode_tok_s"]]
            sampler_results.append({
                "profile": sp["name"],
                "params": sp,
                "natural_stops": sum(1 for r in rows if r["finish_reason"] == "stop"),
                "loops": sum(1 for r in rows if r["loop"]),
                "avg_decode_tok_s": round(statistics.mean(dec_rates), 2) if dec_rates else None,
                "avg_al": round(statistics.mean(r["acceptance_length"] for r in rows), 4),
                "rows": rows,
            })
    finally:
        _stop_managed_server(proc)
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
            _stop_managed_server(proc)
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profiles-file", type=Path, default=DEFAULT_PROFILES_PATH)
    parser.add_argument("--list-profiles", action="store_true", help="List available profile keys and exit")
    parser.add_argument("--profile", default="inkling-2-mini-mlx", help="Model profile key in profiles JSON")
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--num-ctx", type=int, default=None)
    parser.add_argument("--draft-predicts", nargs="+", type=int, default=None)
    parser.add_argument("--num-batches", nargs="+", type=int, default=None)
    parser.add_argument("--block-sizes", nargs="+", type=int, default=None)
    parser.add_argument("--reasoning-effort", default=None)
    parser.add_argument("--qual-samples", type=int, default=None)
    parser.add_argument("--apply", action="store_true", help="Write winning runtime & sampler parameters back to Ollama Modelfile")
    parser.add_argument("--plan", action="store_true", help="Print offline tuning plan without network")
    args = parser.parse_args(argv)

    if args.list_profiles:
        reg = load_profiles_registry(args.profiles_file)
        print(json.dumps({"profiles": sorted((reg.get("models") or {}).keys())}, indent=2))
        return 0

    profile, env_defaults = resolve_profile(args.profile, args.profiles_file)
    sweep = profile.get("tuning_sweep") or {}
    backend = str(profile["backend"])
    model_name = args.model or resolve_template_str(str(profile["model"]), env_defaults)
    num_ctx = args.num_ctx or int(profile.get("context_tokens", 262144))
    qual_samples = args.qual_samples or int(sweep.get("qual_samples", 6))
    sampler_candidates = sweep.get("sampler_candidates") or [profile.get("native_sampler") or {}]
    reasoning_effort = args.reasoning_effort if args.reasoning_effort is not None else profile.get("reasoning_effort_default")

    if args.plan:
        plan_doc: dict[str, Any] = {
            "mode": "offline_plan",
            "profile": args.profile,
            "backend": backend,
            "model": model_name,
            "context_tokens": num_ctx,
            "qual_samples": qual_samples,
            "sampler_profiles": sampler_candidates,
            "cache_probe": sweep.get("cache_probe"),
            "network_requests": 0,
        }
        if backend == "ollama":
            plan_doc["mtp_sweep"] = args.draft_predicts or sweep.get("draft_num_predict_candidates", [3, 5, 7])
            plan_doc["batch_sweep_long_context"] = {
                "configs": [s["config"] for s in (sweep.get("long_context_splits") or [])],
                "num_batches": args.num_batches or sweep.get("num_batch_candidates", [512, 1024, 2048]),
            }
            plan_doc["prefix_cache_probe"] = (sweep.get("cache_probe") == "ollama_prefix")
        else:
            bs_list = args.block_sizes or sweep.get("block_size_candidates", [0, 2, 3, 4])
            plan_doc["reasoning_effort"] = reasoning_effort
            plan_doc["mtp_profiles"] = [
                {"name": "mtp_off" if b == 0 else f"mtp_bs{b}", "block_size": (None if b == 0 else b)}
                for b in bs_list
            ]
            sidecar = (profile.get("mtp") or {}).get("sidecar_path")
            plan_doc["mtp_sidecar"] = resolve_template_str(str(sidecar), env_defaults) if sidecar else None
            plan_doc["long_context_check"] = [s["config"] for s in (sweep.get("long_context_splits") or [])]
        print(json.dumps(plan_doc, ensure_ascii=False, indent=2))
        return 0

    run_id = args.run_id or f"tune-{args.profile}"
    run_dir = ROOT / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    if backend == "ollama":
        result = _tune_ollama_profile(
            profile_name=args.profile,
            profile=profile,
            env_defaults=env_defaults,
            run_dir=run_dir,
            base_url=args.base_url or str(profile.get("base_url", "http://127.0.0.1:11434")),
            model_name=model_name,
            num_ctx=num_ctx,
            draft_predicts=args.draft_predicts or list(sweep.get("draft_num_predict_candidates", [3, 5, 7])),
            num_batches=args.num_batches or list(sweep.get("num_batch_candidates", [512, 1024, 2048])),
            qual_samples=qual_samples,
            apply_modelfile=args.apply,
        )
    else:
        launch_port = args.port or int((profile.get("server_launch") or {}).get("port", 8081))
        result = _tune_managed_server_profile(
            profile_name=args.profile,
            profile=profile,
            env_defaults=env_defaults,
            run_dir=run_dir,
            port=launch_port,
            block_sizes=args.block_sizes or list(sweep.get("block_size_candidates", [0, 2, 3, 4])),
            reasoning_effort=reasoning_effort,
            qual_samples=qual_samples,
        )

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
