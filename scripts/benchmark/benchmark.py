#!/usr/bin/env python3
"""Reproducible local Ollama engineering benchmark for macOS.

Benchmark execution uses only the Python standard library. Long-running phases
are append-only and resumable. Use ``python3 benchmark.py doctor`` first.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import hashlib
import json
import signal
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Callable

try:
    from scripts.benchmark import (
        benchmark_io,
        benchmark_memory,
        benchmark_phases_scaling,
        benchmark_phases_tasks,
        benchmark_prompts,
        benchmark_scoring,
        ollama_client,
    )
except ModuleNotFoundError:  # Direct invocation outside the repository root.
    import benchmark_io
    import benchmark_memory
    import benchmark_phases_scaling
    import benchmark_phases_tasks
    import benchmark_prompts
    import benchmark_scoring
    import ollama_client

utc_now = benchmark_io.utc_now
write_gzip = benchmark_io.write_gzip
iter_jsonl = benchmark_io.read_jsonl
read_json = benchmark_io.read_json
atomic_json = benchmark_io.atomic_json
append_jsonl = benchmark_io.append_jsonl
run_command = benchmark_io.run_command
stable_hash = benchmark_io.stable_hash
safe_name = benchmark_io.safe_name

parse_json_object = benchmark_scoring.parse_json_object
score_aggregation = benchmark_scoring.score_aggregation
score_retrieval = benchmark_scoring.score_retrieval
output_integrity = benchmark_scoring.output_integrity
score_quality = benchmark_scoring.score_quality
score_repo_patch = benchmark_scoring.score_repo_patch
summarize_resources = benchmark_scoring.summarize_resources

BenchmarkError = ollama_client.BenchmarkError
SafetyStop = ollama_client.SafetyStop
Interrupted = ollama_client.Interrupted
TeeWriter = ollama_client.TeeWriter
OllamaClient = ollama_client.OllamaClient
RunPaths = ollama_client.RunPaths
ResourceMonitor = ollama_client.ResourceMonitor

FILLER_WORDS = benchmark_prompts.FILLER_WORDS
AGGREGATION_VALUES = benchmark_prompts.AGGREGATION_VALUES
generate_filler = benchmark_prompts.generate_filler
insert_at_positions = benchmark_prompts.insert_at_positions
embed_aggregation_records = benchmark_prompts.embed_aggregation_records
aggregation_question = benchmark_prompts.aggregation_question
aggregation_prompt = benchmark_prompts.aggregation_prompt
retrieval_prompt = benchmark_prompts.retrieval_prompt
long_output_prompt = benchmark_prompts.long_output_prompt
fixture_files = benchmark_prompts.fixture_files
pack_files = benchmark_prompts.pack_files

BenchmarkScalingPhasesMixin = benchmark_phases_scaling.BenchmarkScalingPhasesMixin
BenchmarkTaskPhasesMixin = benchmark_phases_tasks.BenchmarkTaskPhasesMixin
round_up = benchmark_phases_scaling.round_up
round_down = benchmark_phases_scaling.round_down
phase_rows = benchmark_phases_scaling.phase_rows
last_success = benchmark_phases_scaling.last_success
find_case = benchmark_phases_scaling.find_case
allocation_summary = benchmark_phases_scaling.allocation_summary
context_summary = benchmark_phases_scaling.context_summary

ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG_PATH = ROOT / "configs" / "benchmark_config.json"
CASES_PATH = ROOT / "configs" / "cases.json"
RUNS_DIR = ROOT / "runs"
PHASES = (
    "baseline",
    "allocation",
    "context",
    "depth_decode",
    "cache",
    "aggregation",
    "output",
    "combined",
    "reasoning",
    "repo",
    "stability",
)


def local_run_id() -> str:
    return dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def parse_swap_gib() -> float | None:
    return benchmark_memory.swap_gib(run_command)


def memory_pressure_level() -> int | None:
    return benchmark_memory.pressure_level(run_command)


def memory_free_percent() -> float | None:
    return benchmark_memory.free_percent(run_command)


def disk_snapshot(path: Path) -> dict[str, float]:
    return benchmark_memory.disk_snapshot(path, rounded=True)


def system_snapshot(client: OllamaClient | None = None) -> dict[str, Any]:
    return ollama_client.system_snapshot(client, root=ROOT, command_fn=run_command)


def collect_environment(config: dict[str, Any], client: OllamaClient) -> dict[str, Any]:
    return ollama_client.collect_environment(config, client, root=ROOT)


def doctor(config: dict[str, Any]) -> int:
    return ollama_client.doctor(config, root=ROOT)


def terminal_case_ids(
    path: Path, retry_failed: bool = False, *, include_planned: bool = False
) -> set[str]:
    terminal_statuses = {"success", "skipped", "safety_stop"}
    if not retry_failed:
        terminal_statuses.add("failed")
    latest_status: dict[str, str] = {}
    for row in iter_jsonl(path):
        if (
            row.get("event") == "case_end"
            and row.get("case_id")
            and (include_planned or row.get("dry_run") is not True)
        ):
            latest_status[str(row["case_id"])] = str(row.get("status"))
    return {
        case_id
        for case_id, status in latest_status.items()
        if status in terminal_statuses
    }


def _recorded_attempts_all_planned(path: Path) -> bool:
    """Recognize only intact, explicitly marked dry-only attempt histories."""
    pending: str | None = None
    saw_plan = False
    try:
        with path.open(encoding="utf-8") as ledger:
            for line in ledger:
                if not line.strip():
                    continue
                row = json.loads(line)
                if not isinstance(row, dict):
                    return False
                event = row.get("event")
                if event not in ("case_start", "case_end"):
                    continue
                case_id = row.get("case_id")
                if not isinstance(case_id, str) or not case_id:
                    return False
                if event == "case_start":
                    if pending is not None:
                        return False
                    pending = case_id
                else:
                    if case_id != pending or row.get("dry_run") is not True:
                        return False
                    pending = None
                    saw_plan = True
    except (OSError, UnicodeError, json.JSONDecodeError):
        return False
    return saw_plan and not pending


class BenchmarkRunner(BenchmarkScalingPhasesMixin, BenchmarkTaskPhasesMixin):
    def __init__(
        self,
        config: dict[str, Any],
        paths: RunPaths,
        dry_run: bool,
        smoke: bool,
        capture_screen: bool,
        retry_failed: bool = False,
    ):
        self.config = config
        self.paths = paths
        self.dry_run = dry_run
        self.smoke = smoke
        self.capture_screen = capture_screen
        self.client = OllamaClient(
            config["ollama_host"],
            int(config["ollama_port"]),
            int(config["request_timeout_seconds"]),
        )
        self.stop_requested = False
        self.completed = terminal_case_ids(
            paths.results, retry_failed=retry_failed, include_planned=dry_run
        )
        self.state = read_json(paths.state) if paths.state.exists() else {}
        # Older dry runs cached a 4.0 estimate. Discard it only if the old
        # ledger proves every recorded attempt was planned, not from run_mode.
        if (
            not dry_run
            and self.state.get("chars_per_token") == 4.0
            and _recorded_attempts_all_planned(paths.results)
        ):
            self.state.pop("chars_per_token")
        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)

    def _handle_signal(self, signum: int, _frame: Any) -> None:
        self.stop_requested = True
        self.client.abort_current()
        self._save_state(interrupted_by=signal.Signals(signum).name)

    def _save_state(self, **updates: Any) -> None:
        self.state.update(updates)
        self.state["updated_at"] = utc_now()
        self.state["completed_case_ids"] = sorted(self.completed)
        atomic_json(self.paths.state, self.state)

    def _case(
        self,
        phase: str,
        case_id: str,
        parameters: dict[str, Any],
        action: Callable[[ResourceMonitor], dict[str, Any]],
    ) -> dict[str, Any] | None:
        if case_id in self.completed:
            print(f"  ↪ skip completed {case_id}", flush=True)
            return None
        if self.stop_requested:
            raise Interrupted("stop requested")

        start = {
            "event": "case_start",
            "timestamp": utc_now(),
            "phase": phase,
            "case_id": case_id,
            "parameters": parameters,
        }
        append_jsonl(self.paths.results, start)
        self._save_state(current_case=case_id, current_phase=phase)
        monitor = ResourceMonitor(
            self.paths, case_id, self.config, self.client, self.capture_screen
        ).start()
        status = "failed"
        result: dict[str, Any] = {}
        started = time.monotonic()
        try:
            if self.dry_run:
                result = {"dry_run": True, "planned_parameters": parameters}
            else:
                result = action(monitor)
            status = result.pop("status", "success")
        except SafetyStop as exc:
            status = "safety_stop"
            result = {"error_type": type(exc).__name__, "error": str(exc)}
        except Interrupted as exc:
            status = "interrupted"
            result = {"error_type": type(exc).__name__, "error": str(exc)}
        except Exception as exc:
            status = (
                "interrupted"
                if self.stop_requested
                else "safety_stop"
                if monitor.safety_event.is_set()
                else "failed"
            )
            result = {
                "error_type": type(exc).__name__,
                "error": str(exc),
                "traceback": traceback.format_exc(limit=20),
            }
        finally:
            samples = monitor.stop()
        end = {
            "event": "case_end",
            "timestamp": utc_now(),
            "phase": phase,
            "case_id": case_id,
            "status": status,
            "parameters": parameters,
            "wall_seconds": round(time.monotonic() - started, 6),
            "resource_summary": summarize_resources(samples),
            "safety_reason": monitor.reason,
            **result,
        }
        append_jsonl(self.paths.results, end)
        if status != "interrupted":
            self.completed.add(case_id)
        self._save_state(current_case=None, current_phase=None)
        symbol = "✓" if status == "success" else "!"
        print(f"  {symbol} {case_id}: {status} ({end['wall_seconds']:.1f}s)", flush=True)
        if status == "interrupted":
            raise Interrupted(result.get("error", "interrupted"))
        return end

    def generate(
        self,
        case_id: str,
        prompt: str,
        num_ctx: int,
        num_predict: int,
        think: bool,
        monitor: ResourceMonitor,
        keep_alive: int | str = -1,
        wall_limit: int | None = None,
        first_chunk_callback: Callable[[float], None] | None = None,
    ) -> dict[str, Any]:
        options = {
            "num_ctx": int(num_ctx),
            "num_predict": int(num_predict),
            "temperature": float(self.config["temperature"]),
            "seed": int(self.config["model_seed"]),
        }
        prompt_meta = write_gzip(
            self.paths.raw / f"{safe_name(case_id)}.prompt.txt.gz", prompt
        )
        first_chunk_at: float | None = None

        def on_chunk(event: dict[str, Any], elapsed: float) -> None:
            nonlocal first_chunk_at
            if first_chunk_at is None and (event.get("response") or event.get("thinking")):
                first_chunk_at = elapsed
                if first_chunk_callback is not None:
                    first_chunk_callback(elapsed)

        response, thinking, final, windows = self.client.generate_stream(
            {
                "model": self.config["model"],
                "prompt": prompt,
                "think": think,
                "keep_alive": keep_alive,
                "options": options,
            },
            safety_event=monitor.safety_event,
            on_chunk=on_chunk,
            wall_limit=wall_limit,
        )
        response_meta = write_gzip(
            self.paths.raw / f"{safe_name(case_id)}.response.txt.gz", response
        )
        thinking_meta = None
        if thinking:
            thinking_meta = write_gzip(
                self.paths.raw / f"{safe_name(case_id)}.thinking.txt.gz", thinking
            )
        prompt_count = int(final.get("prompt_eval_count", 0))
        eval_count = int(final.get("eval_count", 0))
        prompt_seconds = int(final.get("prompt_eval_duration", 0)) / 1e9
        eval_seconds = int(final.get("eval_duration", 0)) / 1e9
        return {
            "requested_num_ctx": num_ctx,
            "requested_num_predict": num_predict,
            "actual_prompt_tokens": prompt_count,
            "actual_output_tokens": eval_count,
            "load_seconds": int(final.get("load_duration", 0)) / 1e9,
            "prompt_eval_seconds": prompt_seconds,
            "eval_seconds": eval_seconds,
            "prefill_tokens_per_second": prompt_count / max(prompt_seconds, 1e-9),
            "decode_tokens_per_second": eval_count / max(eval_seconds, 1e-9),
            "time_to_first_chunk_seconds": first_chunk_at,
            "done_reason": final.get("done_reason"),
            "client_wall_seconds": final.get("client_wall_seconds"),
            "stream_chunk_count": final.get("stream_chunk_count"),
            "stream_windows": windows,
            "prompt_artifact": prompt_meta,
            "response_artifact": response_meta,
            "thinking_artifact": thinking_meta,
            "response_preview": response[:500],
            "response_text": response,
        }

    def unload(self) -> None:
        with contextlib.suppress(Exception):
            self.client.post(
                "/api/generate",
                {"model": self.config["model"], "keep_alive": 0},
                timeout=120,
            )
        time.sleep(2 if self.smoke else 5)

    def allocated_context(self) -> int | None:
        data = self.client.get("/api/ps", timeout=30)
        for model in data.get("models", []):
            if model.get("name") == self.config["model"] or model.get("model") == self.config["model"]:
                return int(model.get("context_length", 0))
        return None

    def run(self, phases: list[str]) -> None:
        for phase in phases:
            if self.stop_requested:
                raise Interrupted("stop requested")
            print(f"\n[{phase}]", flush=True)
            getattr(self, f"phase_{phase}")()
        self._save_state(run_status="complete", completed_at=utc_now())


    def recover_if_needed(self) -> None:
        if self.dry_run:
            return
        delay = 5 if self.smoke else int(self.config["recovery_wait_seconds"])
        print(f"  waiting {delay}s for recovery", flush=True)
        time.sleep(delay)
        try:
            self.client.get("/api/version", timeout=15)
        except Exception as exc:
            raise BenchmarkError(f"Ollama did not recover: {exc}") from exc

    def _record_skip(
        self,
        phase: str,
        case_id: str,
        parameters: dict[str, Any],
        reason: str,
    ) -> None:
        if case_id in self.completed:
            return
        append_jsonl(
            self.paths.results,
            {
                "event": "case_start",
                "timestamp": utc_now(),
                "phase": phase,
                "case_id": case_id,
                "parameters": parameters,
            },
        )
        append_jsonl(
            self.paths.results,
            {
                "event": "case_end",
                "timestamp": utc_now(),
                "phase": phase,
                "case_id": case_id,
                "status": "skipped",
                "reason": reason,
                **({"dry_run": True} if self.dry_run else {}),
            },
        )
        self.completed.add(case_id)
        self._save_state()
        print(f"  ↪ {case_id}: skipped — {reason}", flush=True)


def create_or_resume_run(
    config: dict[str, Any], run_id: str | None, resume: bool
) -> RunPaths:
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    if resume:
        if run_id:
            root = RUNS_DIR / run_id
        else:
            candidates = sorted(
                (path for path in RUNS_DIR.iterdir() if path.is_dir() and (path / "state.json").exists()),
                reverse=True,
            )
            if not candidates:
                raise BenchmarkError("--resume requested but no prior run exists")
            root = candidates[0]
        paths = RunPaths(root)
        if not paths.environment.exists():
            raise BenchmarkError(f"run {root.name} has no environment.json")
        environment = read_json(paths.environment)
        if environment.get("config_hash") != stable_hash(config):
            raise BenchmarkError(
                "configuration changed; start a new run or restore the original config"
            )
        client = OllamaClient(config["ollama_host"], int(config["ollama_port"]), 120)
        current_show = client.post("/api/show", {"model": config["model"]}, timeout=120)
        current_tags = client.get("/api/tags", timeout=30)
        original_digest = environment.get("model_digest")
        current_digest = next(
            (
                model.get("digest")
                for model in current_tags.get("models", [])
                if model.get("name") == config["model"]
                or model.get("model") == config["model"]
            ),
            current_show.get("digest"),
        )
        if original_digest and current_digest and original_digest != current_digest:
            raise BenchmarkError(
                f"model digest changed: run={original_digest}, current={current_digest}"
            )
        return paths

    root = RUNS_DIR / (run_id or local_run_id())
    if root.exists():
        raise BenchmarkError(f"run directory already exists: {root}")
    paths = RunPaths(root)
    paths.raw.mkdir(parents=True)
    paths.captures.mkdir(parents=True)
    client = OllamaClient(config["ollama_host"], int(config["ollama_port"]), 120)
    atomic_json(paths.environment, collect_environment(config, client))
    atomic_json(
        paths.state,
        {
            "schema_version": 1,
            "run_id": root.name,
            "run_status": "in_progress",
            "created_at": utc_now(),
            "config_hash": stable_hash(config),
            "completed_case_ids": [],
        },
    )
    return paths


def parse_phases(value: str) -> list[str]:
    if value == "all":
        return list(PHASES)
    phases = [item.strip() for item in value.split(",") if item.strip()]
    invalid = [item for item in phases if item not in PHASES]
    if invalid:
        raise argparse.ArgumentTypeError(f"unknown phases: {', '.join(invalid)}")
    return phases


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="run read-only environment checks")
    plan = sub.add_parser("plan", help="print the configured test matrix")
    plan.add_argument("--json", action="store_true")
    run = sub.add_parser("run", help="execute benchmark phases")
    run.add_argument("--phase", type=parse_phases, default=list(PHASES))
    run.add_argument("--run-id")
    run.add_argument("--resume", action="store_true")
    run.add_argument(
        "--retry-failed",
        action="store_true",
        help="on resume, retry failed cases while preserving other terminal cases",
    )
    run.add_argument("--dry-run", action="store_true")
    run.add_argument("--smoke", action="store_true")
    run.add_argument(
        "--capture-screen",
        action="store_true",
        help="capture the full display periodically; may include private content",
    )
    return parser


def print_plan(config: dict[str, Any], as_json: bool) -> None:
    plan = {
        "phases": list(PHASES),
        "allocation_candidates": config["allocation_candidates"],
        "input_candidates": config["input_candidates"],
        "depth_decode_targets": config.get("depth_decode_targets", []),
        "cache_targets": config.get("cache_targets", []),
        "aggregation_targets": config.get("aggregation_targets", []),
        "output_caps": config["output_caps"],
        "combined_fixed": config["combined_fixed"],
        "safety": {
            "critical_memory_grace_seconds": config["critical_memory_grace_seconds"],
            "minimum_free_disk_gib": config["minimum_free_disk_gib"],
            "minimum_free_disk_fraction": config["minimum_free_disk_fraction"],
        },
    }
    if as_json:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return
    for key, value in plan.items():
        print(f"{key}: {value}")


def main() -> int:
    args = build_parser().parse_args()
    config = read_json(args.config)
    if args.command == "doctor":
        return doctor(config)
    if args.command == "plan":
        print_plan(config, args.json)
        return 0
    try:
        paths = create_or_resume_run(config, args.run_id, args.resume)
        transcript_path = paths.root / "terminal.log"
        with transcript_path.open("a", encoding="utf-8") as transcript:
            transcript.write(f"\n[{utc_now()}] command: {' '.join(sys.argv)}\n")
            transcript.flush()
            with contextlib.redirect_stdout(TeeWriter(sys.stdout, transcript)), contextlib.redirect_stderr(
                TeeWriter(sys.stderr, transcript)
            ):
                runner = BenchmarkRunner(
                    config,
                    paths,
                    dry_run=args.dry_run,
                    smoke=args.smoke,
                    capture_screen=args.capture_screen,
                    retry_failed=args.retry_failed,
                )
                runner._save_state(
                    run_mode=(
                        "dry_run"
                        if args.dry_run
                        else "smoke"
                        if args.smoke
                        else "formal"
                    ),
                    run_status="in_progress",
                    completed_at=None,
                )
                print(f"Run: {paths.root}")
                runner.run(args.phase)
                print(f"\nComplete: {paths.root}")
        return 0
    except Interrupted as exc:
        print(f"\nInterrupted safely: {exc}", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"\nERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
