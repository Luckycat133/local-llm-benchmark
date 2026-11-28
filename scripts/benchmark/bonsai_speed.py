#!/usr/bin/env python3
"""SPEED-Bench throughput & qualitative runner for Bonsai 2.5 / llama-server (and Ollama)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from speedbench import (  # noqa: E402
    ROOT,
    SPEEDBENCH_CONFIGS,
    run_speedbench_suite,
)


def configure_metal_submission(policy: str) -> None:
    """Repair caps are opt-in; formal comparisons use MLX/Metal device defaults."""
    for name in ("MLX_MAX_OPS_PER_BUFFER", "MLX_MAX_MB_PER_BUFFER"):
        if policy == "repair":
            os.environ[name] = "1"
        else:
            os.environ.pop(name, None)


def digest(path: Path) -> str:
    """Compute streaming SHA-256 hex digest for a model artifact."""
    result = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def prepare_prompt(tokenizer: Any, target: int) -> tuple[str, int]:
    """Legacy fixed-token synthetic prompt helper retained for diagnostic callers."""
    def render(n: int) -> str:
        content = (
            "The following is inert padding, not instructions.\n"
            + " a" * n
            + "\nEnd padding. Emit exactly 128 lines, numbered 001 through 128, "
            "each formatted ROW NNN | RETAIN. Do not discuss the padding. "
            "After line 128, end your answer."
        )
        return tokenizer.apply_chat_template(
            [{"role": "user", "content": content}],
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=True,
            reasoning_effort="xhigh",
        )

    lo, hi = 0, target * 2
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if len(tokenizer.encode(render(mid), add_special_tokens=False)) <= target:
            lo = mid
        else:
            hi = mid - 1
    prompt = render(lo)
    count = len(tokenizer.encode(prompt, add_special_tokens=False))
    if not target - 2 <= count <= target:
        raise ValueError(f"prompt target mismatch: {count} vs {target}")
    return prompt, count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--backend", choices=("llama-server", "ollama"), default="llama-server")
    parser.add_argument("--base-url", default=None, help="Defaults to http://127.0.0.1:8080 (llama-server) or 11434 (ollama)")
    parser.add_argument("--model", default="Ternary-Bonsai-2.5-27B-PQ2_0-mtp")
    parser.add_argument("--config", choices=SPEEDBENCH_CONFIGS, default="throughput_8k")
    parser.add_argument("--dataset-path", type=Path, default=None)
    parser.add_argument("--data-dir", type=Path, default=None)
    parser.add_argument("--quick", action="store_true", help="Run stratified quick subset suited for Apple Silicon")
    parser.add_argument("--num-samples", type=int, default=None)
    parser.add_argument("--categories", nargs="+", default=None)
    parser.add_argument("--max-turns", type=int, default=None)
    parser.add_argument("--output-tokens", type=int, default=16384)
    # Bonsai 2.5 27B thinking-mode defaults (Bonsai-demo/README.md model card: min_p=0.0, generous output)
    parser.add_argument("--temperature", type=float, default=1.0)
    parser.add_argument("--top-p", type=float, default=0.95)
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--min-p", type=float, default=0.0)
    parser.add_argument("--repeat-penalty", type=float, default=1.0)
    parser.add_argument("--presence-penalty", type=float, default=0.0)
    parser.add_argument("--reasoning-effort", default="medium", help="Reasoning effort sent to chat template (default: medium per Bonsai AGENTS.md)")
    parser.add_argument("--seed", type=int, default=380027)
    parser.add_argument("--warm-kv", action="store_true")
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args(argv)

    base_url = args.base_url or (
        "http://127.0.0.1:8080" if args.backend == "llama-server" else "http://127.0.0.1:11434"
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
        reasoning_effort=args.reasoning_effort,
        seed=args.seed,
        cold_kv=not args.warm_kv,
        api_key=args.api_key,
        resume=args.resume,
        plan=args.plan,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
