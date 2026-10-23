#!/usr/bin/env python3
"""Run one cold-KV 8K AR/DFlash2 pair for a Qwen3.8 quantization."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import signal
import sys
import time
from pathlib import Path
from typing import Any

import mlx.core as mx
from mlx_vlm.speculative.drafters import load_drafter

from bonsai_speed import prepare_prompt
from mlx_four_point_eval import MactopRecorder
from qwen38_dflash_long_context import append_jsonl, atomic_json, now, run_arm


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def package_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def load_target(path: Path, loader: str) -> tuple[Any, Any]:
    if loader == "standard":
        from mlx_vlm import load

        return load(path, lazy=False)[:2]
    if loader == "bonsai":
        sys.path.insert(0, str(path / "runtime"))
        from bonsai_prompt_alias import install

        install()
        from vision_artifact import load_vl_model

        return load_vl_model(path)[:2]
    raise ValueError(f"unknown target loader: {loader}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--target-model", required=True)
    parser.add_argument("--target-loader", choices=("standard", "bonsai"), required=True)
    parser.add_argument("--model-label", required=True)
    parser.add_argument("--drafter", required=True)
    parser.add_argument("--target", type=int, default=8192, choices=(8192,))
    parser.add_argument("--max-output-tokens", type=int, default=1024)
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    state_path = run_dir / "state.json"
    state = json.loads(state_path.read_text())
    if state.get("status") != "prepared":
        raise RuntimeError("new quantization pair must start from prepared state")
    (run_dir / "raw").mkdir(exist_ok=False)
    results_path = run_dir / "results.jsonl"

    def save_state(**updates: Any) -> None:
        state.update(updates, updated_at=now())
        atomic_json(state_path, state)

    signal.signal(
        signal.SIGTERM,
        lambda signum, frame: (_ for _ in ()).throw(KeyboardInterrupt(signum)),
    )
    os.environ["MLX_VLM_TOKEN_QUEUE_TIMEOUT"] = "0"
    os.environ.pop("THINKING_BUDGET", None)
    target_path = Path(args.target_model)
    drafter_path = Path(args.drafter)
    mactop = MactopRecorder(run_dir)
    completed: list[dict[str, Any]] = []
    try:
        save_state(status="loading", stage="target_load", pid=os.getpid())
        started = time.monotonic()
        model, processor = load_target(target_path, args.target_loader)
        target_load_seconds = time.monotonic() - started
        started = time.monotonic()
        drafter, draft_kind = load_drafter(drafter_path, kind="dflash", lazy=False)
        draft_load_seconds = time.monotonic() - started
        # Official guidance for quantized MLX target/draft pairs is verify width <= 5.
        drafter.dflash_max_block_size = 5
        config_sha = sha256(target_path / "config.json")
        tokenizer_sha = sha256(target_path / "tokenizer.json")
        atomic_json(
            run_dir / "environment.json",
            {
                "model_label": args.model_label,
                "target_model": str(target_path),
                "target_loader": args.target_loader,
                "drafter": str(drafter_path),
                "versions": {
                    name: package_version(name)
                    for name in ("mlx", "mlx-vlm", "mlx-lm", "transformers")
                },
                "target_config_sha256": config_sha,
                "target_tokenizer_sha256": tokenizer_sha,
                "target_load_seconds": target_load_seconds,
                "drafter_load_seconds": draft_load_seconds,
                "draft_kind": draft_kind,
                "dflash_max_block_size": 5,
            },
        )
        append_jsonl(
            results_path,
            {
                "event": "models_loaded",
                "time": now(),
                "model_label": args.model_label,
                "target_load_seconds": target_load_seconds,
                "drafter_load_seconds": draft_load_seconds,
                "draft_kind": draft_kind,
                "dflash_max_block_size": 5,
            },
        )
        mactop.start()

        warm_prompt = processor.tokenizer.apply_chat_template(
            [{"role": "user", "content": "Write a detailed technical explanation."}],
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=True,
            reasoning_effort="xhigh",
        )
        for arm, draft in (("warmup_ar", None), ("warmup_dflash", drafter)):
            row = run_arm(
                run_dir=run_dir,
                target=0,
                arm=arm,
                model=model,
                processor=processor,
                prompt=warm_prompt,
                max_tokens=16,
                drafter=draft,
                draft_kind=draft_kind,
                capture_resources=False,
            )
            append_jsonl(results_path, row)

        prompt, counted = prepare_prompt(processor.tokenizer, args.target)
        (run_dir / "raw" / f"{args.target}.prompt.txt").write_text(prompt)
        append_jsonl(
            results_path,
            {
                "event": "prompt_ready",
                "time": now(),
                "target": args.target,
                "tokenizer_tokens": counted,
                "sha256": hashlib.sha256(prompt.encode()).hexdigest(),
            },
        )
        for arm, draft in (("ar", None), ("dflash", drafter)):
            save_state(status="running", stage="paired_generation", current_arm=arm)
            row = run_arm(
                run_dir=run_dir,
                target=args.target,
                arm=arm,
                model=model,
                processor=processor,
                prompt=prompt,
                max_tokens=min(args.max_output_tokens, 262144 - counted),
                drafter=draft,
                draft_kind=draft_kind,
                capture_resources=True,
            )
            append_jsonl(results_path, row)
            completed.append(row)
            save_state(completed_cases=[f"{x['target']}-{x['arm']}" for x in completed])
        atomic_json(run_dir / "raw-results.json", {"terminal": True, "cases": completed})
        save_state(
            status="completed_unscored",
            stage="awaiting_independent_score",
            current_arm=None,
            worker_finished=True,
            terminal=True,
        )
        return 0
    except BaseException as error:
        save_state(
            status="interrupted" if isinstance(error, KeyboardInterrupt) else "needs_diagnosis",
            stage="runtime_error",
            error=repr(error),
            worker_finished=True,
        )
        append_jsonl(results_path, {"event": "run_error", "time": now(), "error": repr(error)})
        raise
    finally:
        mactop.stop()


if __name__ == "__main__":
    raise SystemExit(main())
