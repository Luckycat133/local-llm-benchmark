"""SuiteRunner extracted from yarn_context_eval.py."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import threading
import time
import traceback
from pathlib import Path
from typing import Any

try:
    import scripts.benchmark.yarn_context_eval as _parent
except ModuleNotFoundError:
    import yarn_context_eval as _parent

def __getattr__(name: str):
    return getattr(_parent, name)

Interrupted = _parent.Interrupted
LlamaClient = _parent.LlamaClient
MactopRecorder = _parent.MactopRecorder
RUNS_DIR = _parent.RUNS_DIR
ResourceSampler = _parent.ResourceSampler
SafetyStop = _parent.SafetyStop
SuiteError = _parent.SuiteError
append_jsonl = _parent.append_jsonl
atomic_json = _parent.atomic_json
build_server_command = _parent.build_server_command
preflight = _parent.preflight
prepare_prompt = _parent.prepare_prompt
profile_targets = _parent.profile_targets
read_json = _parent.read_json
score_composite = _parent.score_composite
stable_hash = _parent.stable_hash
stop_child = _parent.stop_child
terminal_case_ids = _parent.terminal_case_ids
utc_now = _parent.utc_now
wait_for_server = _parent.wait_for_server
write_gzip = _parent.write_gzip
write_report = _parent.write_report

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
