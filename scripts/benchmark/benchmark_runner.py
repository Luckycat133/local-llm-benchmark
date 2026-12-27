"""BenchmarkRunner implementation extracted from benchmark.py."""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any

try:
    from . import (
        benchmark_io,
        benchmark_memory,
        benchmark_phases_scaling,
        benchmark_phases_tasks,
        benchmark_prompts,
        benchmark_scoring,
        ollama_client,
    )
except ImportError:
    import benchmark_io, benchmark_memory, benchmark_phases_scaling, benchmark_phases_tasks, benchmark_prompts, benchmark_scoring, ollama_client

BenchmarkScalingPhasesMixin = benchmark_phases_scaling.BenchmarkScalingPhasesMixin
BenchmarkTaskPhasesMixin = benchmark_phases_tasks.BenchmarkTaskPhasesMixin
OllamaClient = ollama_client.OllamaClient
BenchmarkError = ollama_client.BenchmarkError
SafetyStop = ollama_client.SafetyStop
Interrupted = ollama_client.Interrupted
TeeWriter = ollama_client.TeeWriter
RunPaths = ollama_client.RunPaths
ResourceMonitor = ollama_client.ResourceMonitor

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "configs" / "benchmark.json"
CASES_PATH = ROOT / "configs" / "cases.jsonl"
RUNS_DIR = ROOT / "runs"
PHASES = ["smoke", "quality", "ctx_scaling", "long_output", "repo_patch", "soak"]

def _bm():
    return sys.modules.get("scripts.benchmark.benchmark") or sys.modules.get("benchmark")

def utc_now():
    m = _bm()
    return m.utc_now() if m and hasattr(m, "utc_now") else benchmark_io.utc_now()

def run_command(cmd, **kw):
    m = _bm()
    return m.run_command(cmd, **kw) if m and hasattr(m, "run_command") else benchmark_io.run_command(cmd, **kw)

def append_jsonl(path, row):
    m = _bm()
    return m.append_jsonl(path, row) if m and hasattr(m, "append_jsonl") else benchmark_io.append_jsonl(path, row)

def atomic_json(path, data):
    m = _bm()
    return m.atomic_json(path, data) if m and hasattr(m, "atomic_json") else benchmark_io.atomic_json(path, data)

def write_gzip(path, data):
    m = _bm()
    return m.write_gzip(path, data) if m and hasattr(m, "write_gzip") else benchmark_io.write_gzip(path, data)

def read_json(path):
    m = _bm()
    return m.read_json(path) if m and hasattr(m, "read_json") else benchmark_io.read_json(path)

def safe_name(s):
    return benchmark_io.safe_name(s)

def stable_hash(s):
    return benchmark_io.stable_hash(s)

def terminal_case_ids(results_path, *, retry_failed=False, include_planned=False):
    m = _bm()
    if m and hasattr(m, "terminal_case_ids"):
        return m.terminal_case_ids(results_path, retry_failed=retry_failed, include_planned=include_planned)
    return set()

def _recorded_attempts_all_planned(results_path, cases=None, *, cases_path=None):
    m = _bm()
    if m and hasattr(m, "_recorded_attempts_all_planned"):
        return m._recorded_attempts_all_planned(results_path, cases, cases_path=cases_path)
    return False

def parse_json_object(text): return benchmark_scoring.parse_json_object(text)
def score_aggregation(*a, **kw): return benchmark_scoring.score_aggregation(*a, **kw)
def score_retrieval(*a, **kw): return benchmark_scoring.score_retrieval(*a, **kw)
def output_integrity(*a, **kw): return benchmark_scoring.output_integrity(*a, **kw)
def score_quality(*a, **kw): return benchmark_scoring.score_quality(*a, **kw)
def score_repo_patch(*a, **kw): return benchmark_scoring.score_repo_patch(*a, **kw)
def summarize_resources(*a, **kw): return benchmark_scoring.summarize_resources(*a, **kw)
def round_up(*a, **kw): return benchmark_phases_scaling.round_up(*a, **kw)
def round_down(*a, **kw): return benchmark_phases_scaling.round_down(*a, **kw)
def phase_rows(*a, **kw): return benchmark_phases_scaling.phase_rows(*a, **kw)
def last_success(*a, **kw): return benchmark_phases_scaling.last_success(*a, **kw)
def find_case(*a, **kw): return benchmark_phases_scaling.find_case(*a, **kw)
def allocation_summary(*a, **kw): return benchmark_phases_scaling.allocation_summary(*a, **kw)
def context_summary(*a, **kw): return benchmark_phases_scaling.context_summary(*a, **kw)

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
