#!/usr/bin/env python3
"""SPEED-Bench runner for Ollama (Qwen3.8 / Inkling 2 Mini) & llama-server quantizations."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from bonsai_speed import prepare_prompt  # noqa: F401 - compatibility re-export
from speedbench import (  # noqa: E402
    SPEEDBENCH_CONFIGS,
    run_speedbench_suite,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--backend", choices=("ollama", "llama-server"), default="ollama")
    parser.add_argument("--base-url", default=None, help="Defaults to http://127.0.0.1:11434 (ollama) or 8080 (llama-server)")
    parser.add_argument("--model", default="qwen3.8-abliterated:27b-dflash")
    parser.add_argument("--config", choices=SPEEDBENCH_CONFIGS, default="qualitative")
    parser.add_argument("--dataset-path", type=Path, default=None)
    parser.add_argument("--data-dir", type=Path, default=None)
    parser.add_argument("--quick", action="store_true", help="Run stratified quick subset suited for Apple Silicon")
    parser.add_argument("--num-samples", type=int, default=None)
    parser.add_argument("--categories", nargs="+", default=None)
    parser.add_argument("--max-turns", type=int, default=None)
    parser.add_argument("--output-tokens", type=int, default=16384)
    # Leave sampler flags None by default so each Ollama/llama-server model uses its own tuned Modelfile/profile.
    parser.add_argument("--temperature", type=float, default=None)
    parser.add_argument("--top-p", type=float, default=None)
    parser.add_argument("--top-k", type=int, default=None)
    parser.add_argument("--min-p", type=float, default=None)
    parser.add_argument("--repeat-penalty", type=float, default=None)
    parser.add_argument("--presence-penalty", type=float, default=None)
    parser.add_argument("--seed", type=int, default=380027)
    parser.add_argument("--num-ctx", type=int, default=None)
    parser.add_argument("--num-batch", type=int, default=None)
    parser.add_argument("--warm-kv", action="store_true")
    parser.add_argument("--keep-alive", default="5m")
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args(argv)

    base_url = args.base_url or (
        "http://127.0.0.1:11434" if args.backend == "ollama" else "http://127.0.0.1:8080"
    )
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
