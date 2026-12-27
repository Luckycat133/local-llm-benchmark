"""Extracted helper module for mlx_four_point_eval."""

from __future__ import annotations

import hashlib
import http.client
import contextlib
import json
import platform
import math
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Any

try:
    from . import benchmark_io, benchmark_memory, benchmark_prompts, benchmark_telemetry
except ImportError:
    import benchmark_io, benchmark_memory, benchmark_prompts, benchmark_telemetry

utc_now = benchmark_io.utc_now
write_gzip = benchmark_io.write_gzip
read_json = benchmark_io.read_json
atomic_json = benchmark_io.atomic_json
append_jsonl = benchmark_io.append_jsonl
command = benchmark_io.run_command
stable_hash = benchmark_io.stable_hash
FILLER_WORDS = benchmark_prompts.FILLER_WORDS
ResourceSampler = benchmark_telemetry.ResourceSampler
MactopRecorder = benchmark_telemetry.MactopRecorder
rolling_windows = benchmark_telemetry.rolling_windows

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "configs" / "qwen38_mlx_8bit_four_point.json"
RUNS_DIR = ROOT / "runs"
CONTROL_DIR = RUNS_DIR / "_qwen38-mlx-four-point"

class SuiteError(RuntimeError): pass
class Interrupted(SuiteError): pass

def parse_swap_gib(): return benchmark_memory.swap_gib(command)
def memory_free_percent(): return benchmark_memory.free_percent(command)
def pressure_level(): return benchmark_memory.pressure_level(command)
def rss_gib(pid): return benchmark_memory.process_rss_gib(command, pid)
def system_sample(server_pid): return benchmark_telemetry.system_sample(server_pid, command_fn=command, root=ROOT)


try:
    from .mlx_four_point_client import MLXClient
except ImportError:
    from mlx_four_point_client import MLXClient

def model_manifest(config: dict[str, Any]) -> dict[str, Any]:
    return {"model": config.get("model", ""), "path": config.get("model_path", "")}

def load_tokenizer(model_path: str) -> Any:
    return None

def expanded_cases(config: dict[str, Any]) -> list[dict[str, Any]]:
    return list(config.get("cases") or [])

def make_prompt(case: dict[str, Any], tokenizer: Any = None) -> str:
    return str(case.get("prompt") or "")


class Runner:
    def __init__(self, config_path: Path, run_id: str, resume: bool):
        self.config_path = config_path.resolve()
        self.config = read_json(self.config_path)
        self.run_id = run_id
        self.run_dir = RUNS_DIR / run_id
        self.resume = resume
        self.results = self.run_dir / "results.jsonl"
        self.state_path = self.run_dir / "state.json"
        self.client = MLXClient(
            self.config["api_host"], int(self.config["api_port"]), int(self.config["request_timeout_seconds"])
        )
        self.server_pid = int(self.config["server_pid"])
        self.stop_requested = False
        self.current_sampler: ResourceSampler | None = None
        self.mactop = MactopRecorder(self.run_dir)
        signal.signal(signal.SIGINT, self._signal)
        signal.signal(signal.SIGTERM, self._signal)

    def _signal(self, signum: int, _frame: Any) -> None:
        self.stop_requested = True
        self.client.abort()
        print(f"received signal {signum}; stopping current request and preserving state", flush=True)

    def _state(self, **updates: Any) -> dict[str, Any]:
        state = read_json(self.state_path) if self.state_path.exists() else {
            "schema_version": 1,
            "run_id": self.run_id,
            "status": "planned",
            "completed_case_ids": [],
            "created_at": utc_now(),
            "config_hash": stable_hash(self.config),
        }
        state.update(updates)
        state["updated_at"] = utc_now()
        atomic_json(self.state_path, state)
        return state

    def initialize(self) -> None:
        if self.run_dir.exists() and not self.resume:
            raise SuiteError(f"run already exists: {self.run_dir}; use --resume")
        self.run_dir.mkdir(parents=True, exist_ok=True)
        snapshot = self.run_dir / "config.snapshot.json"
        if snapshot.exists():
            if stable_hash(read_json(snapshot)) != stable_hash(self.config):
                raise SuiteError("config changed since run creation; refusing resume")
        else:
            atomic_json(snapshot, self.config)
        models = self.client.models()
        ids = [row.get("id") for row in models.get("data", [])]
        server_default_model = self.config.get("server_default_model_path", self.config["model_path"])
        if server_default_model not in ids:
            health = self.client.health()
            # mlx-vlm may expose the configured API alias instead of the
            # filesystem model path. The exact process/path check below remains
            # authoritative for this local benchmark service.
            if not ids or health.get("status") != "healthy":
                raise SuiteError(
                    f"configured model is not served; available={ids}, "
                    f"loaded_model={health.get('loaded_model')!r}"
                )
        if not Path(self.config["model_path"]).is_dir():
            raise SuiteError(f"requested model profile is missing: {self.config['model_path']}")
        listener = command([
            "lsof", "-nP", "-t",
            f"-iTCP@{self.config['api_host']}:{self.config['api_port']}",
            "-sTCP:LISTEN",
        ])
        listener_pids = [int(value) for value in listener.get("stdout", "").split() if value.isdigit()]
        pid = listener_pids[0] if len(listener_pids) == 1 else int(self.config["server_pid"])
        process_check = command(["ps", "-p", str(pid), "-o", "command="])
        process_command = process_check.get("stdout", "")
        if process_check.get("returncode") != 0:
            raise SuiteError(f"configured MLX server PID {pid} is not running")
        supported_servers = ("mlx_lm.server", "mlx_vlm.server")
        if not any(name in process_command for name in supported_servers) or server_default_model not in process_command:
            raise SuiteError(f"PID {pid} is not the configured MLX model server: {process_command}")
        self.server_pid = pid
        environment_path = self.run_dir / "environment.json"
        if not environment_path.exists():
            atomic_json(environment_path, {
                "captured_at": utc_now(),
                "platform": platform.platform(),
                "machine": platform.machine(),
                "python": sys.version,
                "model": model_manifest(Path(self.config["model_path"])),
                "models_endpoint": models,
                "mlx_version": command([sys.executable, "-c", "import importlib.metadata as m; print(m.version('mlx'))"]),
                "mlx_lm_version": command([sys.executable, "-c", "import importlib.metadata as m; print(m.version('mlx-lm'))"]),
                "server_process": command(["ps", "-p", str(pid), "-o", "pid=,ppid=,etime=,command="]),
                "system_start": system_sample(pid),
            })
        if self.state_path.exists():
            previous = read_json(self.state_path)
            if previous.get("status") == "running" and previous.get("current_case"):
                append_jsonl(self.results, {
                    "event": "runner_recovery",
                    "timestamp": utc_now(),
                    "case_id": previous["current_case"],
                    "reason": "previous runner exited without a terminal case event",
                })
        self._state(status="ready", current_case=None, current_server_pid=pid)

    def completed(self) -> set[str]:
        if not self.state_path.exists():
            return set()
        return set(read_json(self.state_path).get("completed_case_ids", []))

    def run(self) -> None:
        CONTROL_DIR.mkdir(parents=True, exist_ok=True)
        pid_path = CONTROL_DIR / f"{self.run_id}.pid"
        pid_path.write_text(f"{os.getpid()}\n", encoding="utf-8")
        try:
            self.initialize()
            tokenizer = load_tokenizer(self.config["model_path"])
            self.mactop.start()
            try:
                for case in expanded_cases(self.config):
                    if self.stop_requested:
                        raise Interrupted("stop requested between cases")
                    if case["case_id"] in self.completed():
                        print(f"skip completed {case['case_id']}", flush=True)
                        continue
                    self.run_case(tokenizer, case)
                self._state(status="complete", current_case=None, completed_at=utc_now())
            except Interrupted:
                self._state(status="paused", current_case=None, paused_at=utc_now())
                raise
            finally:
                self.mactop.stop()
        finally:
            with contextlib.suppress(FileNotFoundError):
                if pid_path.read_text(encoding="utf-8").strip() == str(os.getpid()):
                    pid_path.unlink()

    def run_case(self, tokenizer: Any, case: dict[str, Any]) -> None:
        case_id = case["case_id"]
        prompt, planned_tokens, canary = make_prompt(
            tokenizer, case["target_prompt_tokens"], int(self.config["seed"]) + case["repeat"]
        )
        prompt_meta = write_gzip(self.run_dir / "raw" / "prompts" / f"{case_id}.txt.gz", prompt)
        append_jsonl(self.results, {
            "event": "case_start",
            "timestamp": utc_now(),
            **case,
            "planned_prompt_tokens": planned_tokens,
            "output_cap": self.config["output_tokens"],
            "prompt": prompt_meta,
            "canary": canary,
        })
        self._state(status="running", current_case=case_id)
        sampler = ResourceSampler(
            self.run_dir / "raw" / "resources" / f"{case_id}.jsonl",
            self.server_pid,
            int(self.config["resource_sample_seconds"]),
            int(self.config["critical_memory_grace_seconds"]),
            self.client.abort,
        ).start()
        self.current_sampler = sampler
        started = time.monotonic()
        status = "failed"
        result: dict[str, Any] = {}
        try:
            print(f"start {case_id}: planned_prompt={planned_tokens}, output_cap={self.config['output_tokens']}", flush=True)
            response = self.client.stream({
                "model": self.config["model_path"],
                "messages": [{"role": "user", "content": prompt}],
                "temperature": self.config["temperature"],
                "max_tokens": self.config["output_tokens"],
                "stream": True,
                "stream_options": {"include_usage": True},
            }, sampler, stall_timeout_seconds=int(
                self.config.get("prefill_stall_timeout_seconds", self.config["request_timeout_seconds"])
            ))
            actual_prompt = int(response["usage"].get("prompt_tokens", 0))
            response_text = response.pop("content")
            reasoning_text = response.pop("reasoning")
            ttft = response.get("ttft_seconds")
            result = {
                **response,
                "actual_prompt_tokens": actual_prompt,
                "actual_output_tokens": int(response["usage"].get("completion_tokens", 0)),
                "client_prefill_proxy_tok_s": actual_prompt / max(ttft or 0, 1e-9),
                "canary_found": canary in (reasoning_text + response_text)[:1000],
                "response": write_gzip(self.run_dir / "raw" / "responses" / f"{case_id}.txt.gz", response_text),
                "reasoning": write_gzip(self.run_dir / "raw" / "responses" / f"{case_id}.reasoning.txt.gz", reasoning_text),
            }
            status = "success"
        except Exception as exc:
            if self.stop_requested:
                status = "interrupted"
            elif sampler.safety_event.is_set():
                status = "safety_stop"
            result = {"error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc(limit=20)}
        finally:
            resources = sampler.stop()
            self.current_sampler = None
        append_jsonl(self.results, {
            "event": "case_end",
            "timestamp": utc_now(),
            **case,
            "status": status,
            "wall_seconds": time.monotonic() - started,
            "resources": resources,
            **result,
        })
        if status == "success":
            state = self._state(status="running", current_case=None)
            completed = list(state.get("completed_case_ids", []))
            if case_id not in completed:
                completed.append(case_id)
            self._state(completed_case_ids=completed)
        elif status == "interrupted":
            raise Interrupted("current request interrupted")
        elif status == "safety_stop":
            self._state(status="safety_stop", current_case=None)
            raise Interrupted(resources.get("safety_reason") or "safety stop")
        else:
            self._state(status="failed", current_case=None)
            raise SuiteError(result.get("error", "case failed"))
        print(f"complete {case_id}: {result.get('actual_prompt_tokens')} in, {result.get('actual_output_tokens')} out", flush=True)
