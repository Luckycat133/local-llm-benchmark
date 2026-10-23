#!/usr/bin/env python3
"""Paired Qwen3.8 Q8 AR/DFlash2 sweep at 8K, 16K, 32K and 64K."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import mlx.core as mx
from mlx_vlm import load
from mlx_vlm.generate import stream_generate
from mlx_vlm.speculative.common import speculative_stats_snapshot
from mlx_vlm.speculative.drafters import load_drafter

from bonsai_speed import prepare_prompt
from mlx_four_point_eval import MactopRecorder, ResourceSampler


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def atomic_json(path: Path, value: Any) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    os.replace(temp, path)


def append_jsonl(path: Path, value: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def parse_rows(text: str) -> list[str]:
    body = text.split("</think>")[-1]
    return [
        line.split("<|")[0].strip()
        for line in body.splitlines()
        if line.strip().startswith("ROW ")
    ]


def run_arm(
    *,
    run_dir: Path,
    target: int,
    arm: str,
    model: Any,
    processor: Any,
    prompt: str,
    max_tokens: int,
    drafter: Any | None,
    draft_kind: str,
    capture_resources: bool,
) -> dict[str, Any]:
    mx.clear_cache()
    mx.reset_peak_memory()
    mx.random.seed(380027)
    draft_before = speculative_stats_snapshot(drafter) if drafter is not None else None
    sampler = None
    if capture_resources:
        sampler = ResourceSampler(
            run_dir / "raw" / f"{target}-{arm}.resources.jsonl",
            os.getpid(),
            5,
            90,
            lambda: None,
        ).start()
    started = time.monotonic()
    first_token = None
    final = None
    pieces: list[str] = []
    token_windows: list[dict[str, float | int]] = []
    last_tokens = 0
    last_time = started
    try:
        for response in stream_generate(
            model,
            processor,
            prompt,
            max_tokens=max_tokens,
            temperature=1.0,
            top_p=0.95,
            top_k=20,
            min_p=0.0,
            repetition_penalty=1.0,
            seed=380027,
            prefill_step_size=256,
            draft_model=drafter,
            draft_kind=draft_kind,
            verbose=False,
        ):
            tick = time.monotonic()
            if first_token is None and response.generation_tokens > 0:
                first_token = tick - started
                last_time = tick
            pieces.append(response.text)
            final = response
            if response.generation_tokens - last_tokens >= 128:
                seconds = tick - last_time
                token_windows.append(
                    {
                        "tokens": int(response.generation_tokens),
                        "tokens_per_second": (
                            (response.generation_tokens - last_tokens) / seconds
                            if seconds > 0
                            else 0.0
                        ),
                    }
                )
                last_tokens = int(response.generation_tokens)
                last_time = tick
            if sampler is not None and sampler.safety_event.is_set():
                raise RuntimeError(sampler.reason or "resource safety stop")
    finally:
        resources = sampler.stop() if sampler is not None else None
    if final is None or final.finish_reason is None:
        raise RuntimeError(f"{target}-{arm} missing terminal result")
    text = "".join(pieces)
    response_path = run_dir / "raw" / f"{target}-{arm}.response.txt"
    response_path.write_text(text)
    tokens_path = run_dir / "raw" / f"{target}-{arm}.tokens.json"
    atomic_json(tokens_path, {"token_ids": [int(x) for x in final.token_ids or []]})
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
    expected = [f"ROW {index:03d} | RETAIN" for index in range(1, 129)]
    actual = parse_rows(text)
    return {
        "event": "case_end",
        "time": now(),
        "target": target,
        "arm": arm,
        "terminal": True,
        "finish_reason": final.finish_reason,
        "actual_prompt_tokens": int(final.prompt_tokens),
        "actual_output_tokens": int(final.generation_tokens),
        "cached_tokens": int(final.cached_tokens),
        "prefill_tok_s": float(final.prompt_tps),
        "decode_tok_s": float(final.generation_tps),
        "prefill_seconds": final.prompt_tokens / max(final.prompt_tps, 1e-9),
        "decode_seconds": final.generation_tokens / max(final.generation_tps, 1e-9),
        "ttft_seconds": first_token,
        "wall_seconds": time.monotonic() - started,
        "mlx_peak_memory_gb": float(final.peak_memory),
        "output_integrity": actual == expected,
        "actual_rows": len(actual),
        "token_ids_path": str(tokens_path.relative_to(run_dir)),
        "response_path": str(response_path.relative_to(run_dir)),
        "draft": draft_stats,
        "rolling_decode": token_windows,
        "resources": resources,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--target-model", required=True)
    parser.add_argument("--drafter", required=True)
    parser.add_argument(
        "--targets", nargs="+", type=int, default=[8192, 16384, 32768, 65536]
    )
    args = parser.parse_args()
    if any(target not in (8192, 16384, 32768, 65536) for target in args.targets):
        raise ValueError("targets must use the approved 8K/16K/32K/64K grid")

    run_dir = Path(args.run_dir)
    state_path = run_dir / "state.json"
    state = json.loads(state_path.read_text())
    if state.get("status") != "prepared":
        raise RuntimeError("new long-context run must start from prepared state")
    (run_dir / "raw").mkdir(exist_ok=False)
    results_path = run_dir / "results.jsonl"

    def save_state(**updates: Any) -> None:
        state.update(updates, updated_at=now())
        atomic_json(state_path, state)

    signal.signal(signal.SIGTERM, lambda signum, frame: (_ for _ in ()).throw(KeyboardInterrupt(signum)))
    mactop = MactopRecorder(run_dir)
    completed: list[dict[str, Any]] = []
    try:
        save_state(status="loading", stage="target_load", pid=os.getpid())
        load_started = time.monotonic()
        model, processor = load(args.target_model, lazy=False)
        target_load_seconds = time.monotonic() - load_started
        draft_started = time.monotonic()
        drafter, draft_kind = load_drafter(args.drafter, kind="dflash", lazy=False)
        draft_load_seconds = time.monotonic() - draft_started
        append_jsonl(
            results_path,
            {
                "event": "models_loaded",
                "time": now(),
                "target_load_seconds": target_load_seconds,
                "drafter_load_seconds": draft_load_seconds,
                "draft_kind": draft_kind,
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
            warm = run_arm(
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
            append_jsonl(results_path, warm)

        orders = {
            8192: (("ar", None), ("dflash", drafter)),
            16384: (("dflash", drafter), ("ar", None)),
            32768: (("ar", None), ("dflash", drafter)),
            65536: (("dflash", drafter), ("ar", None)),
        }
        for target in args.targets:
            prompt, counted = prepare_prompt(processor.tokenizer, target)
            prompt_path = run_dir / "raw" / f"{target}.prompt.txt"
            prompt_path.write_text(prompt)
            if not target - 2 <= counted <= target:
                raise RuntimeError(f"prompt target mismatch: {counted} vs {target}")
            prompt_record = {
                "event": "prompt_ready",
                "time": now(),
                "target": target,
                "tokenizer_tokens": counted,
                "sha256": hashlib.sha256(prompt.encode()).hexdigest(),
            }
            append_jsonl(results_path, prompt_record)
            for arm, draft in orders[target]:
                save_state(
                    status="running",
                    stage="paired_generation",
                    current_target=target,
                    current_arm=arm,
                )
                case = run_arm(
                    run_dir=run_dir,
                    target=target,
                    arm=arm,
                    model=model,
                    processor=processor,
                    prompt=prompt,
                    max_tokens=262144 - counted,
                    drafter=draft,
                    draft_kind=draft_kind,
                    capture_resources=True,
                )
                append_jsonl(results_path, case)
                completed.append(case)
                save_state(completed_cases=[f"{x['target']}-{x['arm']}" for x in completed])
        atomic_json(run_dir / "raw-results.json", {"terminal": True, "cases": completed})
        save_state(
            status="completed_unscored",
            stage="awaiting_independent_score",
            current_target=None,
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
