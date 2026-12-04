#!/usr/bin/env python3
"""Controlled llama.cpp native-context vs YaRN evaluation for Qwen3.8 GGUF on macOS."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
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


class SuiteRunner:
    def __init__(
        self,
        config: dict[str, Any],
        matrix: str,
        profiles: list[str],
        run_id: str,
        resume: bool,
        capture_power: bool,
    ):
        self.config = config
        self.matrix = matrix
        self.profiles = profiles
        self.run_id = run_id
        self.run_dir = RUNS_DIR / run_id
        self.results_path = self.run_dir / "results.jsonl"
        self.state_path = self.run_dir / "state.json"
        self.stop_event = threading.Event()
        self.client = LlamaClient(str(config["host"]), int(config["port"]))
        self.capture_power = capture_power
        self.config_hash = stable_hash({"config": config, "matrix": matrix, "profiles": profiles})
        self.completed: set[str] = set()
        self.state: dict[str, Any] = {}

        if self.run_dir.exists() and not resume:
            raise SuiteError(f"run already exists; pass --resume to continue: {self.run_dir}")
        self.run_dir.mkdir(parents=True, exist_ok=True)
        if self.state_path.exists():
            self.state = read_json(self.state_path)
            if self.state.get("config_hash") != self.config_hash:
                raise SuiteError("resume refused because configuration or matrix changed")
        self.completed = terminal_case_ids(self.results_path)
        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)

    def _handle_signal(self, signum: int, _frame: Any) -> None:
        self.stop_event.set()
        self.client.abort_current()
        self._save_state(interrupted_by=signal.Signals(signum).name)

    def _save_state(self, **updates: Any) -> None:
        self.state.update(updates)
        self.state.update(
            {
                "schema_version": 1,
                "run_id": self.run_id,
                "config_hash": self.config_hash,
                "matrix": self.matrix,
                "profiles": self.profiles,
                "completed_case_ids": sorted(self.completed),
                "updated_at": utc_now(),
            }
        )
        atomic_json(self.state_path, self.state)

    def run(self) -> None:
        environment = preflight(self.config)
        atomic_json(self.run_dir / "environment.json", environment)
        atomic_json(self.run_dir / "config.snapshot.json", self.config)
        self._save_state(status="running", started_at=self.state.get("started_at", utc_now()))
        mactop = MactopRecorder(self.run_dir, int(self.config["mactop_interval_ms"]))
        if self.capture_power:
            mactop.start()
        else:
            mactop.error = "disabled by --skip-power"

        try:
            for profile_name in self.profiles:
                if self.stop_event.is_set():
                    raise Interrupted("stop requested")
                self._run_profile(profile_name)
            planned = {
                f"{profile}-{target}"
                for profile in self.profiles
                for target in profile_targets(self.config, self.matrix, profile)
            }
            self.completed = terminal_case_ids(self.results_path)
            remaining = sorted(planned - self.completed)
            self._save_state(
                status="complete" if not remaining else "partial",
                completed_at=utc_now() if not remaining else None,
                current_case=None,
                remaining_case_ids=remaining,
            )
        except Interrupted:
            self._save_state(status="interrupted", current_case=None)
            raise
        finally:
            mactop_result = mactop.stop()
            atomic_json(self.run_dir / "mactop.summary.json", mactop_result)
            write_report(self.run_dir, self.config)

    def _run_profile(self, profile_name: str) -> None:
        profile = self.config["profiles"][profile_name]
        targets = profile_targets(self.config, self.matrix, profile_name)
        remaining = [
            target
            for target in targets
            if f"{profile_name}-{target}" not in self.completed
        ]
        if not remaining:
            print(f"[{profile_name}] all cases already complete", flush=True)
            return

        command = build_server_command(self.config, profile_name)
        profile_dir = self.run_dir / "raw" / "servers" / profile_name
        profile_dir.mkdir(parents=True, exist_ok=True)
        atomic_json(profile_dir / "command.json", command)
        log_handle = (profile_dir / "llama-server.log").open("a", encoding="utf-8")
        load_started = time.monotonic()
        process: subprocess.Popen[Any] | None = None
        try:
            process = subprocess.Popen(command, stdout=log_handle, stderr=subprocess.STDOUT, text=True)
            append_jsonl(
                self.results_path,
                {
                    "event": "profile_start",
                    "timestamp": utc_now(),
                    "profile": profile_name,
                    "settings": profile,
                    "server_pid": process.pid,
                    "command": command,
                },
            )
            print(
                f"[{profile_name}] loading {profile['label']} for {len(remaining)} remaining cases",
                flush=True,
            )
            wait_for_server(self.client, process, self.stop_event)
            load_seconds = time.monotonic() - load_started
            props = self.client.get("/props", timeout=10)
            atomic_json(profile_dir / "props.json", props)
            append_jsonl(
                self.results_path,
                {
                    "event": "profile_ready",
                    "timestamp": utc_now(),
                    "profile": profile_name,
                    "load_seconds": load_seconds,
                    "server_pid": process.pid,
                    "reported_context": props.get("default_generation_settings", {}).get("n_ctx"),
                },
            )
            profile_failed = False
            for target in targets:
                case_id = f"{profile_name}-{target}"
                if case_id in self.completed:
                    print(f"  skip completed {case_id}", flush=True)
                    continue
                if profile_failed:
                    self._skip_case(profile_name, target, "earlier server failure in this profile")
                    continue
                if self.stop_event.is_set():
                    raise Interrupted("stop requested")
                ok = self._run_case(profile_name, target, process)
                profile_failed = not ok and process.poll() is not None
        except (SuiteError, OSError) as exc:
            if self.stop_event.is_set():
                raise Interrupted("stop requested") from exc
            append_jsonl(
                self.results_path,
                {
                    "event": "profile_end",
                    "timestamp": utc_now(),
                    "profile": profile_name,
                    "status": "runner_failure",
                    "error": f"{type(exc).__name__}: {exc}",
                },
            )
            for target in targets:
                if f"{profile_name}-{target}" not in self.completed:
                    self._skip_case(profile_name, target, f"profile failed: {exc}")
        finally:
            if process is not None:
                stop_child(process)
            log_handle.close()
            append_jsonl(
                self.results_path,
                {
                    "event": "profile_stopped",
                    "timestamp": utc_now(),
                    "profile": profile_name,
                    "server_returncode": process.returncode if process is not None else None,
                },
            )

    def _skip_case(self, profile_name: str, target: int, reason: str) -> None:
        case_id = f"{profile_name}-{target}"
        append_jsonl(
            self.results_path,
            {
                "event": "case_end",
                "timestamp": utc_now(),
                "case_id": case_id,
                "profile": profile_name,
                "target_prompt_tokens": target,
                "status": "skipped",
                "reason": reason,
            },
        )
        self._save_state(current_case=None)

    def _run_case(
        self,
        profile_name: str,
        target: int,
        process: subprocess.Popen[Any],
    ) -> bool:
        case_id = f"{profile_name}-{target}"
        profile = self.config["profiles"][profile_name]
        print(f"  [{case_id}] preparing deterministic prompt", flush=True)
        prompt, expected, prompt_meta = prepare_prompt(
            self.client,
            self.run_dir,
            target,
            int(self.config["filler_seed"]),
        )
        actual_planned = int(prompt_meta["actual_prompt_tokens"])
        reserve = int(profile["context_size"]) - actual_planned
        if reserve < int(self.config["output_cap"]):
            raise SuiteError(
                f"{case_id} leaves only {reserve} tokens, below output cap "
                f"{self.config['output_cap']}"
            )

        case_metadata = {
            "case_id": case_id,
            "profile": profile_name,
            "profile_label": profile["label"],
            "context_size": profile["context_size"],
            "rope_scaling": profile["rope_scaling"],
            "rope_factor": profile["rope_factor"],
            "target_prompt_tokens": target,
            "planned_prompt_tokens": actual_planned,
            "output_cap": self.config["output_cap"],
        }
        start_epoch = time.time()
        append_jsonl(
            self.results_path,
            {
                "event": "case_start",
                "timestamp": utc_now(),
                "started_epoch": start_epoch,
                **case_metadata,
                "prompt_sha256": prompt_meta["sha256"],
            },
        )
        self._save_state(current_case=case_id, current_profile=profile_name)
        resource_path = self.run_dir / "raw" / "resources" / f"{case_id}.jsonl"
        monitor = ResourceSampler(
            resource_path,
            process.pid,
            int(self.config["resource_sample_seconds"]),
            int(self.config["critical_memory_grace_seconds"]),
            self.client.abort_current,
        ).start()
        status = "failed"
        result: dict[str, Any] = {}
        try:
            print(
                f"  [{case_id}] running one composite quality + performance request "
                f"({actual_planned} input, up to {self.config['output_cap']} output)",
                flush=True,
            )
            response_text, final, ttft, progress = self.client.stream_completion(
                prompt,
                int(self.config["output_cap"]),
                float(self.config["temperature"]),
                int(self.config["seed"]),
            )
            if monitor.safety_event.is_set():
                raise SafetyStop(monitor.reason or "resource safety stop")
            score = score_composite(response_text, expected)
            response_meta = write_gzip(
                self.run_dir / "raw" / "responses" / f"{case_id}.txt.gz",
                response_text,
            )
            atomic_json(
                self.run_dir / "raw" / "responses" / f"{case_id}.terminal.json",
                final,
            )
            if progress:
                atomic_json(
                    self.run_dir / "raw" / "responses" / f"{case_id}.progress.json",
                    progress,
                )
            timings = final.get("timings", {})
            prompt_tokens = timings.get("prompt_n", final.get("tokens_evaluated"))
            output_tokens = timings.get("predicted_n")
            result = {
                "actual_prompt_tokens": prompt_tokens,
                "output_tokens": output_tokens,
                "prefill_tok_s": timings.get("prompt_per_second"),
                "decode_tok_s": timings.get("predicted_per_second"),
                "prompt_ms": timings.get("prompt_ms"),
                "predicted_ms": timings.get("predicted_ms"),
                "ttft_seconds": ttft,
                "client_wall_seconds": final.get("client_wall_seconds"),
                "tokens_cached": final.get("tokens_cached"),
                "tokens_evaluated": final.get("tokens_evaluated"),
                "truncated": final.get("truncated"),
                "stop_type": final.get("stop_type"),
                "response": response_meta,
                "score": score,
            }
            status = "success"
        except SafetyStop as exc:
            status = "safety_stop"
            result = {"error": str(exc)}
        except Exception as exc:
            status = "runner_failure" if process.poll() is not None else "failed"
            result = {
                "error": f"{type(exc).__name__}: {exc}",
                "traceback": traceback.format_exc(),
                "server_returncode": process.poll(),
            }
        finally:
            resources = monitor.stop()
            end_epoch = time.time()
            record = {
                "event": "case_end",
                "timestamp": utc_now(),
                "started_epoch": start_epoch,
                "ended_epoch": end_epoch,
                **case_metadata,
                "status": status,
                "resources": resources,
                **result,
            }
            append_jsonl(self.results_path, record)
            if status == "success":
                self.completed.add(case_id)
            self._save_state(current_case=None)
            score_value = result.get("score", {}).get("overall_score")
            prefill = result.get("prefill_tok_s")
            decode = result.get("decode_tok_s")
            print(
                f"  [{case_id}] {status}; score={score_value}; "
                f"prefill={prefill}; decode={decode}; ttft={result.get('ttft_seconds')}",
                flush=True,
            )
        return status == "success"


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
