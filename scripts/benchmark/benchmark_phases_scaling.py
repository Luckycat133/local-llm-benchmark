"""Phase execution methods for BenchmarkRunner (baseline through stability)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

try:
    from scripts.benchmark import (
        benchmark_io,
        benchmark_prompts,
        benchmark_scoring,
        ollama_client,
    )
except ModuleNotFoundError:  # Direct invocation outside the repository root.
    import benchmark_io
    import benchmark_prompts
    import benchmark_scoring
    import ollama_client

ROOT = Path(__file__).resolve().parents[2]
CASES_PATH = ROOT / "configs" / "cases.json"

read_json = benchmark_io.read_json
write_gzip = benchmark_io.write_gzip
append_jsonl = benchmark_io.append_jsonl
atomic_json = benchmark_io.atomic_json
utc_now = benchmark_io.utc_now
safe_name = benchmark_io.safe_name

BenchmarkError = ollama_client.BenchmarkError
SafetyStop = ollama_client.SafetyStop
ResourceMonitor = ollama_client.ResourceMonitor

generate_filler = benchmark_prompts.generate_filler
insert_at_positions = benchmark_prompts.insert_at_positions
aggregation_prompt = benchmark_prompts.aggregation_prompt
retrieval_prompt = benchmark_prompts.retrieval_prompt
long_output_prompt = benchmark_prompts.long_output_prompt
fixture_files = benchmark_prompts.fixture_files
pack_files = benchmark_prompts.pack_files

score_retrieval = benchmark_scoring.score_retrieval
score_aggregation = benchmark_scoring.score_aggregation
output_integrity = benchmark_scoring.output_integrity
score_quality = benchmark_scoring.score_quality
score_repo_patch = benchmark_scoring.score_repo_patch


def round_up(value: int, step: int) -> int:
    return ((int(value) + step - 1) // step) * step


def round_down(value: int, step: int) -> int:
    return (int(value) // step) * step


def phase_rows(
    path: Path, phase: str, *, include_planned: bool = True
) -> list[dict[str, Any]]:
    return [
        row
        for row in benchmark_io.read_jsonl(path)
        if row.get("event") == "case_end"
        and row.get("phase") == phase
        and (include_planned or row.get("dry_run") is not True)
    ]


def last_success(path: Path, phase: str) -> dict[str, Any] | None:
    rows = [row for row in phase_rows(path, phase) if row.get("status") == "success"]
    return rows[-1] if rows else None


def find_case(
    path: Path, case_id: str, *, include_planned: bool = True
) -> dict[str, Any] | None:
    rows = [
        row
        for row in benchmark_io.read_jsonl(path)
        if row.get("event") == "case_end"
        and row.get("case_id") == case_id
        and (include_planned or row.get("dry_run") is not True)
    ]
    return rows[-1] if rows else None


def allocation_summary(path: Path, *, include_planned: bool = True) -> dict[str, Any]:
    return benchmark_scoring.summarize_allocation_rows(
        phase_rows(path, "allocation", include_planned=include_planned)
    )


def context_summary(path: Path, *, include_planned: bool = True) -> dict[str, Any]:
    return benchmark_scoring.summarize_context_rows(
        phase_rows(path, "context", include_planned=include_planned)
    )


class BenchmarkScalingPhasesMixin:
    def phase_baseline(self) -> None:
        caps = [32, 64] if self.smoke else list(self.config["baseline_output_caps"])
        for cap in caps:
            repeats = 3 if cap == caps[0] else 1
            for repeat in range(repeats):
                case_id = f"baseline-{cap}-r{repeat + 1}"

                def action(monitor: ResourceMonitor, cap: int = cap, case_id: str = case_id, repeat: int = repeat) -> dict[str, Any]:
                    if repeat == 0:
                        self.unload()
                    result = self.generate(
                        case_id,
                        long_output_prompt(cap),
                        32768,
                        cap,
                        False,
                        monitor,
                    )
                    result.pop("response_text", None)
                    return result

                self._case("baseline", case_id, {"output_cap": cap}, action)

    def phase_allocation(self) -> None:
        candidates = [32768] if self.smoke else list(self.config["allocation_candidates"])
        successes: list[int] = []
        first_failure: int | None = None
        for value in candidates:
            case_id = f"allocation-{value}"

            row = self._allocation_case(case_id, value)
            if row and row.get("status") == "success":
                successes.append(value)
            else:
                first_failure = value
                self.recover_if_needed()
                break

        if successes and first_failure is not None and not self.smoke and not self.dry_run:
            low = max(successes)
            high = first_failure
            for step in (
                int(self.config["allocation_refine_coarse"]),
                int(self.config["allocation_refine_fine"]),
            ):
                while high - low > step:
                    value = ((low + high) // (2 * step)) * step
                    value = max(low + step, min(high - step, value))
                    case_id = f"allocation-refine-{value}"

                    row = self._allocation_case(case_id, value, refine_step=step)
                    if row and row.get("status") == "success":
                        low = value
                    else:
                        high = value
                    self.recover_if_needed()
        summary = allocation_summary(self.paths.results, include_planned=self.dry_run)
        self.state["allocation"] = summary
        self._save_state()

    def phase_context(self) -> None:
        allocation = allocation_summary(self.paths.results, include_planned=self.dry_run)
        allocation_max = allocation.get("max_success")
        if self.smoke:
            allocation_max = 32768
            candidates = [2048, 4096]
        else:
            candidates = list(self.config["input_candidates"])
        if not allocation_max and not self.dry_run:
            raise BenchmarkError("allocation phase has no successful context size")
        allocation_max = int(allocation_max or self.config["allocation_candidates"][0])
        chars_per_token = self._chars_per_token()
        reserve = max(
            int(self.config["min_output_reserve"]),
            int(allocation_max * float(self.config["reserve_fraction"])),
        )
        boundary_target = round_down(allocation_max - reserve, 8192)
        if self.config.get("append_context_near_limit_target", True) and boundary_target > 0:
            candidates.append(boundary_target)
        viable = sorted({value for value in candidates if value + reserve <= allocation_max})
        if not viable and self.smoke:
            viable = candidates
        successes: list[int] = []
        retrieval_failures: list[int] = []
        failure_target: int | None = None
        for target in viable:
            case_id = f"context-{target}-s1"
            num_ctx = min(allocation_max, round_up(target + reserve, 8192))

            def action(
                monitor: ResourceMonitor,
                target: int = target,
                case_id: str = case_id,
                num_ctx: int = num_ctx,
            ) -> dict[str, Any]:
                self.unload()
                prompt, expected = retrieval_prompt(
                    target, chars_per_token, int(self.config["filler_seed"])
                )
                result = self.generate(case_id, prompt, num_ctx, 1024, False, monitor)
                result["retrieval"] = score_retrieval(result["response_text"], expected)
                result["target_prompt_tokens"] = target
                result.pop("response_text", None)
                if result["actual_prompt_tokens"] >= num_ctx - 8:
                    result["possible_input_truncation"] = True
                    raise BenchmarkError(
                        f"prompt count {result['actual_prompt_tokens']} reached num_ctx {num_ctx}"
                    )
                return result

            row = self._case(
                "context",
                case_id,
                {"target_prompt_tokens": target, "num_ctx": num_ctx, "seed": 1},
                action,
            )
            if row is None:
                row = find_case(self.paths.results, case_id, include_planned=self.dry_run)
            if row and row.get("status") == "success":
                successes.append(target)
                if not row.get("retrieval", {}).get("full_pass"):
                    retrieval_failures.append(target)
            elif row:
                failure_target = target
                self.recover_if_needed()
                break

        if successes and failure_target is not None and not self.dry_run and not self.smoke:
            low = max(successes)
            high = failure_target
            for step in (
                int(self.config["allocation_refine_coarse"]),
                int(self.config["allocation_refine_fine"]),
            ):
                while high - low > step:
                    target = ((low + high) // (2 * step)) * step
                    target = max(low + step, min(high - step, target))
                    case_id = f"context-{target}-s1"
                    num_ctx = min(allocation_max, round_up(target + reserve, 8192))

                    def action(
                        monitor: ResourceMonitor,
                        target: int = target,
                        case_id: str = case_id,
                        num_ctx: int = num_ctx,
                    ) -> dict[str, Any]:
                        self.unload()
                        prompt, expected = retrieval_prompt(
                            target, chars_per_token, int(self.config["filler_seed"])
                        )
                        result = self.generate(case_id, prompt, num_ctx, 1024, False, monitor)
                        result["retrieval"] = score_retrieval(result["response_text"], expected)
                        result["target_prompt_tokens"] = target
                        result.pop("response_text", None)
                        return result

                    row = self._case(
                        "context",
                        case_id,
                        {"target_prompt_tokens": target, "num_ctx": num_ctx, "seed": 1, "refine_step": step},
                        action,
                    )
                    if row is None:
                        row = find_case(self.paths.results, case_id, include_planned=self.dry_run)
                    if row and row.get("status") == "success":
                        low = target
                        successes.append(target)
                        if not row.get("retrieval", {}).get("full_pass"):
                            retrieval_failures.append(target)
                    else:
                        high = target
                        failure_target = target
                        self.recover_if_needed()

        retest_seeds = tuple(
            int(value) for value in self.config.get("context_retest_seeds", [2, 3])
        )
        if successes and not self.dry_run and retest_seeds:
            retest_targets = [max(successes)]
            if retrieval_failures:
                retest_targets.append(min(retrieval_failures))
            if failure_target is not None:
                retest_targets.append(failure_target)
            for target in sorted(set(retest_targets)):
                for seed_index in retest_seeds:
                    case_id = f"context-{target}-s{seed_index}"
                    num_ctx = min(allocation_max, round_up(target + reserve, 8192))

                    def action(
                        monitor: ResourceMonitor,
                        target: int = target,
                        seed_index: int = seed_index,
                        case_id: str = case_id,
                        num_ctx: int = num_ctx,
                    ) -> dict[str, Any]:
                        self.unload()
                        prompt, expected = retrieval_prompt(
                            target,
                            chars_per_token,
                            int(self.config["filler_seed"]) + seed_index,
                        )
                        result = self.generate(case_id, prompt, num_ctx, 1024, False, monitor)
                        result["retrieval"] = score_retrieval(result["response_text"], expected)
                        result["target_prompt_tokens"] = target
                        result.pop("response_text", None)
                        return result

                    self._case(
                        "context",
                        case_id,
                        {"target_prompt_tokens": target, "num_ctx": num_ctx, "seed": seed_index},
                        action,
                    )

        self.state["context"] = context_summary(
            self.paths.results, include_planned=self.dry_run
        )
        self._save_state()

    def phase_cache(self) -> None:
        context = context_summary(self.paths.results, include_planned=self.dry_run)
        stable_target = int(context.get("max_success_target") or 0)
        allocation_max = int(
            allocation_summary(self.paths.results, include_planned=self.dry_run).get("max_success") or 0
        )
        if self.smoke:
            targets = [2048]
        else:
            targets = list(self.config.get("cache_targets", [8192, 131072]))
        # Cache targets are configured in requested-token units.  The runtime's
        # actual token count can be lower because filler sizing is approximate,
        # so compare requested targets with the last proven requested target.
        usable_limit = stable_target or allocation_max
        targets = sorted(
            {value for value in targets if value and (not usable_limit or value <= usable_limit)}
        )
        if not targets and not self.dry_run:
            raise BenchmarkError("cache phase has no usable context target")
        chars_per_token = self._chars_per_token()
        allocation_max = allocation_max or 32768
        reserve = max(16384, int(allocation_max * 0.05))
        for target in targets:
            num_ctx = min(allocation_max, round_up(target + reserve, 8192))
            prompt, expected = retrieval_prompt(
                target, chars_per_token, int(self.config["filler_seed"]) + 100
            )
            prefix, _, _query = prompt.rpartition("\nQUESTIONS:")
            questions = [
                "\nQUESTIONS:" + _query,
                "\nQUESTIONS:" + _query + " Recheck every value carefully before answering.",
            ]
            for mode, suffix in zip(("cold", "warm"), questions):
                case_id = f"cache-{target}-{mode}"

                def action(
                    monitor: ResourceMonitor,
                    mode: str = mode,
                    case_id: str = case_id,
                    suffix: str = suffix,
                    prefix: str = prefix,
                    num_ctx: int = num_ctx,
                    expected: dict[str, Any] = expected,
                ) -> dict[str, Any]:
                    if mode == "cold":
                        self.unload()
                    result = self.generate(
                        case_id,
                        prefix + suffix,
                        num_ctx,
                        int(self.config.get("cache_output_tokens", 512)),
                        False,
                        monitor,
                    )
                    result["cache_mode"] = mode
                    result["retrieval"] = score_retrieval(result["response_text"], expected)
                    result.pop("response_text", None)
                    return result

                self._case(
                    "cache",
                    case_id,
                    {"target_prompt_tokens": target, "num_ctx": num_ctx, "mode": mode},
                    action,
                )

    def phase_depth_decode(self) -> None:
        targets = (
            [1024, 2048]
            if self.smoke
            else list(self.config.get("depth_decode_targets", []))
        )
        output_tokens = 64 if self.smoke else int(
            self.config.get("depth_decode_output_tokens", 2048)
        )
        allocation_max = int(
            allocation_summary(self.paths.results, include_planned=self.dry_run).get("max_success") or 0
        )
        if not allocation_max and not self.dry_run:
            raise BenchmarkError("allocation phase has no successful context size")
        chars_per_token = self._chars_per_token()
        for target in targets:
            case_id = f"depth-decode-{target}"
            num_ctx = round_up(target + output_tokens + 2048, 8192)
            if allocation_max and num_ctx > allocation_max:
                self._record_skip(
                    "depth_decode",
                    case_id,
                    {"target_prompt_tokens": target, "output_cap": output_tokens},
                    f"requires num_ctx={num_ctx} but allocation max is {allocation_max}",
                )
                continue

            def action(
                monitor: ResourceMonitor,
                target: int = target,
                case_id: str = case_id,
                num_ctx: int = num_ctx,
            ) -> dict[str, Any]:
                self.unload()
                filler = generate_filler(
                    max(4096, int(target * chars_per_token * 0.985)),
                    int(self.config["filler_seed"]) + 700 + target,
                )
                prompt = filler + "\n\n" + long_output_prompt(output_tokens)
                result = self.generate(
                    case_id, prompt, num_ctx, output_tokens, False, monitor
                )
                result["target_prompt_tokens"] = target
                result["output_integrity"] = output_integrity(result["response_text"])
                result.pop("response_text", None)
                return result

            self._case(
                "depth_decode",
                case_id,
                {
                    "target_prompt_tokens": target,
                    "output_cap": output_tokens,
                    "num_ctx": num_ctx,
                    "cold": True,
                },
                action,
            )

    def _allocation_case(
        self, case_id: str, value: int, **parameters: int
    ) -> dict[str, Any] | None:
        def action(monitor: ResourceMonitor) -> dict[str, Any]:
            self.unload()
            result = self.generate(case_id, ".", value, 1, False, monitor)
            observed = self.allocated_context()
            result["observed_num_ctx"] = observed
            if observed != value:
                raise BenchmarkError(
                    f"requested num_ctx={value}, Ollama reports {observed}"
                )
            return result

        row = self._case("allocation", case_id, {"requested_num_ctx": value, **parameters}, action)
        if row is None:
            return find_case(self.paths.results, case_id, include_planned=self.dry_run)
        return row

    def _chars_per_token(self) -> float:
        stored = self.state.get("chars_per_token")
        if self.dry_run:
            return float(stored) if stored else 4.0
        case_id = "context-calibration"
        if stored:
            if stored == 4.0:
                row = find_case(self.paths.results, case_id, include_planned=False)
                if row and row.get("status") == "success" and row.get("chars_per_token"):
                    measured = float(row["chars_per_token"])
                    if measured != stored:
                        self._save_state(chars_per_token=measured)
                    return measured
            return float(stored)
        text = generate_filler(32768, int(self.config["filler_seed"]))

        def action(monitor: ResourceMonitor) -> dict[str, Any]:
            result = self.generate(case_id, text + "\nReply OK.", 32768, 1, False, monitor)
            count = max(1, result["actual_prompt_tokens"])
            result["chars_per_token"] = len(text) / count
            return result

        row = self._case("context", case_id, {"calibration_chars": len(text)}, action)
        if row is None:
            row = find_case(self.paths.results, case_id, include_planned=False)
        value = float((row or {}).get("chars_per_token", 4.0))
        self.state["chars_per_token"] = value
        self._save_state()
        return value
