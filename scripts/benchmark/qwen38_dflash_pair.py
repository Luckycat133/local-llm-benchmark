#!/usr/bin/env python3
"""Run a cold-KV, greedy AR/DFlash2 parity and decode-speed sanity pair."""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import mlx.core as mx
from mlx_vlm import load
from mlx_vlm.generate import stream_generate
from mlx_vlm.prompt_utils import apply_chat_template
from mlx_vlm.speculative.common import speculative_stats_snapshot
from mlx_vlm.speculative.drafters import load_drafter


DEFAULT_PROMPT = (
    "Write a detailed technical explanation of how an operating system schedules "
    "threads on a many-core processor. Continue until the response limit and do "
    "not end early."
)


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def system_snapshot() -> dict[str, str]:
    def run(command: list[str]) -> str:
        result = subprocess.run(command, text=True, capture_output=True, check=False)
        return (result.stdout or result.stderr).strip()

    return {
        "timestamp": now(),
        "swap": run(["sysctl", "vm.swapusage"]),
        "memory_pressure": run(["memory_pressure", "-Q"]),
    }


class EvidenceLog:
    def __init__(self, path: Path):
        self.path = path

    def write(self, event: str, **payload: Any) -> None:
        record = {"timestamp": now(), "event": event, **payload}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(json.dumps(record, ensure_ascii=False), flush=True)


def run_arm(
    *,
    name: str,
    model: Any,
    processor: Any,
    prompt: str,
    max_tokens: int,
    drafter: Any | None,
    draft_kind: str | None,
    log: EvidenceLog,
) -> dict[str, Any]:
    mx.clear_cache()
    mx.reset_peak_memory()
    before = system_snapshot()
    draft_before = speculative_stats_snapshot(drafter) if drafter is not None else None
    started = time.perf_counter()
    first_token_seconds = None
    text_parts: list[str] = []
    final = None
    for response in stream_generate(
        model,
        processor,
        prompt,
        max_tokens=max_tokens,
        temperature=0.0,
        top_p=1.0,
        top_k=0,
        seed=1234,
        prefill_step_size=256,
        draft_model=drafter,
        draft_kind=draft_kind or "dflash",
        verbose=False,
    ):
        if first_token_seconds is None and response.generation_tokens > 0:
            first_token_seconds = time.perf_counter() - started
        text_parts.append(response.text)
        final = response
    wall_seconds = time.perf_counter() - started
    after = system_snapshot()
    if final is None:
        raise RuntimeError(f"{name} yielded no GenerationResult")
    draft_after = speculative_stats_snapshot(drafter) if drafter is not None else None
    draft_stats = None
    if draft_before is not None and draft_after is not None:
        rounds = int(draft_after[0] - draft_before[0])
        accepted = float(draft_after[1] - draft_before[1])
        drafted = int(draft_after[2] - draft_before[2])
        draft_stats = {
            "rounds": rounds,
            "accepted": accepted,
            "drafted": drafted,
            "acceptance_rate": accepted / drafted if drafted else 0.0,
            "completion_tokens_per_round": (
                final.generation_tokens / rounds if rounds else 0.0
            ),
        }
    result = {
        "arm": name,
        "terminal": True,
        "finish_reason": final.finish_reason,
        "prompt_tokens": int(final.prompt_tokens),
        "generation_tokens": int(final.generation_tokens),
        "total_tokens": int(final.total_tokens),
        "token_ids": [int(token) for token in (final.token_ids or [])],
        "text": "".join(text_parts),
        "prompt_tps": float(final.prompt_tps),
        "generation_tps": float(final.generation_tps),
        "ttft_seconds": first_token_seconds,
        "wall_seconds": wall_seconds,
        "peak_memory_gb": float(final.peak_memory),
        "cached_tokens": int(final.cached_tokens),
        "draft": draft_stats,
        "system_before": before,
        "system_after": after,
    }
    log.write("arm_complete", result=result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", required=True)
    parser.add_argument("--drafter", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--max-tokens", type=int, default=256)
    parser.add_argument("--prompt", default=DEFAULT_PROMPT)
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    log = EvidenceLog(output_dir / "runner.jsonl")
    raw_path = output_dir / "raw-results.json"
    log.write("run_start", target=args.target, drafter=args.drafter)

    load_started = time.perf_counter()
    model, processor = load(args.target, lazy=False)
    target_load_seconds = time.perf_counter() - load_started
    formatted_prompt = apply_chat_template(
        processor,
        model.config,
        args.prompt,
        num_images=0,
        enable_thinking=False,
    )
    log.write("target_loaded", seconds=target_load_seconds)

    draft_started = time.perf_counter()
    drafter, resolved_kind = load_drafter(args.drafter, kind="dflash", lazy=False)
    draft_load_seconds = time.perf_counter() - draft_started
    log.write(
        "drafter_loaded", seconds=draft_load_seconds, resolved_kind=resolved_kind
    )

    # Compile both execution paths before measuring. These warmups are excluded.
    run_arm(
        name="warmup_ar",
        model=model,
        processor=processor,
        prompt=formatted_prompt,
        max_tokens=8,
        drafter=None,
        draft_kind=None,
        log=log,
    )
    run_arm(
        name="warmup_dflash",
        model=model,
        processor=processor,
        prompt=formatted_prompt,
        max_tokens=8,
        drafter=drafter,
        draft_kind=resolved_kind,
        log=log,
    )

    arms = []
    for name, draft in (
        ("ar_1", None),
        ("dflash_1", drafter),
        ("dflash_2", drafter),
        ("ar_2", None),
    ):
        arms.append(
            run_arm(
                name=name,
                model=model,
                processor=processor,
                prompt=formatted_prompt,
                max_tokens=args.max_tokens,
                drafter=draft,
                draft_kind=resolved_kind if draft is not None else None,
                log=log,
            )
        )

    payload = {
        "schema_version": 1,
        "terminal": True,
        "completed_at": now(),
        "target": args.target,
        "drafter": args.drafter,
        "resolved_draft_kind": resolved_kind,
        "target_load_seconds": target_load_seconds,
        "drafter_load_seconds": draft_load_seconds,
        "settings": {
            "temperature": 0.0,
            "top_p": 1.0,
            "top_k": 0,
            "seed": 1234,
            "max_tokens": args.max_tokens,
            "prefill_step_size": 256,
            "thinking": False,
            "prompt_cache": False,
            "kv_quantization": None,
        },
        "arms": arms,
    }
    raw_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    log.write("run_complete", raw_results=str(raw_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
