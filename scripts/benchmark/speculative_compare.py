#!/usr/bin/env python3
"""Profile-driven AR/DFlash2/native-MTP pairing using isolated oMLX workers.

Keeps the established 32K ROW workload, Prefill256, official thinking sampler,
seed 380027, no prefix cache and no KV quantization. Each arm uses a fresh
process so native-MTP patch state and idle drafter memory cannot cross arms.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import re
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path

from benchmark_io import append_jsonl, atomic_json, atomic_text, read_jsonl
from benchmark_telemetry import (
    MacmonRecorder,
    ResourceSampler,
    power_summary,
    read_mactop_samples,
)
from dflash_common import EXPECTED_RETAIN_ROWS, parse_retain_rows
from mlx_profile_runner import resolve_profile, resolve_template_str, stop_process_group


def arguments():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile", required=True)
    p.add_argument("--run-dir", required=True, type=Path)
    p.add_argument("--target-tokens", type=int, default=32768)
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--draft-block-size", type=int, default=8)
    p.add_argument("--temperature", type=float, default=1.0)
    p.add_argument(
        "--mtp-depth",
        type=int,
        help="Optional adaptive MTP depth ceiling; omit for runtime default",
    )
    p.add_argument(
        "--output-tokens",
        type=int,
        help="Optional bounded diagnostic cap; default preserves the historical natural-stop workload",
    )
    p.add_argument("--mode", choices=["ar", "dflash", "mtp"])
    p.add_argument("--arm")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--plan", action="store_true")
    return p.parse_args()


async def worker(args, profile, defaults):
    import mlx.core as mx
    from bonsai_speed import prepare_prompt
    from omlx.engine.vlm import VLMBatchedEngine
    from omlx.engine_core import get_mlx_executor
    from omlx.model_settings import ModelSettings
    from omlx.scheduler import SchedulerConfig
    from omlx.speculative.dflash import load_dflash_drafter

    mode = args.mode
    run = args.run_dir.resolve()
    raw = run / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    attempt = f"{args.arm}-{uuid.uuid4().hex[:8]}"
    atomic_json(
        raw / f"{attempt}.invocation.json",
        {
            "arguments": {
                key: str(value) if isinstance(value, Path) else value
                for key, value in vars(args).items()
            },
            "profile_snapshot": profile,
            "seed": 380027,
            "prefill_step_size": 256,
            "sampling": {
                "temperature": args.temperature,
                "top_p": 0.95,
                "top_k": 20,
                "min_p": 0.0,
                "repetition_penalty": 1.0,
                "presence_penalty": 0.0,
            },
        },
    )
    logpath = raw / f"{attempt}.engine.log"
    handler = logging.FileHandler(logpath)
    handler.setLevel(logging.INFO)
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    compare = profile["speculative_compare"]
    target = resolve_template_str(compare["target"], defaults)
    settings = ModelSettings(
        mtp_enabled=mode == "mtp",
        mtp_adaptive_max_depth=args.mtp_depth,
        dflash_enabled=mode == "dflash",
        dflash_draft_model=resolve_template_str(compare["dflash"], defaults)
        if mode == "dflash"
        else None,
        trust_remote_code=True,
        qwen4_ple_ssd_offload=False,
        turboquant_kv_enabled=False,
        a8_prefill_enabled=False,
    )
    scheduler = SchedulerConfig(
        max_num_seqs=1,
        completion_batch_size=1,
        prefill_step_size=256,
        paged_ssd_cache_dir=None,
        hot_cache_max_size=0,
        max_num_batched_tokens=256,
        model_name=target,
        model_path=target,
    )
    engine = VLMBatchedEngine(
        target,
        trust_remote_code=True,
        scheduler_config=scheduler,
        stream_interval=1,
        enable_thinking=True,
        model_settings=settings,
    )
    recorder = MacmonRecorder(run / attempt)
    sampler = None
    try:
        begin_load = time.monotonic()
        await engine.start()
        load_seconds = time.monotonic() - begin_load
        if mode == "dflash":
            path = resolve_template_str(compare["dflash"], defaults)

            def load_draft():
                return load_dflash_drafter(
                    path,
                    engine.prepare_dflash_target(),
                    tokenizer=engine.tokenizer,
                    block_size=args.draft_block_size,
                    quant_enabled=True,
                    quant_bits=4,
                    quant_group_size=64,
                    verify_mode="dflash",
                )

            drafter = await asyncio.get_running_loop().run_in_executor(
                get_mlx_executor(), load_draft
            )
            engine.set_dflash_drafter(drafter)
        prompt, count = prepare_prompt(engine.tokenizer, args.target_tokens)
        prompt_ids = engine.tokenizer.encode(prompt, add_special_tokens=False)
        atomic_text(raw / f"{attempt}.prompt.txt", prompt)
        # Compile the same path before timing; prefix storage is disabled.
        warm = engine.tokenizer.apply_chat_template(
            [{"role": "user", "content": "Explain scheduling."}],
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=True,
            reasoning_effort="xhigh",
        )
        async for _ in engine.stream_generate(
            warm,
            max_tokens=16,
            temperature=args.temperature,
            top_p=0.95,
            top_k=20,
            seed=380027,
            skip_cache_store=True,
            preserve_reasoning=True,
        ):
            pass
        mx.reset_peak_memory()
        recorder.start()
        recorder.wait_ready()
        sampler = ResourceSampler(
            raw / f"{attempt}.resources.jsonl",
            os.getpid(),
            5,
            90,
            lambda: os.kill(os.getpid(), signal.SIGINT),
        ).start()
        started = time.monotonic()
        epoch = time.time()
        first = None
        first_count = 0
        last_at = None
        last = None
        ids = []
        previous_count = 0
        decode_timing_source = "producer_first_to_last_token"
        events = raw / f"{attempt}.stream.jsonl"
        async for output in engine.stream_generate(
            prompt_ids,
            max_tokens=args.output_tokens or 262144 - count,
            temperature=args.temperature,
            top_p=0.95,
            top_k=20,
            min_p=0.0,
            repetition_penalty=1.0,
            presence_penalty=0.0,
            seed=380027,
            skip_cache_store=True,
            preserve_reasoning=True,
            benchmark_trace=True,
            logprobs=True,
        ):
            tick = time.monotonic()
            if output.completion_tokens > previous_count:
                if first is None:
                    first = (
                        float(output.generated_at)
                        if output.generated_at is not None
                        else tick
                    )
                    first_count = output.completion_tokens
                    if output.generated_at is None:
                        decode_timing_source = "consumer_clock_fallback"
                if output.generated_until is not None:
                    last_at = float(output.generated_until)
                elif output.generated_at is not None:
                    last_at = float(output.generated_at)
                else:
                    last_at = tick
                    decode_timing_source = "consumer_clock_fallback"
                previous_count = output.completion_tokens
            ids.extend(int(item.token_id) for item in (output.logprobs or []))
            append_jsonl(
                events,
                {
                    "epoch": time.time(),
                    "completion_tokens": output.completion_tokens,
                    "new_text": output.new_text,
                    "finished": output.finished,
                    "finish_reason": output.finish_reason,
                    "generated_at": output.generated_at,
                    "generated_until": output.generated_until,
                },
            )
            last = output
        end = time.monotonic()
        end_epoch = time.time()
        handler.flush()
        if last is None or not last.finished:
            raise RuntimeError("Missing native terminal")
        text = last.text
        atomic_text(raw / f"{attempt}.response.txt", text)
        atomic_json(raw / f"{attempt}.tokens.json", {"token_ids": ids})
        native_log = logpath.read_text(errors="replace")
        matches = re.findall(
            r"MTP\[.*?\] finish=(\S+) tokens=(\d+) cycles=(\d+) tok/cycle=([\d.]+) accept=(\d+)/(\d+)",
            native_log,
        )
        stats = None
        if matches:
            _stop, _tokens, cycles, tpc, accept, drafted = matches[-1]
            stats = {
                "cycles": int(cycles),
                "accepted": int(accept),
                "drafted": int(drafted),
                "tokens_per_cycle": float(tpc),
                "acceptance_rate": int(accept) / int(drafted) if int(drafted) else None,
            }
        span = last_at - first if first is not None and last_at is not None else None
        measured = max(0, last.completion_tokens - 1)
        resources = sampler.stop()
        sampler = None
        power_state = recorder.stop()
        row = {
            "event": "case_end",
            "arm": args.arm,
            "attempt_id": attempt,
            "mode": mode,
            "mtp_depth_requested": args.mtp_depth,
            "effective_speculative_depth": getattr(
                engine.vlm_model.language_model, "_omlx_mtp_depth", None
            ),
            "terminal": True,
            "actual_prompt_tokens": last.prompt_tokens,
            "expected_prompt_tokens": count,
            "actual_output_tokens": last.completion_tokens,
            "cached_tokens": last.cached_tokens,
            "finish_reason": last.finish_reason,
            "ttft_seconds": first - started if first else None,
            "prefill_tok_s": (count / (first - started))
            if first and first > started
            else None,
            "prefill_timing_source": "producer_first_emission_interval",
            "decode_tok_s": measured / span if span and span > 0 else None,
            "decode_measured_tokens": measured,
            "first_emission_tokens": first_count,
            "decode_timing_source": decode_timing_source,
            "decode_seconds": span,
            "wall_seconds": end - started,
            "load_seconds": load_seconds,
            "mlx_peak_memory_gib": mx.get_peak_memory() / 1024**3,
            "resources": resources,
            "output_integrity": parse_retain_rows(text) == list(EXPECTED_RETAIN_ROWS),
            "token_ids_path": str((raw / f"{attempt}.tokens.json").relative_to(run)),
            "response_path": str((raw / f"{attempt}.response.txt").relative_to(run)),
            "draft": stats,
            "start_epoch": epoch,
            "end_epoch": end_epoch,
            "power_recorder": power_state,
            "power": power_summary(
                read_mactop_samples(recorder.raw_path), epoch, end_epoch
            ),
            "prefill_chunks": last.benchmark_prefill_chunks,
            "requested_steps": last.benchmark_requested_steps,
        }
        append_jsonl(run / "results.jsonl", row)
        print(json.dumps(row), flush=True)
    finally:
        if sampler is not None:
            sampler.stop()
        if recorder.process is not None and recorder.process.poll() is None:
            recorder.stop()
        await engine.stop()
        logger.removeHandler(handler)
        handler.close()


def main():
    args = arguments()
    if args.repeats < 1 or args.target_tokens < 1 or args.draft_block_size < 2:
        raise ValueError(
            "Positive repeat/prompt counts and a draft block of at least two are required"
        )
    if args.mtp_depth is not None and args.mtp_depth < 1:
        raise ValueError("MTP depth must be positive")
    if args.output_tokens is not None and args.output_tokens < 1:
        raise ValueError("Output cap must be positive")
    if args.mode and not args.arm:
        raise ValueError("An isolated worker requires an explicit arm ID")
    profile, defaults = resolve_profile(args.profile)
    config = {
        "profile": args.profile,
        "profile_snapshot": profile,
        "target_tokens": args.target_tokens,
        "repeats": args.repeats,
        "backend": "oMLX 0.8.6rc1 native VLM engine",
        "prefill_step_size": 256,
        "temperature": args.temperature,
        "top_p": 0.95,
        "top_k": 20,
        "min_p": 0.0,
        "seed": 380027,
        "thinking": "xhigh",
        "kv_quantization": None,
        "cold_kv": True,
        "draft_quantization": "4-bit group64",
        "dflash_block_size": args.draft_block_size,
        "mtp_adaptive_max_depth": args.mtp_depth,
        "output_limit": args.output_tokens or 262144 - args.target_tokens,
        "bounded_diagnostic": args.output_tokens is not None,
        "arms": ["ar", "dflash", "mtp"],
    }
    if args.plan:
        print(json.dumps(config, indent=2))
        return
    if args.mode:
        asyncio.run(worker(args, profile, defaults))
        return
    run = args.run_dir.resolve()
    snapshot = run / "config.json"
    if snapshot.exists():
        if not args.resume or json.loads(snapshot.read_text()) != config:
            raise ValueError("Resume requires identical config")
    elif args.resume:
        raise ValueError("Cannot resume nonexistent run")
    (run / "raw").mkdir(parents=True, exist_ok=True)
    if not snapshot.exists():
        atomic_json(snapshot, config)
    rows = read_jsonl(run / "results.jsonl") if (run / "results.jsonl").exists() else []
    done = {
        r["arm"] for r in rows if r.get("event") == "case_end" and r.get("terminal")
    }
    orders = [("ar", "dflash", "mtp"), ("mtp", "dflash", "ar"), ("dflash", "ar", "mtp")]
    for repeat in range(args.repeats):
        for mode in orders[repeat % len(orders)]:
            arm = f"{mode}_r{repeat + 1}"
            if arm in done:
                continue
            atomic_json(
                run / "state.json",
                {"status": "running", "arm": arm, "pid": os.getpid()},
            )
            cmd = [
                sys.executable,
                __file__,
                "--profile",
                args.profile,
                "--run-dir",
                str(run),
                "--target-tokens",
                str(args.target_tokens),
                "--mode",
                mode,
                "--arm",
                arm,
                "--draft-block-size",
                str(args.draft_block_size),
                "--temperature",
                str(args.temperature),
            ]
            if args.output_tokens is not None:
                cmd += ["--output-tokens", str(args.output_tokens)]
            if args.mtp_depth is not None:
                cmd += ["--mtp-depth", str(args.mtp_depth)]
            child = None
            try:
                with (run / "raw" / f"{arm}.worker.log").open("ab") as log:
                    child = subprocess.Popen(
                        cmd,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        start_new_session=True,
                    )
                    status = child.wait()
                if status:
                    raise RuntimeError(f"{arm} worker exited {status}; inspect log")
            except BaseException as exc:
                stop_process_group(child)
                atomic_json(
                    run / "state.json",
                    {
                        "status": "interrupted"
                        if isinstance(exc, KeyboardInterrupt)
                        else "failed",
                        "arm": arm,
                        "error": str(exc),
                    },
                )
                raise
    rows = read_jsonl(run / "results.jsonl")
    final = {r["arm"]: r for r in rows if r.get("terminal")}
    scored = list(final.values())
    token_lists = [
        json.loads((run / r["token_ids_path"]).read_text())["token_ids"] for r in scored
    ]
    checks = {
        "all_arms_terminal": len(scored) == args.repeats * 3,
        "cold_kv": all(r["cached_tokens"] == 0 for r in scored),
        "actual_prompt_aligned": all(
            r["actual_prompt_tokens"] == r["expected_prompt_tokens"] for r in scored
        ),
        "output_integrity": all(r["output_integrity"] for r in scored),
        "natural_stop": all(r["finish_reason"] == "stop" for r in scored),
        "token_count_complete": all(
            len(ids) == r["actual_output_tokens"] for ids, r in zip(token_lists, scored)
        ),
        "token_parity": bool(token_lists)
        and bool(token_lists[0])
        and all(x == token_lists[0] for x in token_lists),
        "drafting_observed": all(
            r.get("draft") and r["draft"]["cycles"] > 0
            for r in scored
            if r["mode"] != "ar"
        ),
        "power_collected": all(
            r.get("power_recorder", {}).get("available") for r in scored
        ),
    }
    atomic_json(
        run / "scorecard.json",
        {
            "checks": checks,
            "passed": all(checks.values()),
            "scope": f"same backend and quantized target; {args.target_tokens} tokens, Prefill256, thinking xhigh, temperature {args.temperature}",
        },
    )
    atomic_json(
        run / "state.json",
        {
            "status": "complete"
            if all(checks.values())
            else "completed_with_failed_gates",
            "completed_cases": len(scored),
        },
    )


if __name__ == "__main__":
    main()
