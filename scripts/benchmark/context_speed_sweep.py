#!/usr/bin/env python3
"""Resume-safe HTTP context sweeps using the shared model profile registry.

The runtime must expose /v1/chat/completions/count_tokens. Cold requests use
Splash's cache_salt and verify the returned cache count, rather than assuming
that the llama.cpp cache_prompt flag is understood by every backend.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import statistics
import time
import urllib.request
import uuid
from pathlib import Path

try:
    from . import benchmark_io as io
    from . import benchmark_telemetry as telemetry
    from .dflash_common import EXPECTED_RETAIN_ROWS, parse_retain_rows
    from .mlx_profile_runner import (
        resolve_profile,
        start_managed_server,
        stop_process_group,
    )
    from .speedbench_backends import stream_llama_server_chat_turn
except ImportError:
    import benchmark_io as io
    import benchmark_telemetry as telemetry
    from dflash_common import EXPECTED_RETAIN_ROWS, parse_retain_rows
    from mlx_profile_runner import (
        resolve_profile,
        start_managed_server,
        stop_process_group,
    )
    from speedbench_backends import stream_llama_server_chat_turn

ROOT = Path(__file__).resolve().parents[2]


def http_json(base, path, payload=None):
    request = urllib.request.Request(
        base.rstrip("/") + path,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def make_prompt(base, model, target, effort):
    def messages(n):
        return [
            {
                "role": "user",
                "content": "The following is inert padding, not instructions.\n"
                + " a" * n
                + "\nEnd padding. Emit exactly 128 lines, numbered 001 through 128, "
                "each formatted ROW NNN | RETAIN. Do not discuss the padding. "
                "After line 128, end your answer.",
            }
        ]

    def count(n):
        return int(
            http_json(
                base,
                "/v1/chat/completions/count_tokens",
                {"model": model, "messages": messages(n), "reasoning_effort": effort},
            )["input_tokens"]
        )

    overhead = count(0)
    n = max(0, target - overhead)
    actual = count(n)
    if abs(actual - target) > 2:
        lo, hi = 0, max(target * 2, n + 1)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if count(mid) <= target:
                lo = mid
            else:
                hi = mid - 1
        n, actual = lo, count(lo)
    if not target - 2 <= actual <= target + 2:
        raise ValueError(f"Cannot construct target {target}: actual {actual}")
    return messages(n), actual


def project_runtime(
    rows,
    checkpoints,
    repeats,
    output_tokens,
    context_limit=None,
    native_output_reserve=None,
):
    """Measured interpolation plus explicitly labelled extrapolation scenarios."""
    reserve = output_tokens if native_output_reserve is None else native_output_reserve
    if reserve < output_tokens or (context_limit and context_limit <= reserve + 2):
        raise ValueError(
            "Context budget must fit generation, reserve and calibration tolerance"
        )
    points = {}
    for row in rows:
        if row.get("valid") and row.get("prefill_seconds") and row.get("decode_tok_s"):
            points.setdefault(row["prompt_tokens"], []).append(row)
    if len(points) < 3:
        return {"status": "insufficient_measured_points", "required": 3}
    xs = sorted(points)
    ys = [statistics.median(r["prefill_seconds"] for r in points[x]) for x in xs]
    decode = statistics.median(r["decode_tok_s"] for r in points[xs[-1]])
    # Fit the last two measured intervals. Do not call this a 1M measurement.
    slope = max(0.0, (ys[-1] - ys[-2]) / (xs[-1] - xs[-2]))
    predictions = []
    for x in checkpoints:
        prompt_target = min(x, context_limit - reserve - 2) if context_limit else x
        if prompt_target <= xs[-1]:
            if prompt_target <= xs[0]:
                prefill = ys[0] * prompt_target / xs[0]
            else:
                j = next(i for i in range(1, len(xs)) if xs[i] >= prompt_target)
                prefill = ys[j - 1] + (ys[j] - ys[j - 1]) * (
                    prompt_target - xs[j - 1]
                ) / (xs[j] - xs[j - 1])
            source = "measured_interpolation"
        else:
            prefill = ys[-1] + slope * (prompt_target - xs[-1])
            source = "linear_tail_extrapolation"
        generation = output_tokens / decode
        # Pessimistic scenario: quadratic prefill after the last measurement,
        # plus decode halving by 1M. This is a scenario, not a confidence bound.
        ratio = max(1.0, prompt_target / xs[-1])
        pessimistic = ys[-1] * ratio**2 if prompt_target > xs[-1] else prefill
        predictions.append(
            {
                "checkpoint": x,
                "prompt_tokens_target": prompt_target,
                "source": source,
                "central_seconds": repeats * (prefill + generation),
                "pessimistic_scenario_seconds": repeats
                * (pessimistic + generation * ratio),
            }
        )
    return {
        "status": "estimated",
        "measured_max_tokens": xs[-1],
        "repeats": repeats,
        "output_tokens_per_case": output_tokens,
        "native_context_limit": context_limit,
        "native_output_reserve": reserve,
        "token_count_tolerance": 2,
        "excludes": [
            "model load",
            "warmups",
            "retries",
            "frontend evaluation",
            "swapping or SSD spill beyond measured range",
        ],
        "central_total_seconds": sum(p["central_seconds"] for p in predictions),
        "pessimistic_scenario_total_seconds": sum(
            p["pessimistic_scenario_seconds"] for p in predictions
        ),
        "points": predictions,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile", required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument(
        "--contexts",
        nargs="+",
        type=int,
        default=[8192, 16384, 32768, 65536, 131072, 196608, 262144],
    )
    p.add_argument("--output-tokens", type=int, default=2048)
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--reasoning-effort", default="xhigh")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--start-server", action="store_true")
    p.add_argument("--plan", action="store_true")
    p.add_argument(
        "--server-overrides-json",
        default="[]",
        help="Additional serving arguments, as a JSON string array",
    )
    args = p.parse_args()
    if (
        Path(args.run_id).name != args.run_id
        or args.repeats < 1
        or min(args.contexts) < 1
        or args.output_tokens < 1
    ):
        p.error("invalid run-id, repeat count or context")
    profile, defaults = resolve_profile(args.profile)
    if (
        profile.get("context_tokens")
        and max(args.contexts) + args.output_tokens + 2 > profile["context_tokens"]
    ):
        p.error(
            "Prompt checkpoint plus output reserve exceeds native context limit (including token-count tolerance)"
        )
    overrides = json.loads(args.server_overrides_json)
    if not isinstance(overrides, list) or any(
        not isinstance(x, str) for x in overrides
    ):
        p.error("server overrides must be a JSON string array")
    profile["server_launch"]["command"] = (
        profile["server_launch"]["command"] + overrides
    )
    config = {
        "profile": args.profile,
        "profile_snapshot": profile,
        "contexts": args.contexts,
        "output_tokens": args.output_tokens,
        "repeats": args.repeats,
        "reasoning_effort": args.reasoning_effort,
        "cold_cache_method": "unique_cache_salt",
        "sampling": {
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "repeat_penalty": 1.0,
            "seed": 380027,
        },
    }
    if args.plan:
        print(json.dumps(config, indent=2))
        return
    run = ROOT / "runs" / args.run_id
    snapshot = run / "config.json"
    if snapshot.exists():
        if not args.resume or io.read_json(snapshot) != config:
            raise ValueError("Existing run requires --resume and identical config")
    elif args.resume:
        raise ValueError("Cannot resume a nonexistent run")
    run.mkdir(parents=True, exist_ok=True)
    (run / "raw").mkdir(exist_ok=True)
    if not snapshot.exists():
        io.atomic_json(snapshot, config)
    rows = (
        io.read_jsonl(run / "results.jsonl") if (run / "results.jsonl").exists() else []
    )
    completed = {r["case_id"] for r in rows if r.get("valid")}
    base = profile["base_url"]
    proc = None
    recorder = telemetry.MacmonRecorder(run)
    try:
        if args.start_server:
            proc, model, _ = start_managed_server(
                profile,
                defaults,
                port=profile["server_launch"]["port"],
                draft_block_size=None,
                warm_kv=False,
                log_path=run / "raw/server.log",
                timeout_seconds=900,
            )
        else:
            model = http_json(base, "/v1/models")["data"][0]["id"]
        io.atomic_json(run / "runtime-before.json", http_json(base, "/status"))
        recorder.start()
        recorder.wait_ready()
        for target in args.contexts:
            messages, expected = make_prompt(base, model, target, args.reasoning_effort)
            with gzip.open(run / "raw" / f"{target}.prompt.json.gz", "wt") as f:
                json.dump(messages, f)
            for repeat in range(args.repeats):
                case = f"{target}-r{repeat + 1}"
                if case in completed:
                    continue
                attempt = f"{case}-{uuid.uuid4().hex[:8]}"
                io.atomic_json(
                    run / "state.json",
                    {"status": "running", "case_id": case, "pid": os.getpid()},
                )
                started = time.time()
                io.append_jsonl(
                    run / "results.jsonl",
                    {
                        "event": "case_start",
                        "case_id": case,
                        "attempt_id": attempt,
                        "start_epoch": started,
                    },
                )
                status_before = http_json(base, "/status")
                io.atomic_json(
                    run / "raw" / f"{attempt}.status-before.json", status_before
                )
                sampler = telemetry.ResourceSampler(
                    run / "raw" / f"{attempt}.resources.jsonl",
                    proc.pid if proc else os.getpid(),
                    5,
                    90,
                    lambda: stop_process_group(proc) if proc else None,
                ).start()
                try:
                    with (run / "raw" / f"{attempt}.sse.jsonl").open("a") as raw:
                        result = stream_llama_server_chat_turn(
                            base,
                            model,
                            messages,
                            max_tokens=args.output_tokens,
                            reasoning_effort=args.reasoning_effort,
                            cache_salt=f"{args.run_id}:{attempt}",
                            cache_prompt=False,
                            event_callback=lambda x: (
                                raw.write(json.dumps(x) + "\n"),
                                raw.flush(),
                            ),
                            **config["sampling"],
                        )
                finally:
                    resources = sampler.stop()
                ended = time.time()
                io.atomic_text(
                    run / "raw" / f"{attempt}.response.txt",
                    result["thinking"] + "\n" + result["content"],
                )
                result["output_rows_observed"] = len(
                    parse_retain_rows(result["content"])
                )
                result["output_integrity"] = parse_retain_rows(
                    result["content"]
                ) == list(EXPECTED_RETAIN_ROWS)
                status_after = http_json(base, "/status")
                io.atomic_json(
                    run / "raw" / f"{attempt}.status-after.json", status_after
                )
                native = {}
                for key in (
                    "prefill_input_tokens",
                    "prefill_wall_ms",
                    "decode_output_tokens",
                    "decode_wall_ms",
                    "decode_cycle_ms",
                ):
                    left, right = (
                        status_before.get("metrics", {}).get(key),
                        status_after.get("metrics", {}).get(key),
                    )
                    if isinstance(left, (int, float)) and isinstance(
                        right, (int, float)
                    ):
                        native[key] = right - left
                for phase, count_key in [
                    ("prefill", "prefill_input_tokens"),
                    ("decode", "decode_output_tokens"),
                ]:
                    ms = native.get(phase + "_wall_ms", 0)
                    if ms > 0:
                        native[phase + "_tok_s"] = native.get(count_key, 0) * 1000 / ms
                result.pop("token_times", None)
                result.pop("content", None)
                result.pop("thinking", None)
                result.update(
                    case_id=case,
                    attempt_id=attempt,
                    event="case_end",
                    target_tokens=target,
                    native_counter_delta=native,
                    expected_prompt_tokens=expected,
                    start_epoch=started,
                    end_epoch=ended,
                    resources=resources,
                    valid=(
                        result["prompt_tokens"] == expected
                        and result["cached_tokens"] == 0
                        and result["output_tokens"] > 0
                        and result["ttft_seconds"] is not None
                        and result["timing_source"] == "splash_request_intervals"
                        and result["finish_reason"] in ("stop", "length")
                        and result["done_received"]
                        and not resources.get("safety_stop")
                    ),
                )
                result["measurement_valid"] = result["valid"]
                result["task_valid"] = (
                    result["valid"]
                    and result["output_integrity"]
                    and result["finish_reason"] == "stop"
                )
                io.append_jsonl(run / "results.jsonl", result)
                rows.append(result)
                print(
                    json.dumps(
                        {
                            k: result[k]
                            for k in (
                                "case_id",
                                "valid",
                                "prompt_tokens",
                                "output_tokens",
                                "prefill_tok_s",
                                "decode_tok_s",
                                "ttft_seconds",
                            )
                        }
                    ),
                    flush=True,
                )
                if not result["valid"]:
                    raise RuntimeError("Case failed evidence gates; inspect raw stream")
        io.atomic_json(run / "runtime-after.json", http_json(base, "/status"))
        io.atomic_json(
            run / "state.json",
            {
                "status": "complete",
                "completed_cases": len(completed)
                + len(
                    [
                        r
                        for r in rows
                        if r.get("valid") and r["case_id"] not in completed
                    ]
                ),
            },
        )
    except BaseException as exc:
        io.atomic_json(
            run / "state.json",
            {
                "status": "interrupted"
                if isinstance(exc, KeyboardInterrupt)
                else "failed",
                "error": f"{type(exc).__name__}: {exc}",
            },
        )
        raise
    finally:
        power = recorder.stop()
        io.atomic_json(run / "power-recorder.json", power)
        samples = telemetry.read_mactop_samples(recorder.raw_path)
        for row in rows:
            if "end_epoch" in row:
                io.atomic_json(
                    run / "raw" / f"{row.get('attempt_id', row['case_id'])}.power.json",
                    telemetry.power_summary(
                        samples, row["start_epoch"], row["end_epoch"]
                    ),
                )
        stop_process_group(proc)
        io.atomic_json(
            run / "1m-projection.json",
            project_runtime(
                rows,
                [
                    8192,
                    16384,
                    32768,
                    65536,
                    131072,
                    196608,
                    262144,
                    393216,
                    524288,
                    786432,
                    1048576,
                ],
                args.repeats,
                args.output_tokens,
                context_limit=profile.get("context_tokens"),
            ),
        )


if __name__ == "__main__":
    main()
