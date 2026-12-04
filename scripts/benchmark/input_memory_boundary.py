#!/usr/bin/env python3
"""Find the practical long-context boundary with fixed 1M Ollama context.

Each cold trial processes a deterministic large prompt and then generates with
no token cap. The first output chunk proves that the input was processed; the
rest of the stream measures sustained decode, memory growth, and output decay.
If the first near-1M trial cannot produce a token, the script bisects from the
known 256K success at 16K-token resolution.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

if __package__:
    from .benchmark_io import atomic_text, has_case_event
    from .benchmark import (
        aggregation_question,
        append_jsonl,
        BenchmarkError,
        BenchmarkRunner,
        CONFIG_PATH,
        ROOT,
        ResourceMonitor,
        create_or_resume_run,
        find_case,
        embed_aggregation_records,
        generate_filler,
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
    aggregation_question,
    append_jsonl,
    BenchmarkError,
    BenchmarkRunner,
    CONFIG_PATH,
    ROOT,
    ResourceMonitor,
    create_or_resume_run,
    find_case,
    embed_aggregation_records,
    generate_filler,
    long_output_prompt,
    output_integrity,
    read_json,
    round_down,
    score_aggregation,
    utc_now,
)


DEFAULT_SOURCE_RUN = "formal-20260809"
FIXED_NUM_CTX = 1_048_576
DEFAULT_HIGH_TARGET = 1_040_384
DEFAULT_RESOLUTION = 16_384


def prompt_for_target(
    target_tokens: int, chars_per_token: float, seed: int
) -> tuple[str, dict[str, Any], str]:
    # The calibration is based on the same deterministic filler vocabulary.
    # Leave a small margin because prompt_eval_count is authoritative.
    target_chars = int(target_tokens * chars_per_token * 0.995)
    document, expected = embed_aggregation_records(generate_filler(target_chars, seed))
    canary = f"BOUNDARY_OK_{target_tokens}_{seed}"
    instruction = (
        "\n\nBOUNDARY OUTPUT TASK\n"
        f"Your first line must be exactly: {canary}\n"
        "Your second line must contain the aggregation JSON requested next.\n"
        + aggregation_question()
        + "\nAfter the JSON line, continue with this unlimited ledger task:\n"
        + long_output_prompt(-1)
    )
    return document + instruction, expected, canary


def terminal_trial(paths: Any, case_id: str) -> dict[str, Any] | None:
    return find_case(paths.results, case_id)


def first_chunk_seen(results: Path, case_id: str) -> bool:
    return has_case_event(results, case_id, "input_first_chunk")


def input_stage_succeeded(
    row: dict[str, Any] | None, results: Path, case_id: str, dry_run: bool
) -> bool:
    if dry_run:
        return bool(row and row.get("status") == "success")
    return first_chunk_seen(results, case_id) or bool(
        row
        and row.get("status") == "success"
        and int(row.get("actual_output_tokens", 0)) > 0
    )


def write_boundary_report(paths: Any, boundary: dict[str, Any]) -> None:
    if boundary.get("dry_run"):
        conclusion = (
            "这是 DRY-RUN，只验证状态和报告流程，没有调用模型。"
            f"实际运行的第一个目标将是 {boundary.get('high_target_tokens'):,} tokens。"
        )
    elif boundary.get("model_limit_passed"):
        conclusion = (
            f"接近 1M 的目标输入成功，实际处理 "
            f"{boundary.get('max_success_actual_tokens'):,} tokens。"
            "并已进入不限 token 的持续输出阶段。"
            "在模型支持的 1M 上下文范围内没有观察到输入阶段 OOM；"
            "当前边界是模型上下文上限，而不是本机内存失败。"
        )
    else:
        failure_kind = boundary.get("upper_failure_kind") or "resource_or_runtime_failure"
        conclusion = (
            f"最大成功实际输入：{boundary.get('max_success_actual_tokens'):,} tokens；"
            f"最小失败目标：{boundary.get('min_failure_target_tokens'):,} tokens。"
            f"边界分辨率：{boundary.get('resolution_tokens'):,} tokens。"
            f"上界失败类型：{failure_kind}。"
        )
    text = f"""# 1M Context Real-Input Memory Boundary

运行编号：`{paths.root.name}`

## 结论

{conclusion}

## 方法

- 固定 `num_ctx={FIXED_NUM_CTX}`。
- 每档使用 `num_predict=-1`，不人为限制输出长度。
- 第一条输出证明输入已处理；随后继续记录解码速度、内存与输出完整性。
- 每档冷启动，不复用跨请求 prompt cache。
- 先测试接近 1M；失败后从已验证的 256K 下界二分。
- Ollama 返回的 `prompt_eval_count` 是实际输入长度。
- 首 token 前 OOM、runner 退出、API 断开或持续 critical 算输入失败。
- 首 token 后失败单独记为生成阶段失败，不冒充输入 OOM。

## 边界数据

```json
{json.dumps(boundary, ensure_ascii=False, indent=2)}
```
"""
    atomic_text(paths.root / "INPUT_MEMORY_BOUNDARY.md", text)


def boundary_midpoint(low: int, high: int, resolution: int) -> int:
    midpoint = round_down((low + high) // 2, resolution)
    return max(low + resolution, min(high - resolution, midpoint))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument("--run-id", default="input-boundary-1m-20260809")
    parser.add_argument("--source-run", default=DEFAULT_SOURCE_RUN)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--high-target", type=int, default=DEFAULT_HIGH_TARGET)
    parser.add_argument("--resolution", type=int, default=DEFAULT_RESOLUTION)
    parser.add_argument(
        "--single-target",
        action="store_true",
        help="run only high-target and do not continue into automatic bisection",
    )
    args = parser.parse_args()

    config = read_json(args.config)
    existing_environment_path = ROOT / "runs" / args.run_id / "environment.json"
    if args.resume and existing_environment_path.exists():
        # Resume with the exact config snapshot that created this run. New test
        # matrix keys added to the shared config must not invalidate old evidence.
        config = dict(read_json(existing_environment_path)["config"])
    else:
        # A near-1M prefill plus unlimited decode can exceed the general 12h timeout.
        config["request_timeout_seconds"] = max(
            int(config.get("request_timeout_seconds", 0)), 172_800
        )
    source_root = ROOT / "runs" / args.source_run
    source_state = read_json(source_root / "state.json")
    source_environment = read_json(source_root / "environment.json")
    chars_per_token = float(source_state["chars_per_token"])
    source_success = find_case(
        source_root / "results.jsonl", "context-262144-s1"
    )
    if source_success is None or source_success.get("status") != "success":
        raise BenchmarkError(
            f"source run {args.source_run} has no successful 256K input case"
        )
    known_success_target = int(
        source_success.get("target_prompt_tokens")
        or source_success.get("parameters", {}).get("target_prompt_tokens", 262_144)
    )
    known_success_actual = int(source_success["actual_prompt_tokens"])

    paths = create_or_resume_run(config, args.run_id, args.resume)
    environment = read_json(paths.environment)
    if (
        source_environment.get("model_digest")
        and environment.get("model_digest") != source_environment.get("model_digest")
    ):
        raise BenchmarkError("source success and boundary run use different model digests")

    runner = BenchmarkRunner(
        config,
        paths,
        dry_run=args.dry_run,
        smoke=False,
        capture_screen=False,
    )
    runner._save_state(
        run_mode="input_memory_boundary",
        run_status="in_progress",
        completed_at=None,
    )

    boundary = runner.state.get(
        "input_memory_boundary",
        {
            "schema_version": 1,
            "dry_run": args.dry_run,
            "fixed_num_ctx": FIXED_NUM_CTX,
            "num_predict": -1,
            "source_run": args.source_run,
            "source_model_digest": source_environment.get("model_digest"),
            "known_success_target_tokens": known_success_target,
            "known_success_actual_tokens": known_success_actual,
            "low_success_target_tokens": known_success_target,
            "max_success_actual_tokens": known_success_actual,
            "high_target_tokens": args.high_target,
            "min_failure_target_tokens": None,
            "resolution_tokens": args.resolution,
            "chars_per_token": chars_per_token,
            "trials": [],
            "started_at": utc_now(),
        },
    )

    def save_boundary() -> None:
        runner.state["input_memory_boundary"] = boundary
        runner._save_state()
        write_boundary_report(paths, boundary)

    def run_trial(target: int) -> dict[str, Any] | None:
        case_id = f"input-memory-{target}"

        def action(monitor: ResourceMonitor) -> dict[str, Any]:
            runner.unload()
            prompt, aggregation_expected, canary = prompt_for_target(
                target,
                chars_per_token,
                int(config["filler_seed"]) + target,
            )

            def record_first_chunk(elapsed: float) -> None:
                append_jsonl(
                    paths.results,
                    {
                        "event": "input_first_chunk",
                        "timestamp": utc_now(),
                        "phase": "input_memory_boundary",
                        "case_id": case_id,
                        "target_prompt_tokens": target,
                        "elapsed_seconds": elapsed,
                    },
                )

            result = runner.generate(
                case_id,
                prompt,
                FIXED_NUM_CTX,
                -1,
                False,
                monitor,
                first_chunk_callback=record_first_chunk,
            )
            result["target_prompt_tokens"] = target
            result["actual_total_tokens"] = (
                result["actual_prompt_tokens"] + result["actual_output_tokens"]
            )
            result["actual_to_target_ratio"] = (
                result["actual_prompt_tokens"] / target
            )
            response = result["response_text"]
            result["first_line_canary_correct"] = (
                response.splitlines()[0].strip() == canary if response else False
            )
            result["aggregation"] = score_aggregation(
                response, aggregation_expected
            )
            result["output_integrity"] = output_integrity(response)
            result.pop("response_text", None)
            return result

        row = runner._case(
            "input_memory_boundary",
            case_id,
            {
                "target_prompt_tokens": target,
                "num_ctx": FIXED_NUM_CTX,
                "num_predict": -1,
                "cold": True,
            },
            action,
        )
        return row if row is not None else terminal_trial(paths, case_id)

    try:
        high = int(boundary["high_target_tokens"])
        high_case = f"input-memory-{high}"
        high_row = terminal_trial(paths, high_case)
        if high_row is None:
            high_row = run_trial(high)

        if input_stage_succeeded(high_row, paths.results, high_case, args.dry_run):
            actual = int(high_row.get("actual_prompt_tokens") or high)
            boundary["max_success_actual_tokens"] = actual
            boundary["low_success_target_tokens"] = high
            boundary["model_limit_passed"] = True
            boundary["unlimited_generation_status"] = (
                high_row.get("status") if high_row else "unknown"
            )
            boundary["actual_output_tokens"] = (
                high_row.get("actual_output_tokens") if high_row else None
            )
            boundary["done_reason"] = high_row.get("done_reason") if high_row else None
            boundary["completed_at"] = utc_now()
            boundary["trials"].append(
                {
                    "target": high,
                    "actual": actual,
                    "input_status": "success",
                    "generation_status": high_row.get("status") if high_row else None,
                    "actual_output_tokens": high_row.get("actual_output_tokens") if high_row else None,
                }
            )
            save_boundary()
            runner._save_state(run_status="complete", completed_at=utc_now())
            if args.dry_run:
                print(
                    f"DRY-RUN complete; planned high target={high:,}", flush=True
                )
            else:
                print(
                    f"No input OOM within model limit: actual_prompt_tokens={actual:,}",
                    flush=True,
                )
            return 0

        boundary["min_failure_target_tokens"] = high
        boundary["upper_failure_kind"] = (
            high_row.get("interruption_reason")
            or high_row.get("error_type")
            or high_row.get("status")
            if high_row
            else "missing_result"
        )
        boundary["trials"].append(
            {
                "target": high,
                "actual": high_row.get("actual_prompt_tokens") if high_row else None,
                "status": high_row.get("status") if high_row else "failed",
                "error": high_row.get("error") if high_row else "missing result",
            }
        )
        save_boundary()
        if args.single_target:
            boundary["model_limit_passed"] = False
            boundary["single_target_only"] = True
            boundary["completed_at"] = utc_now()
            save_boundary()
            runner._save_state(run_status="complete", completed_at=utc_now())
            print(f"Single target failed: {high:,}", flush=True)
            return 1
        runner.recover_if_needed()

        low = int(boundary["low_success_target_tokens"])
        high = int(boundary["min_failure_target_tokens"])
        resolution = int(boundary["resolution_tokens"])
        while high - low > resolution:
            midpoint = boundary_midpoint(low, high, resolution)
            row = terminal_trial(paths, f"input-memory-{midpoint}")
            if row is None:
                row = run_trial(midpoint)
            case_id = f"input-memory-{midpoint}"
            if input_stage_succeeded(row, paths.results, case_id, args.dry_run):
                actual = int(row.get("actual_prompt_tokens") or midpoint)
                low = midpoint
                boundary["low_success_target_tokens"] = low
                boundary["max_success_actual_tokens"] = max(
                    int(boundary["max_success_actual_tokens"]), actual
                )
                status = "success"
            else:
                high = midpoint
                boundary["min_failure_target_tokens"] = high
                actual = row.get("actual_prompt_tokens") if row else None
                status = row.get("status") if row else "failed"
                runner.recover_if_needed()
            boundary["trials"].append(
                {
                    "target": midpoint,
                    "actual": actual,
                    "status": status,
                    "error": row.get("error") if row else None,
                }
            )
            save_boundary()

        boundary["model_limit_passed"] = False
        boundary["completed_at"] = utc_now()
        save_boundary()
        runner._save_state(run_status="complete", completed_at=utc_now())
        print(
            "Boundary: max success actual="
            f"{boundary['max_success_actual_tokens']:,}; "
            f"min failure target={boundary['min_failure_target_tokens']:,}",
            flush=True,
        )
        return 0
    finally:
        if not args.dry_run:
            runner.unload()


if __name__ == "__main__":
    raise SystemExit(main())
