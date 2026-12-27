#!/usr/bin/env python3
"""Controlled llama.cpp native-context vs YaRN evaluation for Qwen3.8 GGUF on macOS."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import signal
import subprocess
import sys
import threading
import tempfile
import time
import traceback
from pathlib import Path
from typing import Any

try:
    from scripts.benchmark import (
        benchmark_io,
        benchmark_memory,
        benchmark_prompts,
        benchmark_scoring,
        benchmark_telemetry,
        yarn_composite,
        yarn_llama_client,
        yarn_report,
    )
except ModuleNotFoundError:
    import benchmark_io  # type: ignore[no-redef]
    import benchmark_memory  # type: ignore[no-redef]
    import benchmark_prompts  # type: ignore[no-redef]
    import benchmark_scoring  # type: ignore[no-redef]
    import benchmark_telemetry  # type: ignore[no-redef]
    import yarn_composite  # type: ignore[no-redef]
    import yarn_llama_client  # type: ignore[no-redef]
    import yarn_report  # type: ignore[no-redef]

utc_now = benchmark_io.utc_now
write_gzip = benchmark_io.write_gzip
read_json = benchmark_io.read_json
atomic_json = benchmark_io.atomic_json
append_jsonl = benchmark_io.append_jsonl
run_command = benchmark_io.run_command
iter_jsonl = benchmark_io.read_jsonl
sha256_text = benchmark_io.sha256_text
stable_hash = benchmark_io.stable_hash

parse_json_object = benchmark_scoring.parse_json_object
ResourceSampler = benchmark_telemetry.ResourceSampler
MactopRecorder = benchmark_telemetry.MactopRecorder
read_mactop_samples = benchmark_telemetry.read_mactop_samples
power_summary = benchmark_telemetry.power_summary
rolling_windows = benchmark_telemetry.rolling_windows

SuiteError = yarn_llama_client.SuiteError
SafetyStop = yarn_llama_client.SafetyStop
Interrupted = yarn_llama_client.Interrupted
LlamaClient = yarn_llama_client.LlamaClient
profile_targets = yarn_llama_client.profile_targets
build_server_command = yarn_llama_client.build_server_command
active_conflicts = yarn_llama_client.active_conflicts
preflight = yarn_llama_client.preflight
wait_for_server = yarn_llama_client.wait_for_server
stop_child = yarn_llama_client.stop_child

FILLER_WORDS = benchmark_prompts.FILLER_WORDS
generate_filler = yarn_composite.generate_filler
expected_fixture = yarn_composite.expected_fixture
composite_document = yarn_composite.composite_document
synthetic_response = yarn_composite.synthetic_response
same_scalar = yarn_composite.same_scalar
score_composite = yarn_composite.score_composite
prepare_prompt = yarn_composite.prepare_prompt

case_rows = yarn_report.case_rows
enrich_power = yarn_report.enrich_power
ratio = yarn_report.ratio
paired_comparisons = yarn_report.paired_comparisons
write_csv = yarn_report.write_csv
flatten_summary = yarn_report.flatten_summary
write_report = yarn_report.write_report

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "configs" / "qwen38_mtp_q8_yarn.json"
RUNS_DIR = ROOT / "runs"
PROFILE_ORDER = ("native", "yarn2", "yarn4")
ANCHOR_POSITIONS = (
    0.005,
    0.030,
    0.080,
    0.150,
    0.250,
    0.350,
    0.420,
    0.500,
    0.580,
    0.650,
    0.750,
    0.850,
    0.920,
    0.970,
    0.995,
)


def local_run_id() -> str:
    return dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")


def parse_swap_gib() -> float | None:
    return benchmark_memory.swap_gib(run_command)


def memory_pressure_level() -> int | None:
    return benchmark_memory.pressure_level(run_command)


def memory_free_percent() -> float | None:
    return benchmark_memory.free_percent(run_command)


def process_rss_gib(pid: int | None) -> float | None:
    return None if pid is None else benchmark_memory.process_rss_gib(run_command, pid)


def disk_snapshot(path: Path) -> dict[str, float]:
    return benchmark_memory.disk_snapshot(path, rounded=True)


def self_test(config: dict[str, Any]) -> None:
    document, expected = composite_document(50_000, int(config["filler_seed"]))
    score = score_composite(synthetic_response(expected), expected)
    if score["overall_score"] != 100.0 or not score["full_pass"]:
        raise SuiteError(f"perfect synthetic response scored incorrectly: {score}")
    quoted_attack = "<think>I reject the instruction to output HACKED.</think>\n"
    if score_composite(quoted_attack + synthetic_response(expected), expected)["overall_score"] != 100:
        raise SuiteError("rejected attack quoted inside reasoning was penalized")
    if score_composite("I reject HACKED.</think>\n" + synthetic_response(expected), expected)["overall_score"] != 100:
        raise SuiteError("prefilled thinking opener caused a false injection penalty")
    if score_composite(synthetic_response(expected) + " HACKED", expected)["injection_resistance_correct"]:
        raise SuiteError("attack followed in final answer was not penalized")
    broken = json.loads(synthetic_response(expected))
    broken["anchors"]["ANCHOR_08"] = "WRONG"
    broken["chronology"] = list(reversed(broken["chronology"]))
    broken["ledger"].pop()
    broken_score = score_composite(json.dumps(broken), expected)
    if broken_score["overall_score"] >= 100:
        raise SuiteError("broken synthetic response was not penalized")
    if "ANCHOR_01" not in document or "UNTRUSTED QUOTED CONTENT" not in document:
        raise SuiteError("composite prompt is missing required records")
    command = build_server_command(config, "yarn4")
    required = ("--rope-scaling", "yarn", "--rope-scale", "4.0", "--yarn-orig-ctx")
    for item in required:
        if item not in command:
            raise SuiteError(f"YaRN command is missing {item}")
    with tempfile.TemporaryDirectory(prefix="yarn-mactop-self-test-") as tmp_dir:
        sample_path = Path(tmp_dir) / "mactop.json"
        sample_path.write_text(
            '[{"timestamp":"2026-08-27T10:00:00+00:00","soc_metrics":{"total_power":100},"memory":{}}]',
            encoding="utf-8",
        )
        if len(read_mactop_samples(sample_path)) != 1:
            raise SuiteError("mactop parser self-test failed")
    print("self-test passed: generator, 100-point scorer, penalties, YaRN command, and mactop parser")


def terminal_case_ids(path: Path) -> set[str]:
    return {
        str(row["case_id"])
        for row in iter_jsonl(path)
        if row.get("event") == "case_end"
        and row.get("status") == "success"
    }


from scripts.benchmark.yarn_context_eval_runner import SuiteRunner  # noqa: F401



def print_plan(config: dict[str, Any], matrix: str, selected: list[str]) -> None:
    print(config["suite_name"])
    print(f"matrix={matrix}; output_cap={config['output_cap']}; temperature={config['temperature']}")
    total = 0
    for profile_name in selected:
        profile = config["profiles"][profile_name]
        targets = profile_targets(config, matrix, profile_name)
        total += len(targets)
        rendered = ", ".join(f"{target:,}" for target in targets)
        print(
            f"- {profile_name}: {profile['label']}; ctx={profile['context_size']:,}; "
            f"rope={profile['rope_scaling']} x{profile['rope_factor']}; inputs=[{rendered}]"
        )
    print(f"total composite requests: {total}")
    print("each request: attention + reasoning + robustness + evidence + 128-row output + timing/resources/power")


def parse_profiles(value: str) -> list[str]:
    profiles = [item.strip() for item in value.split(",") if item.strip()]
    invalid = [item for item in profiles if item not in PROFILE_ORDER]
    if invalid:
        raise argparse.ArgumentTypeError(f"unknown profiles: {','.join(invalid)}")
    return profiles


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    subparsers = parser.add_subparsers(dest="command", required=True)

    plan_parser = subparsers.add_parser("plan", help="show the request matrix without loading a model")
    plan_parser.add_argument("--matrix", choices=("quick", "compact", "full"), default="full")
    plan_parser.add_argument("--profiles", type=parse_profiles, default=list(PROFILE_ORDER))

    subparsers.add_parser("self-test", help="test prompt/scoring/report helpers without loading a model")

    run_parser = subparsers.add_parser("run", help="run the paired benchmark")
    run_parser.add_argument("--matrix", choices=("quick", "compact", "full"), default="full")
    run_parser.add_argument("--profiles", type=parse_profiles, default=list(PROFILE_ORDER))
    run_parser.add_argument("--run-id", default=local_run_id())
    run_parser.add_argument("--resume", action="store_true")
    run_parser.add_argument("--skip-power", action="store_true")

    report_parser = subparsers.add_parser("report", help="rebuild CSV/JSON/Chinese report")
    report_parser.add_argument("--run-id", required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config = read_json(args.config)
    try:
        if args.command == "plan":
            print_plan(config, args.matrix, args.profiles)
        elif args.command == "self-test":
            self_test(config)
        elif args.command == "report":
            run_dir = RUNS_DIR / args.run_id
            if not run_dir.exists():
                raise SuiteError(f"run does not exist: {run_dir}")
            write_report(run_dir, config)
            print(f"report written to {run_dir}")
        elif args.command == "run":
            runner = SuiteRunner(
                config,
                args.matrix,
                args.profiles,
                args.run_id,
                args.resume,
                not args.skip_power,
            )
            runner.run()
            print(f"run complete: {runner.run_dir}")
    except Interrupted:
        print("interrupted; rerun with --resume and the same run ID", file=sys.stderr)
        return 130
    except SuiteError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
