"""Phase execution methods for BenchmarkRunner (baseline through stability)."""
from __future__ import annotations

import shutil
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


try:
    from scripts.benchmark.benchmark_phases_scaling import allocation_summary, context_summary, find_case, round_down, round_up
except ModuleNotFoundError:
    from benchmark_phases_scaling import allocation_summary, context_summary, find_case, round_down, round_up  # type: ignore[no-redef]


class BenchmarkTaskPhasesMixin:
    def phase_aggregation(self) -> None:
        targets = (
            [2048]
            if self.smoke
            else list(self.config.get("aggregation_targets", []))
        )
        output_tokens = 128 if self.smoke else int(
            self.config.get("aggregation_output_tokens", 1024)
        )
        allocation_max = int(
            allocation_summary(self.paths.results, include_planned=self.dry_run).get("max_success") or 0
        )
        if not allocation_max and not self.dry_run:
            raise BenchmarkError("allocation phase has no successful context size")
        chars_per_token = self._chars_per_token()
        for target in targets:
            case_id = f"aggregation-{target}"
            num_ctx = round_up(target + output_tokens + 2048, 8192)
            if allocation_max and num_ctx > allocation_max:
                self._record_skip(
                    "aggregation",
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
                prompt, expected = aggregation_prompt(
                    target,
                    chars_per_token,
                    int(self.config["filler_seed"]) + 900 + target,
                )
                result = self.generate(
                    case_id,
                    prompt,
                    num_ctx,
                    output_tokens,
                    bool(self.config.get("think_quality", True)),
                    monitor,
                )
                result["target_prompt_tokens"] = target
                result["aggregation"] = score_aggregation(
                    result["response_text"], expected
                )
                result.pop("response_text", None)
                return result

            self._case(
                "aggregation",
                case_id,
                {
                    "target_prompt_tokens": target,
                    "output_cap": output_tokens,
                    "num_ctx": num_ctx,
                    "cold": True,
                },
                action,
            )

    def phase_output(self) -> None:
        allocation_max = int(allocation_summary(self.paths.results, include_planned=self.dry_run).get("max_success") or 0)
        caps = [64, 128] if self.smoke else list(self.config["output_caps"])
        if not allocation_max and not self.dry_run:
            raise BenchmarkError("allocation phase has no successful context size")
        for cap in caps:
            reserve = 8192
            if cap + reserve > allocation_max and not self.dry_run:
                self._record_skip(
                    "output",
                    f"output-{cap}",
                    {"output_cap": cap},
                    f"requires {cap + reserve} context but maximum allocation is {allocation_max}",
                )
                continue
            case_id = f"output-{cap}"
            num_ctx = min(allocation_max or cap + reserve, round_up(cap + reserve, 8192))

            def action(
                monitor: ResourceMonitor,
                cap: int = cap,
                case_id: str = case_id,
                num_ctx: int = num_ctx,
            ) -> dict[str, Any]:
                self.unload()
                result = self.generate(
                    case_id,
                    long_output_prompt(cap),
                    num_ctx,
                    cap,
                    False,
                    monitor,
                )
                result["output_integrity"] = output_integrity(result["response_text"])
                result.pop("response_text", None)
                return result

            row = self._case(
                "output", case_id, {"output_cap": cap, "num_ctx": num_ctx}, action
            )
            if row is None:
                row = find_case(self.paths.results, case_id, include_planned=self.dry_run)
            if row and row.get("status") != "success":
                self.recover_if_needed()
                break

        if not self.smoke:
            cap = -1
            configured_wall = self.config.get("unlimited_output_wall_seconds")
            wall_limit = (
                int(configured_wall)
                if configured_wall is not None and int(configured_wall) > 0
                else None
            )
            case_id = "output-unlimited-8h" if wall_limit == 28800 else "output-unlimited"
            num_ctx = allocation_max

            def action(monitor: ResourceMonitor) -> dict[str, Any]:
                self.unload()
                result = self.generate(
                    case_id,
                    long_output_prompt(allocation_max),
                    num_ctx,
                    cap,
                    False,
                    monitor,
                    wall_limit=wall_limit,
                )
                result["output_integrity"] = output_integrity(result["response_text"])
                result.pop("response_text", None)
                return result

            self._case(
                "output",
                case_id,
                {"output_cap": -1, "num_ctx": num_ctx, "wall_limit": wall_limit},
                action,
            )

    def phase_combined(self) -> None:
        allocation_max = int(allocation_summary(self.paths.results, include_planned=self.dry_run).get("max_success") or 0)
        stable = int(context_summary(self.paths.results, include_planned=self.dry_run).get("max_success_actual") or 0)
        chars_per_token = self._chars_per_token()
        pairs = [[2048, 64]] if self.smoke else [list(pair) for pair in self.config["combined_fixed"]]
        if stable and not self.smoke:
            pairs.extend(
                [
                    [int(stable * 0.50), int(stable * 0.25)],
                    [int(stable * 0.75), max(8192, int(stable * 0.15))],
                ]
            )
        seen: set[tuple[int, int]] = set()
        for input_target, output_cap in pairs:
            key = (
                round_down(input_target, 1024) if input_target >= 1024 else input_target,
                round_down(output_cap, 1024) if output_cap >= 1024 else output_cap,
            )
            if key in seen:
                continue
            seen.add(key)
            reserve = max(16384, int(allocation_max * 0.05))
            required = key[0] + key[1] + reserve
            case_id = f"combined-{key[0]}in-{key[1]}out"
            if required > allocation_max and not self.dry_run:
                self._record_skip(
                    "combined",
                    case_id,
                    {"input_target": key[0], "output_cap": key[1]},
                    f"requires {required} context but maximum allocation is {allocation_max}",
                )
                continue
            num_ctx = min(allocation_max or required, round_up(required, 8192))

            def action(
                monitor: ResourceMonitor,
                input_target: int = key[0],
                output_cap: int = key[1],
                case_id: str = case_id,
                num_ctx: int = num_ctx,
            ) -> dict[str, Any]:
                self.unload()
                filler = generate_filler(
                    int(input_target * chars_per_token * 0.97),
                    int(self.config["filler_seed"]) + input_target,
                )
                prompt = filler + "\n\n" + long_output_prompt(output_cap)
                result = self.generate(
                    case_id, prompt, num_ctx, output_cap, False, monitor
                )
                result["target_input_tokens"] = input_target
                result["output_integrity"] = output_integrity(result["response_text"])
                result.pop("response_text", None)
                return result

            self._case(
                "combined",
                case_id,
                {"input_target": key[0], "output_cap": key[1], "num_ctx": num_ctx},
                action,
            )

    def phase_reasoning(self) -> None:
        cases = read_json(CASES_PATH)["cases"]
        stable = int(context_summary(self.paths.results, include_planned=self.dry_run).get("max_success_actual") or 0)
        allocation_max = int(allocation_summary(self.paths.results, include_planned=self.dry_run).get("max_success") or 32768)
        chars_per_token = self._chars_per_token()
        levels = [2048] if self.smoke else [32768, 131072, int(stable * 0.5), int(stable * 0.9)]
        levels = sorted({round_down(level, 1024) for level in levels if level > 0 and level <= stable})
        placements = [0.05, 0.50, 0.95]
        for level_index, level in enumerate(levels):
            selected = [cases[(level_index * 3 + offset) % len(cases)] for offset in range(3)]
            for offset, case in enumerate(selected):
                placement = placements[offset]
                case_id = f"reasoning-{case['id']}-{level}-p{int(placement * 100)}"
                reserve = max(4096, int(allocation_max * 0.02))
                num_ctx = min(allocation_max, round_up(level + reserve, 8192))

                def action(
                    monitor: ResourceMonitor,
                    case: dict[str, Any] = case,
                    level: int = level,
                    placement: float = placement,
                    case_id: str = case_id,
                    num_ctx: int = num_ctx,
                ) -> dict[str, Any]:
                    filler = generate_filler(
                        int(level * chars_per_token * 0.97),
                        int(self.config["filler_seed"]) + level + int(placement * 100),
                    )
                    document = insert_at_positions(filler, [(placement, case["evidence"])])
                    prompt = (
                        document
                        + "\n\nQUESTION: "
                        + case["question"]
                        + '\nReturn strict JSON: {"answer":"...","evidence":"short reason"}.'
                    )
                    result = self.generate(
                        case_id,
                        prompt,
                        num_ctx,
                        2048,
                        bool(self.config["think_quality"]),
                        monitor,
                    )
                    result["quality_score"] = score_quality(
                        result["response_text"], str(case["answer"])
                    )
                    result["quality_case"] = case["id"]
                    result["placement"] = placement
                    result["target_prompt_tokens"] = level
                    result.pop("response_text", None)
                    return result

                self._case(
                    "reasoning",
                    case_id,
                    {"quality_case": case["id"], "target_prompt_tokens": level, "placement": placement},
                    action,
                )

    def phase_repo(self) -> None:
        files = fixture_files(ROOT / "fixtures" / "codebase")
        packed = pack_files(files)
        case_id = "repo-pure-model"
        allocation_max = int(
            allocation_summary(self.paths.results, include_planned=self.dry_run).get("max_success") or 65536
        )
        repo_num_ctx = min(65536, allocation_max)

        def action(monitor: ResourceMonitor) -> dict[str, Any]:
            prompt = (
                "Inspect this repository. Find and fix both the boolean parsing bug and SQL injection. "
                "Return a unified diff only. Do not add dependencies.\n\n"
                + packed
            )
            result = self.generate(
                case_id,
                prompt,
                repo_num_ctx,
                256 if self.smoke else min(8192, max(256, repo_num_ctx // 4)),
                bool(self.config["think_quality"]),
                monitor,
            )
            result["repo_score"] = score_repo_patch(result["response_text"])
            result.pop("response_text", None)
            return result

        self._case(
            "repo",
            case_id,
            {"files": sorted(files), "num_ctx": repo_num_ctx},
            action,
        )
        workspace = self.paths.raw / "agent_workspace"
        if not workspace.exists():
            shutil.copytree(ROOT / "fixtures" / "codebase", workspace)
        atomic_json(
            self.paths.raw / "agent_scorecard.json",
            {
                "status": "pending_manual_agent_run",
                "workspace": str(workspace),
                "task": str(workspace / "AGENT_TASK.md"),
                "validation": "PYTHONPATH=. python3 -m unittest discover -s tests -v",
            },
        )

    def phase_stability(self) -> None:
        stable_target = int(context_summary(self.paths.results, include_planned=self.dry_run).get("max_success_target") or 0)
        stable_actual = int(context_summary(self.paths.results, include_planned=self.dry_run).get("max_success_actual") or 0)
        if self.smoke:
            stable_target = 2048
            stable_actual = 2048
        if not stable_target and not self.dry_run:
            raise BenchmarkError("context phase has no stable target")
        chars_per_token = self._chars_per_token()
        allocation_max = int(allocation_summary(self.paths.results, include_planned=self.dry_run).get("max_success") or 32768)
        reserve = max(16384, int(allocation_max * 0.05))
        num_ctx = min(allocation_max, round_up(stable_target + reserve, 8192))
        for index, mode in enumerate(("cold", "cold", "warm"), 1):
            case_id = f"stability-{mode}-r{index}"

            def action(
                monitor: ResourceMonitor,
                mode: str = mode,
                index: int = index,
                case_id: str = case_id,
                num_ctx: int = num_ctx,
            ) -> dict[str, Any]:
                if mode == "cold":
                    self.unload()
                prompt, expected = retrieval_prompt(
                    stable_target,
                    chars_per_token,
                    int(self.config["filler_seed"]) + 500 + index,
                )
                result = self.generate(case_id, prompt, num_ctx, 1024, False, monitor)
                result["retrieval"] = score_retrieval(result["response_text"], expected)
                result["stable_reference_actual_tokens"] = stable_actual
                result.pop("response_text", None)
                return result

            self._case(
                "stability",
                case_id,
                {"mode": mode, "target_prompt_tokens": stable_target, "num_ctx": num_ctx},
                action,
            )
