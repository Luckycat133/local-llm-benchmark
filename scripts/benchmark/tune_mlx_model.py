#!/usr/bin/env python3
"""Unified config-driven parameter tuning sweep for local MLX / Ollama models.

Reads model backend, server launch, MTP/draft sweep, batch sweep, sampler
candidates, and cache-probe policies from ``configs/mlx_speedbench_profiles.json``
so adding a new model requires only a JSON profile entry—not a new Python script.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from benchmark_io import atomic_write_json, utc_now  # noqa: E402
from mlx_profile_runner import (  # noqa: E402
    DEFAULT_PROFILES_PATH,
    ROOT,
    apply_to_ollama as _apply_to_ollama,
    create_ollama_tag as _create_ollama_tag,
    has_repetition_loop,
    load_profiles_registry,
    pick_best_sampler,
    remove_ollama_tag as _remove_ollama_tag,
    resolve_profile,
    resolve_template_str,
    start_managed_server,
    stop_process_group,
)
from speedbench import (  # noqa: E402
    DEFAULT_OLLAMA_LOG,
    check_backend_ready,
    load_speedbench_requests,
    resource_snapshot,
    stream_llama_server_chat_turn,
    stream_ollama_chat_turn,
)


from scripts.benchmark.tune_mlx_model_profiles import (  # noqa: F401
    _draft_summary,
    _qualitative_row,
    _sampler_summary,
    _speed_summary,
    _start_managed_server,
    _tune_managed_server_profile,
    _tune_ollama_profile,
)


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
