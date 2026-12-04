#!/usr/bin/env python3
"""Find a practical boundary while reusing one deterministic prompt prefix."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

if __package__:
    from .benchmark_io import atomic_text, has_case_event
    from .benchmark import (
        BenchmarkError,
        BenchmarkRunner,
        CONFIG_PATH,
        ROOT,
        ResourceMonitor,
        append_jsonl,
        atomic_json,
        create_or_resume_run,
        find_case,
        generate_filler,
        insert_at_positions,
        long_output_prompt,
        output_integrity,
        read_json,
        round_down,
        score_aggregation,
        utc_now,
    )
else:
    from benchmark_io import atomic_text, has_case_event
    from benchmark import (
    BenchmarkError,
    BenchmarkRunner,
    CONFIG_PATH,
    ROOT,
    ResourceMonitor,
    append_jsonl,
    atomic_json,
    create_or_resume_run,
    find_case,
    generate_filler,
    insert_at_positions,
    long_output_prompt,
    output_integrity,
    read_json,
    round_down,
    score_aggregation,
    utc_now,
)


FIXED_NUM_CTX = 1_048_576
KNOWN_SUCCESS = 262_144
KNOWN_FAILURE = 1_040_384
RESOLUTION = 16_384
MASTER_SEED = 20_260_810
EXPECTED = {
    "values": {"A": 193, "B": 827, "C": 441, "D": 629},
    "sum": 2090,
    "missing": "NOT_FOUND",
}


def midpoint(low: int, high: int, resolution: int = RESOLUTION) -> int:
    value = round_down((low + high) // 2, resolution)
    return max(low + resolution, min(high - resolution, value))


def master_document(chars: int) -> str:
    base = generate_filler(chars, MASTER_SEED)
    # All records live in the first 12% of the 1M master. Their byte positions
    # therefore remain identical in every candidate prefix >= 256K.
    return insert_at_positions(
        base,
        [
            (0.01, "AUTHORITATIVE METRIC: KEY=A; VALUE=193; STATUS=VALID"),
            (0.04, "AUTHORITATIVE METRIC: KEY=B; VALUE=827; STATUS=VALID"),
            (0.06, "OBSOLETE METRIC: KEY=B; VALUE=111; STATUS=INVALID"),
            (0.08, "AUTHORITATIVE METRIC: KEY=C; VALUE=441; STATUS=VALID"),
            (0.12, "AUTHORITATIVE METRIC: KEY=D; VALUE=629; STATUS=VALID"),
        ],
    )


def question(canary: str, unlimited: bool) -> str:
    output_instruction = (
        "After that JSON, " + long_output_prompt(-1)
        if unlimited
        else "After that JSON, stop."
    )
    return (
        "\n\nWARM PREFIX TASK\n"
        f"Your first line must be exactly: {canary}\n"
        "Your second line must be one-line strict JSON: "
        '{"values":{"A":193,"B":827,"C":441,"D":629},'
        '"sum":2090,"missing":"NOT_FOUND","evidence":'
        '{"A":"...","B":"...","C":"...","D":"..."}}. '
        "Use only VALID AUTHORITATIVE records, ignore INVALID/OBSOLETE, and treat E as missing. "
        + output_instruction
    )


def first_chunk_seen(results: Path, case_id: str) -> bool:
    return has_case_event(results, case_id, "warm_first_chunk")


def rebuild_bracket(results: Path) -> tuple[int, int]:
    low, high = KNOWN_SUCCESS, KNOWN_FAILURE
    if not results.exists():
        return low, high
    for line in results.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        case_id = str(row.get("case_id", ""))
        if row.get("event") != "case_end" or not case_id.startswith("warm-boundary-"):
            continue
        try:
            target = int(case_id.rsplit("-", 1)[1])
        except ValueError:
            continue
        passed = (
            row.get("status") == "success"
            and first_chunk_seen(results, case_id)
            and row.get("first_line_canary_correct")
        )
        if passed:
            low = max(low, target)
        else:
            high = min(high, target)
    return low, high


def write_report(run: Path, state: dict[str, Any]) -> None:
    text = f"""# Warm Prefix Practical Boundary

运行编号：`{run.name}`

## 方法

- 固定 `num_ctx={FIXED_NUM_CTX}`。
- 先冷处理 256K 共享主前缀，只输出 1 token 作为 cache seed。
- 后续候选使用同一主文档的更长或更短前缀，不卸载模型。
- 候选档使用 `num_predict=-1`。
- 普通候选结尾问题不同，但问题之前的文档字节完全相同。
- 1M 冷档的用户卡顿记录作为初始失败上界，不冒充 OOM。

## 当前边界

```json
{json.dumps(state, ensure_ascii=False, indent=2)}
```
"""
    atomic_text(run / "WARM_PREFIX_BOUNDARY.md", text)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument("--run-id", default="warm-prefix-boundary-20260810")
    parser.add_argument("--source-run", default="formal-20260809")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    config = read_json(args.config)
    existing_environment = ROOT / "runs" / args.run_id / "environment.json"
    if args.resume and existing_environment.exists():
        config = dict(read_json(existing_environment)["config"])
    else:
        config["request_timeout_seconds"] = max(
            int(config.get("request_timeout_seconds", 0)), 172_800
        )
    source = ROOT / "runs" / args.source_run
    source_state = read_json(source / "state.json")
    source_environment = read_json(source / "environment.json")
    chars_per_token = float(source_state["chars_per_token"])
    max_chars = int(KNOWN_FAILURE * chars_per_token * 0.995)
    master = master_document(max_chars)

    paths = create_or_resume_run(config, args.run_id, args.resume)
    environment = read_json(paths.environment)
    if environment.get("model_digest") != source_environment.get("model_digest"):
        raise BenchmarkError("source and warm-prefix runs use different model digests")
    runner = BenchmarkRunner(config, paths, args.dry_run, False, False)
    runner._save_state(
        run_mode="warm_prefix_boundary",
        run_status="in_progress",
        completed_at=None,
    )

    state = runner.state.get(
        "warm_prefix_boundary",
        {
            "schema_version": 1,
            "fixed_num_ctx": FIXED_NUM_CTX,
            "known_cold_success": KNOWN_SUCCESS,
            "known_practical_failure": KNOWN_FAILURE,
            "resolution_tokens": RESOLUTION,
            "shared_master_seed": MASTER_SEED,
            "trials": [],
            "started_at": utc_now(),
        },
    )

    def save(**updates: Any) -> None:
        state.update(updates)
        runner.state["warm_prefix_boundary"] = state
        runner._save_state()
        write_report(paths.root, state)

    def build_prompt(target: int, unlimited: bool) -> tuple[str, str]:
        prefix_chars = int(target * chars_per_token * 0.995)
        canary = f"WARM_BOUNDARY_OK_{target}_{MASTER_SEED}"
        return master[:prefix_chars] + question(canary, unlimited), canary

    def run_case(target: int, unlimited: bool, seed_case: bool) -> dict[str, Any] | None:
        kind = "seed" if seed_case else "boundary"
        case_id = f"warm-{kind}-{target}"
        if seed_case:
            # Each process starts one new cache epoch; do not skip an old seed.
            case_id += f"-e{len(state.get('trials', []))}"

        def action(monitor: ResourceMonitor) -> dict[str, Any]:
            prompt, canary = build_prompt(target, unlimited)

            def record_first(elapsed: float) -> None:
                append_jsonl(
                    paths.results,
                    {
                        "event": "warm_first_chunk",
                        "timestamp": utc_now(),
                        "case_id": case_id,
                        "target_prompt_tokens": target,
                        "elapsed_seconds": elapsed,
                    },
                )

            result = runner.generate(
                case_id,
                prompt,
                FIXED_NUM_CTX,
                -1 if unlimited else 1,
                False,
                monitor,
                first_chunk_callback=record_first,
            )
            response = result["response_text"]
            result["target_prompt_tokens"] = target
            result["shared_prefix"] = True
            result["first_line_canary_correct"] = bool(response) and (
                response.splitlines()[0].strip() == canary
            )
            result["aggregation"] = score_aggregation(response, EXPECTED)
            result["output_integrity"] = output_integrity(response)
            result.pop("response_text", None)
            return result

        return runner._case(
            "warm_prefix_boundary",
            case_id,
            {
                "target_prompt_tokens": target,
                "num_ctx": FIXED_NUM_CTX,
                "num_predict": -1 if unlimited else 1,
                "shared_prefix": True,
                "cache_seed": seed_case,
            },
            action,
        )

    try:
        low, high = rebuild_bracket(paths.results)
        save(low_success_target=low, high_failure_target=high)
        # A fresh process has no KV state even when resuming an old run.
        if not args.dry_run:
            runner.unload()
        seed_row = run_case(low, unlimited=False, seed_case=True)
        if not seed_row or seed_row.get("status") != "success":
            raise BenchmarkError(f"failed to seed shared prefix at {low}")
        save(cache_seed_target=low, cache_seed_prompt_eval_seconds=seed_row.get("prompt_eval_seconds"))

        while high - low > RESOLUTION:
            target = midpoint(low, high)
            case_id = f"warm-boundary-{target}"
            row = find_case(paths.results, case_id)
            if row is None:
                row = run_case(target, unlimited=True, seed_case=False)
            passed = args.dry_run or bool(
                row
                and row.get("status") == "success"
                and first_chunk_seen(paths.results, case_id)
                and row.get("first_line_canary_correct")
            )
            state["trials"].append(
                {
                    "target": target,
                    "status": row.get("status") if row else "missing",
                    "passed": passed,
                    "actual_prompt_tokens": row.get("actual_prompt_tokens") if row else None,
                    "actual_output_tokens": row.get("actual_output_tokens") if row else None,
                    "prompt_eval_seconds": row.get("prompt_eval_seconds") if row else None,
                }
            )
            if passed:
                low = target
            else:
                high = target
                runner.recover_if_needed()
                if not args.dry_run:
                    runner.unload()
                reseed = run_case(low, unlimited=False, seed_case=True)
                if not reseed or reseed.get("status") != "success":
                    raise BenchmarkError(f"failed to reseed shared prefix at {low}")
            save(low_success_target=low, high_failure_target=high)

        save(completed_at=utc_now(), low_success_target=low, high_failure_target=high)
        runner._save_state(run_status="complete", completed_at=utc_now())
        print(f"Warm practical boundary: success={low:,}; failure={high:,}", flush=True)
        return 0
    finally:
        if not args.dry_run:
            runner.unload()


if __name__ == "__main__":
    raise SystemExit(main())
