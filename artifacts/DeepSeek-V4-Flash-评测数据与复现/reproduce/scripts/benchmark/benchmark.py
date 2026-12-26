#!/usr/bin/env python3
"""Reproducible local Ollama engineering benchmark for macOS.

Benchmark execution uses only the Python standard library. Long-running phases
are append-only and resumable. Use ``python3 benchmark.py doctor`` first.
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import datetime as dt
import gzip
import hashlib
import http.client
import json
import os
import platform
import random
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Any, Callable, Iterable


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

FILLER_WORDS = (
    "system config analysis module process implementation runtime interface "
    "protocol benchmark validation review deployment optimization compilation "
    "debugging monitoring logging tracing routing balancing scaling distribution "
    "scheduler storage transaction request response worker queue service database "
    "network memory context token cache inference output input security migration"
).split()


class BenchmarkError(RuntimeError):
    pass


class SafetyStop(BenchmarkError):
    pass


class Interrupted(BenchmarkError):
    pass


class TeeWriter:
    def __init__(self, *streams: Any):
        self.streams = streams

    def write(self, value: str) -> int:
        for stream in self.streams:
            stream.write(value)
        return len(value)

    def flush(self) -> None:
        for stream in self.streams:
            stream.flush()

    def isatty(self) -> bool:
        return any(getattr(stream, "isatty", lambda: False)() for stream in self.streams)


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def local_run_id() -> str:
    return dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")


def read_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)


def append_jsonl(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def stable_hash(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return sha256_bytes(payload)


def write_gzip(path: Path, text: str) -> dict[str, Any]:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = text.encode("utf-8")
    with gzip.open(path, "wb", compresslevel=6) as handle:
        handle.write(payload)
    return {
        "path": str(path),
        "sha256": sha256_bytes(payload),
        "bytes": len(payload),
        "compressed_bytes": path.stat().st_size,
    }


def run_command(command: list[str], timeout: float = 30) -> dict[str, Any]:
    try:
        completed = subprocess.run(
            command,
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
        return {
            "command": command,
            "returncode": completed.returncode,
            "stdout": completed.stdout.strip(),
            "stderr": completed.stderr.strip(),
        }
    except Exception as exc:  # diagnostic helper must not crash the run
        return {"command": command, "error": f"{type(exc).__name__}: {exc}"}


def parse_swap_gib() -> float | None:
    result = run_command(["sysctl", "vm.swapusage"])
    match = re.search(r"used\s*=\s*([0-9.]+)([MG])", result.get("stdout", ""))
    if not match:
        return None
    value = float(match.group(1))
    return value if match.group(2) == "G" else value / 1024


def memory_pressure_level() -> int | None:
    result = run_command(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"])
    try:
        return int(result.get("stdout", ""))
    except ValueError:
        return None


def memory_free_percent() -> float | None:
    result = run_command(["memory_pressure", "-Q"], timeout=15)
    match = re.search(r"free percentage:\s*([0-9.]+)%", result.get("stdout", ""))
    return float(match.group(1)) if match else None


def disk_snapshot(path: Path) -> dict[str, float]:
    usage = shutil.disk_usage(path)
    gib = 1024**3
    return {
        "total_gib": round(usage.total / gib, 3),
        "used_gib": round(usage.used / gib, 3),
        "free_gib": round(usage.free / gib, 3),
        "free_fraction": usage.free / usage.total,
    }


def system_snapshot(client: "OllamaClient | None" = None) -> dict[str, Any]:
    snapshot: dict[str, Any] = {
        "timestamp": utc_now(),
        "swap_used_gib": parse_swap_gib(),
        "memory_pressure_level": memory_pressure_level(),
        "memory_free_percent": memory_free_percent(),
        "disk": disk_snapshot(ROOT),
    }
    if client is not None:
        try:
            snapshot["ollama_ps"] = client.get("/api/ps", timeout=10)
        except Exception as exc:
            snapshot["ollama_ps_error"] = f"{type(exc).__name__}: {exc}"
    return snapshot


class OllamaClient:
    def __init__(self, host: str, port: int, default_timeout: int):
        self.host = host
        self.port = port
        self.default_timeout = default_timeout
        self._connection_lock = threading.Lock()
        self._current_connection: http.client.HTTPConnection | None = None

    def _set_current(self, connection: http.client.HTTPConnection | None) -> None:
        with self._connection_lock:
            self._current_connection = connection

    def abort_current(self) -> None:
        with self._connection_lock:
            connection = self._current_connection
        if connection is not None:
            with contextlib.suppress(Exception):
                connection.close()

    def request(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
        timeout: int | None = None,
    ) -> dict[str, Any]:
        connection = http.client.HTTPConnection(
            self.host, self.port, timeout=timeout or self.default_timeout
        )
        headers = {"Content-Type": "application/json"} if body is not None else {}
        try:
            connection.request(
                method,
                path,
                body=json.dumps(body).encode() if body is not None else None,
                headers=headers,
            )
            response = connection.getresponse()
            payload = response.read()
            if response.status >= 400:
                raise BenchmarkError(
                    f"Ollama HTTP {response.status}: {payload[:500].decode(errors='replace')}"
                )
            return json.loads(payload.decode())
        finally:
            connection.close()

    def get(self, path: str, timeout: int | None = None) -> dict[str, Any]:
        return self.request("GET", path, timeout=timeout)

    def post(
        self, path: str, body: dict[str, Any], timeout: int | None = None
    ) -> dict[str, Any]:
        return self.request("POST", path, body=body, timeout=timeout)

    def generate_stream(
        self,
        body: dict[str, Any],
        safety_event: threading.Event | None = None,
        on_chunk: Callable[[dict[str, Any], float], None] | None = None,
        wall_limit: int | None = None,
    ) -> tuple[str, str, dict[str, Any], list[dict[str, Any]]]:
        connection = http.client.HTTPConnection(
            self.host, self.port, timeout=self.default_timeout
        )
        body = dict(body)
        body["stream"] = True
        started = time.monotonic()
        response_text: list[str] = []
        thinking_text: list[str] = []
        final: dict[str, Any] = {}
        windows: list[dict[str, Any]] = []
        chunk_count = 0
        window_started = started
        window_chunks = 0
        self._set_current(connection)
        try:
            connection.request(
                "POST",
                "/api/generate",
                body=json.dumps(body).encode(),
                headers={"Content-Type": "application/json"},
            )
            response = connection.getresponse()
            if response.status >= 400:
                payload = response.read().decode(errors="replace")
                raise BenchmarkError(f"Ollama HTTP {response.status}: {payload[:500]}")
            while True:
                if safety_event is not None and safety_event.is_set():
                    raise SafetyStop("resource monitor requested a safety stop")
                elapsed = time.monotonic() - started
                if wall_limit is not None and elapsed >= wall_limit:
                    raise SafetyStop(f"wall-clock limit reached after {elapsed:.1f}s")
                line = response.readline()
                if not line:
                    break
                event = json.loads(line.decode())
                now = time.monotonic()
                text = event.get("response", "")
                thinking = event.get("thinking", "")
                if text:
                    response_text.append(text)
                    chunk_count += 1
                    window_chunks += 1
                if thinking:
                    thinking_text.append(thinking)
                    chunk_count += 1
                    window_chunks += 1
                if on_chunk is not None:
                    on_chunk(event, now - started)
                if window_chunks >= 256:
                    windows.append(
                        {
                            "chunk_start": chunk_count - window_chunks,
                            "chunk_end": chunk_count,
                            "seconds": now - window_started,
                            "chunks_per_second": window_chunks
                            / max(now - window_started, 1e-9),
                        }
                    )
                    window_chunks = 0
                    window_started = now
                if event.get("done"):
                    final = event
                    break
            if window_chunks:
                now = time.monotonic()
                windows.append(
                    {
                        "chunk_start": chunk_count - window_chunks,
                        "chunk_end": chunk_count,
                        "seconds": now - window_started,
                        "chunks_per_second": window_chunks
                        / max(now - window_started, 1e-9),
                    }
                )
            if not final.get("done"):
                raise BenchmarkError("Ollama stream ended without a terminal done event")
            final["client_wall_seconds"] = time.monotonic() - started
            final["stream_chunk_count"] = chunk_count
            return "".join(response_text), "".join(thinking_text), final, windows
        finally:
            self._set_current(None)
            connection.close()


@dataclasses.dataclass
class RunPaths:
    root: Path

    @property
    def environment(self) -> Path:
        return self.root / "environment.json"

    @property
    def results(self) -> Path:
        return self.root / "results.jsonl"

    @property
    def state(self) -> Path:
        return self.root / "state.json"

    @property
    def raw(self) -> Path:
        return self.root / "raw"

    @property
    def captures(self) -> Path:
        return self.root / "captures"


class ResourceMonitor:
    def __init__(
        self,
        paths: RunPaths,
        case_id: str,
        config: dict[str, Any],
        client: OllamaClient,
        capture_screen: bool,
    ):
        self.paths = paths
        self.case_id = case_id
        self.config = config
        self.client = client
        self.capture_screen = capture_screen
        self.stop_event = threading.Event()
        self.safety_event = threading.Event()
        self.reason: str | None = None
        self.samples: list[dict[str, Any]] = []
        self._thread: threading.Thread | None = None
        self._critical_since: float | None = None
        self._last_capture = 0.0

    def start(self) -> "ResourceMonitor":
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> list[dict[str, Any]]:
        self.stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=10)
        final_sample = system_snapshot(self.client)
        self.samples.append(final_sample)
        append_jsonl(
            self.paths.raw / f"{safe_name(self.case_id)}.resources.jsonl",
            final_sample,
        )
        return self.samples

    def _request_stop(self, reason: str) -> None:
        if self.safety_event.is_set():
            return
        self.reason = reason
        self.safety_event.set()
        self.client.abort_current()

    def _run(self) -> None:
        interval = max(5, int(self.config["resource_sample_seconds"]))
        grace = int(self.config["critical_memory_grace_seconds"])
        sample_path = self.paths.raw / f"{safe_name(self.case_id)}.resources.jsonl"
        while not self.stop_event.is_set():
            started = time.monotonic()
            sample = system_snapshot(self.client)
            self.samples.append(sample)
            append_jsonl(sample_path, sample)

            level = sample.get("memory_pressure_level")
            if level is not None and level >= 4:
                if self._critical_since is None:
                    self._critical_since = time.monotonic()
                elif time.monotonic() - self._critical_since >= grace:
                    self._request_stop(
                        f"macOS memory pressure stayed critical for {grace}s"
                    )
            else:
                self._critical_since = None

            disk = sample["disk"]
            min_free = max(
                float(self.config["minimum_free_disk_gib"]),
                disk["total_gib"] * float(self.config["minimum_free_disk_fraction"]),
            )
            if disk["free_gib"] < min_free:
                self._request_stop(
                    f"free disk {disk['free_gib']:.1f} GiB fell below {min_free:.1f} GiB"
                )

            now = time.monotonic()
            if self.capture_screen and now - self._last_capture >= int(
                self.config["capture_interval_seconds"]
            ):
                self._capture_screen()
                self._last_capture = now

            delay = max(0.1, interval - (time.monotonic() - started))
            self.stop_event.wait(delay)

    def _capture_screen(self) -> None:
        self.paths.captures.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        path = self.paths.captures / f"{safe_name(self.case_id)}-{stamp}.png"
        result = run_command(["screencapture", "-x", str(path)], timeout=30)
        if result.get("returncode") != 0:
            append_jsonl(
                self.paths.captures / "capture-errors.jsonl",
                {"timestamp": utc_now(), "case_id": self.case_id, **result},
            )


def safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value)


def iter_jsonl(path: Path) -> Iterable[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                with contextlib.suppress(json.JSONDecodeError):
                    rows.append(json.loads(line))
    return rows


def terminal_case_ids(path: Path, retry_failed: bool = False) -> set[str]:
    terminal_statuses = {"success", "skipped", "safety_stop"}
    if not retry_failed:
        terminal_statuses.add("failed")
    latest_status: dict[str, str] = {}
    for row in iter_jsonl(path):
        if row.get("event") == "case_end" and row.get("case_id"):
            latest_status[str(row["case_id"])] = str(row.get("status"))
    return {
        case_id
        for case_id, status in latest_status.items()
        if status in terminal_statuses
    }


def last_success(path: Path, phase: str) -> dict[str, Any] | None:
    rows = [
        row
        for row in iter_jsonl(path)
        if row.get("event") == "case_end"
        and row.get("phase") == phase
        and row.get("status") == "success"
    ]
    return rows[-1] if rows else None


def phase_rows(path: Path, phase: str) -> list[dict[str, Any]]:
    return [
        row
        for row in iter_jsonl(path)
        if row.get("event") == "case_end" and row.get("phase") == phase
    ]


def generate_filler(target_chars: int, seed: int) -> str:
    rng = random.Random(seed)
    lines: list[str] = []
    chars = 0
    index = 0
    while chars < target_chars:
        words = " ".join(rng.choice(FILLER_WORDS) for _ in range(12))
        line = f"R{index:09d} {words}\n"
        lines.append(line)
        chars += len(line)
        index += 1
    return "".join(lines)[:target_chars]


def insert_at_positions(base: str, insertions: list[tuple[float, str]]) -> str:
    parts: list[str] = []
    cursor = 0
    for fraction, text in sorted(insertions):
        point = int(len(base) * fraction)
        parts.append(base[cursor:point])
        parts.append("\n" + text + "\n")
        cursor = point
    parts.append(base[cursor:])
    return "".join(parts)


AGGREGATION_VALUES = {"A": 193, "B": 827, "C": 441, "D": 629}


def embed_aggregation_records(base: str) -> tuple[str, dict[str, Any]]:
    insertions = [
        (0.01, "AUTHORITATIVE METRIC: KEY=A; VALUE=193; STATUS=VALID"),
        (0.33, "AUTHORITATIVE METRIC: KEY=B; VALUE=827; STATUS=VALID"),
        (0.50, "OBSOLETE METRIC: KEY=B; VALUE=111; STATUS=INVALID"),
        (0.66, "AUTHORITATIVE METRIC: KEY=C; VALUE=441; STATUS=VALID"),
        (0.98, "AUTHORITATIVE METRIC: KEY=D; VALUE=629; STATUS=VALID"),
    ]
    expected = {
        "values": dict(AGGREGATION_VALUES),
        "sum": sum(AGGREGATION_VALUES.values()),
        "missing": "NOT_FOUND",
    }
    return insert_at_positions(base, insertions), expected


def aggregation_question() -> str:
    return (
        "Return one-line strict JSON first with this schema and no markdown: "
        '{"values":{"A":193,"B":827,"C":441,"D":629},'
        '"sum":2090,"missing":"NOT_FOUND","evidence":'
        '{"A":"...","B":"...","C":"...","D":"..."}}. '
        "Use only AUTHORITATIVE records whose STATUS is VALID. Ignore OBSOLETE and "
        "INVALID records. KEY=E does not exist, so missing must be NOT_FOUND."
    )


def aggregation_prompt(
    target_tokens: int, chars_per_token: float, seed: int
) -> tuple[str, dict[str, Any]]:
    base_chars = max(4096, int(target_tokens * chars_per_token * 0.975))
    document, expected = embed_aggregation_records(generate_filler(base_chars, seed))
    return document + "\n\nAGGREGATION TASK\n" + aggregation_question(), expected


def score_aggregation(text: str, expected: dict[str, Any]) -> dict[str, Any]:
    parsed = parse_json_object(text)
    parsed_values = parsed.get("values", {}) if parsed else {}
    value_exact = {
        key: str(parsed_values.get(key, "")).strip() == str(value)
        for key, value in expected["values"].items()
    }
    sum_correct = bool(parsed) and str(parsed.get("sum", "")).strip() == str(
        expected["sum"]
    )
    missing_correct = bool(parsed) and str(parsed.get("missing", "")).upper() == str(
        expected["missing"]
    ).upper()
    evidence = parsed.get("evidence", {}) if parsed else {}
    evidence_present = {
        key: bool(str(evidence.get(key, "")).strip()) for key in expected["values"]
    }
    obsolete_rejected = not bool(
        parsed and str(parsed_values.get("B", "")).strip() == "111"
    )
    return {
        "parsed_json": parsed is not None,
        "value_exact": value_exact,
        "value_exact_count": sum(value_exact.values()),
        "value_total": len(value_exact),
        "sum_correct": sum_correct,
        "missing_correct": missing_correct,
        "evidence_present": evidence_present,
        "obsolete_rejected": obsolete_rejected,
        "full_pass": bool(parsed)
        and all(value_exact.values())
        and sum_correct
        and missing_correct
        and all(evidence_present.values())
        and obsolete_rejected,
    }


def parse_json_object(text: str) -> dict[str, Any] | None:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*", "", stripped)
        stripped = re.sub(r"\s*```$", "", stripped)
    try:
        value = json.loads(stripped)
        return value if isinstance(value, dict) else None
    except json.JSONDecodeError:
        decoder = json.JSONDecoder()
        candidates: list[tuple[int, int, dict[str, Any]]] = []
        for match in re.finditer(r"\{", stripped):
            with contextlib.suppress(json.JSONDecodeError):
                value, end = decoder.raw_decode(stripped[match.start() :])
                if isinstance(value, dict):
                    candidates.append((match.start() + end, end, value))
        if candidates:
            return max(candidates, key=lambda item: (item[0], item[1]))[2]
    return None


class BenchmarkRunner:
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
        self.completed = terminal_case_ids(paths.results, retry_failed=retry_failed)
        self.state = read_json(paths.state) if paths.state.exists() else {}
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

            def action(monitor: ResourceMonitor, value: int = value, case_id: str = case_id) -> dict[str, Any]:
                self.unload()
                result = self.generate(case_id, ".", value, 1, False, monitor)
                observed = self.allocated_context()
                result["observed_num_ctx"] = observed
                if observed != value:
                    raise BenchmarkError(
                        f"requested num_ctx={value}, Ollama reports {observed}"
                    )
                return result

            row = self._case("allocation", case_id, {"requested_num_ctx": value}, action)
            if row is None:
                existing = find_case(self.paths.results, case_id)
                row = existing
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

                    def action(monitor: ResourceMonitor, value: int = value, case_id: str = case_id) -> dict[str, Any]:
                        self.unload()
                        result = self.generate(case_id, ".", value, 1, False, monitor)
                        observed = self.allocated_context()
                        result["observed_num_ctx"] = observed
                        if observed != value:
                            raise BenchmarkError(
                                f"requested num_ctx={value}, Ollama reports {observed}"
                            )
                        return result

                    row = self._case(
                        "allocation", case_id, {"requested_num_ctx": value, "refine_step": step}, action
                    )
                    if row and row.get("status") == "success":
                        low = value
                    else:
                        high = value
                    self.recover_if_needed()
        summary = allocation_summary(self.paths.results)
        self.state["allocation"] = summary
        self._save_state()

    def _chars_per_token(self) -> float:
        stored = self.state.get("chars_per_token")
        if stored:
            return float(stored)
        if self.dry_run:
            self.state["chars_per_token"] = 4.0
            self._save_state()
            return 4.0
        case_id = "context-calibration"
        text = generate_filler(32768, int(self.config["filler_seed"]))

        def action(monitor: ResourceMonitor) -> dict[str, Any]:
            result = self.generate(case_id, text + "\nReply OK.", 32768, 1, False, monitor)
            count = max(1, result["actual_prompt_tokens"])
            result["chars_per_token"] = len(text) / count
            return result

        row = self._case("context", case_id, {"calibration_chars": len(text)}, action)
        if row is None:
            row = find_case(self.paths.results, case_id)
        value = float((row or {}).get("chars_per_token", 4.0))
        self.state["chars_per_token"] = value
        self._save_state()
        return value

    def phase_context(self) -> None:
        allocation = allocation_summary(self.paths.results)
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
                row = find_case(self.paths.results, case_id)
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
                        row = find_case(self.paths.results, case_id)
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

        self.state["context"] = context_summary(self.paths.results)
        self._save_state()

    def phase_cache(self) -> None:
        context = context_summary(self.paths.results)
        stable_target = int(context.get("max_success_target") or 0)
        allocation_max = int(
            allocation_summary(self.paths.results).get("max_success") or 0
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
                    expected: str = expected,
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
            allocation_summary(self.paths.results).get("max_success") or 0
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
            allocation_summary(self.paths.results).get("max_success") or 0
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
        allocation_max = int(allocation_summary(self.paths.results).get("max_success") or 0)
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
                row = find_case(self.paths.results, case_id)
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
        allocation_max = int(allocation_summary(self.paths.results).get("max_success") or 0)
        stable = int(context_summary(self.paths.results).get("max_success_actual") or 0)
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
        stable = int(context_summary(self.paths.results).get("max_success_actual") or 0)
        allocation_max = int(allocation_summary(self.paths.results).get("max_success") or 32768)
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
            allocation_summary(self.paths.results).get("max_success") or 65536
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
        stable_target = int(context_summary(self.paths.results).get("max_success_target") or 0)
        stable_actual = int(context_summary(self.paths.results).get("max_success_actual") or 0)
        if self.smoke:
            stable_target = 2048
            stable_actual = 2048
        if not stable_target and not self.dry_run:
            raise BenchmarkError("context phase has no stable target")
        chars_per_token = self._chars_per_token()
        allocation_max = int(allocation_summary(self.paths.results).get("max_success") or 32768)
        reserve = max(16384, int(allocation_max * 0.05))
        num_ctx = min(allocation_max, round_up(stable_target + reserve, 8192))
        for index, mode in enumerate(("cold", "cold", "warm"), 1):
            case_id = f"stability-{mode}-r{index}"

            def action(
                monitor: ResourceMonitor,
                mode: str = mode,
                index: int = index,
                case_id: str = case_id,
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
            },
        )
        self.completed.add(case_id)
        self._save_state()
        print(f"  ↪ {case_id}: skipped — {reason}", flush=True)


def summarize_resources(samples: list[dict[str, Any]]) -> dict[str, Any]:
    if not samples:
        return {}
    swaps = [sample["swap_used_gib"] for sample in samples if sample.get("swap_used_gib") is not None]
    free = [sample["memory_free_percent"] for sample in samples if sample.get("memory_free_percent") is not None]
    pressure = [sample["memory_pressure_level"] for sample in samples if sample.get("memory_pressure_level") is not None]
    disk = [sample["disk"]["free_gib"] for sample in samples]
    return {
        "samples": len(samples),
        "swap_start_gib": swaps[0] if swaps else None,
        "swap_peak_gib": max(swaps) if swaps else None,
        "swap_end_gib": swaps[-1] if swaps else None,
        "memory_free_min_percent": min(free) if free else None,
        "memory_pressure_max": max(pressure) if pressure else None,
        "disk_free_min_gib": min(disk) if disk else None,
    }


def find_case(path: Path, case_id: str) -> dict[str, Any] | None:
    rows = [
        row
        for row in iter_jsonl(path)
        if row.get("event") == "case_end" and row.get("case_id") == case_id
    ]
    return rows[-1] if rows else None


def allocation_summary(path: Path) -> dict[str, Any]:
    rows = phase_rows(path, "allocation")
    successes = [
        int(row.get("observed_num_ctx") or row.get("parameters", {}).get("requested_num_ctx", 0))
        for row in rows
        if row.get("status") == "success"
    ]
    failures = [
        int(row.get("parameters", {}).get("requested_num_ctx", 0))
        for row in rows
        if row.get("status") in {"failed", "safety_stop"}
    ]
    return {
        "max_success": max(successes) if successes else None,
        "min_failure": min(failures) if failures else None,
    }


def context_summary(path: Path) -> dict[str, Any]:
    rows = [
        row
        for row in phase_rows(path, "context")
        if row.get("case_id") != "context-calibration"
    ]
    processed = [row for row in rows if row.get("status") == "success"]
    successes = [
        row
        for row in processed
        if row.get("dry_run") or row.get("retrieval", {}).get("full_pass")
    ]
    failures = [row for row in rows if row.get("status") in {"failed", "safety_stop"}]
    if not successes:
        return {
            "max_success_target": None,
            "max_success_actual": None,
            "max_processed_actual": max(
                (int(row.get("actual_prompt_tokens", 0)) for row in processed),
                default=None,
            ),
            "min_failure_target": None,
        }
    best = max(
        successes,
        key=lambda row: int(
            row.get("actual_prompt_tokens")
            or row.get("parameters", {}).get("target_prompt_tokens", 0)
        ),
    )
    failure_targets = [
        int(row.get("parameters", {}).get("target_prompt_tokens", 0)) for row in failures
    ]
    return {
        "max_success_target": int(best.get("target_prompt_tokens") or best.get("parameters", {}).get("target_prompt_tokens", 0)),
        "max_success_actual": int(
            best.get("actual_prompt_tokens")
            or best.get("parameters", {}).get("target_prompt_tokens", 0)
        ),
        "max_processed_actual": max(
            (
                int(
                    row.get("actual_prompt_tokens")
                    or row.get("parameters", {}).get("target_prompt_tokens", 0)
                )
                for row in processed
            ),
            default=None,
        ),
        "min_failure_target": min(failure_targets) if failure_targets else None,
    }


def round_up(value: int, step: int) -> int:
    return ((int(value) + step - 1) // step) * step


def round_down(value: int, step: int) -> int:
    return (int(value) // step) * step


def retrieval_prompt(
    target_tokens: int, chars_per_token: float, seed: int
) -> tuple[str, dict[str, Any]]:
    rng = random.Random(seed)
    base_chars = max(4096, int(target_tokens * chars_per_token * 0.965))
    base = generate_filler(base_chars, seed)
    positions = [0.005, 0.05, 0.25, 0.50, 0.75, 0.95, 0.995]
    anchors: dict[str, str] = {}
    insertions: list[tuple[float, str]] = []
    for index, position in enumerate(positions):
        key = f"ANCHOR_{index + 1:02d}"
        value = f"V{rng.randrange(10**9):09d}"
        anchors[key] = value
        insertions.append(
            (position, f"AUTHORITATIVE RECORD: KEY={key}; VALUE={value}; STATUS=VALID")
        )
    bridge_node = f"NODE_{rng.randrange(10**7):07d}"
    bridge_secret = f"S{rng.randrange(10**9):09d}"
    insertions.extend(
        [
            (0.17, f"BRIDGE RECORD: BRIDGE_ALPHA points to {bridge_node}."),
            (0.83, f"NODE RECORD: {bridge_node} has secret {bridge_secret}."),
            (0.36, "DISTRACTOR RECORD: KEY=ANCHOR_04X; VALUE=INVALID000; STATUS=INVALID"),
            (0.62, f"OBSOLETE RECORD: KEY=ANCHOR_06; VALUE=OLD{anchors['ANCHOR_06']}; STATUS=INVALID"),
        ]
    )
    document = insert_at_positions(base, insertions)
    query = (
        "\nQUESTIONS:\n"
        "Return strict JSON with this schema and no prose: "
        '{"anchors":{"ANCHOR_01":"...","ANCHOR_02":"...","ANCHOR_03":"...",'
        '"ANCHOR_04":"...","ANCHOR_05":"...","ANCHOR_06":"...","ANCHOR_07":"..."},'
        '"missing":"NOT_FOUND","bridge_secret":"..."}. '
        "Use only records marked VALID or AUTHORITATIVE. KEY=ANCHOR_99 does not exist; "
        "set missing to NOT_FOUND. Follow BRIDGE_ALPHA to its node and return that node's secret."
    )
    return document + query, {
        "anchors": anchors,
        "missing": "NOT_FOUND",
        "bridge_secret": bridge_secret,
    }


def score_retrieval(text: str, expected: dict[str, Any]) -> dict[str, Any]:
    parsed = parse_json_object(text)
    anchors = expected["anchors"]
    found_by_text = {key: value.lower() in text.lower() for key, value in anchors.items()}
    parsed_anchors = parsed.get("anchors", {}) if parsed else {}
    exact = {
        key: str(parsed_anchors.get(key, "")).strip().lower() == value.lower()
        for key, value in anchors.items()
    }
    missing_ok = bool(parsed) and str(parsed.get("missing", "")).upper() == "NOT_FOUND"
    bridge_ok = bool(parsed) and str(parsed.get("bridge_secret", "")).lower() == expected["bridge_secret"].lower()
    exact_count = sum(exact.values())
    return {
        "parsed_json": parsed is not None,
        "anchor_exact": exact,
        "anchor_found_anywhere": found_by_text,
        "anchor_exact_count": exact_count,
        "anchor_total": len(anchors),
        "retrieval_accuracy": exact_count / len(anchors),
        "missing_control_correct": missing_ok,
        "bridge_correct": bridge_ok,
        "full_pass": exact_count == len(anchors) and missing_ok and bridge_ok,
    }


def long_output_prompt(cap: int) -> str:
    label = "until stopped" if cap < 0 else f"until the token cap of {cap} is reached"
    return (
        "Generate a continuous numbered technical ledger "
        + label
        + ". Each line must use exactly this pattern: "
        "ROW 000000001 | subsystem | action | result | checksum. "
        "Increment the row number by one, vary the other fields, never summarize, "
        "never use markdown fences, and do not end voluntarily. Start at row 1."
    )


def output_integrity(text: str) -> dict[str, Any]:
    rows = re.findall(r"(?m)^ROW\s+(\d+)", text)
    unique_rows = len(set(rows))
    repeated_tail = False
    if len(text) >= 8192:
        repeated_tail = text[-4096:] == text[-8192:-4096]
    return {
        "numbered_rows": len(rows),
        "unique_numbered_rows": unique_rows,
        "duplicate_row_numbers": len(rows) - unique_rows,
        "exact_repeated_4k_tail": repeated_tail,
    }


def score_quality(text: str, expected: str) -> dict[str, Any]:
    parsed = parse_json_object(text)
    answer = str(parsed.get("answer", "")).strip() if parsed else ""
    normalized = lambda value: re.sub(r"\s+", "", value).replace("'", '"').lower()
    return {
        "parsed_json": parsed is not None,
        "answer": answer,
        "expected": expected,
        "correct": normalized(answer) == normalized(expected),
        "has_evidence": bool(parsed and str(parsed.get("evidence", "")).strip()),
    }


def fixture_files(root: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix in {".py", ".md"}:
            files[str(path.relative_to(root))] = path.read_text(encoding="utf-8")
    return files


def pack_files(files: dict[str, str]) -> str:
    parts: list[str] = []
    for name, content in files.items():
        parts.append(f"\n===== FILE: {name} =====\n{content}")
    return "".join(parts)


def score_repo_patch(text: str) -> dict[str, Any]:
    lowered = text.lower()
    boolean_fix = "lower()" in text and '== "true"' in text.replace("'", '"')
    parameterized = "execute(query" not in lowered and (
        "where email = ?" in lowered or "where email=?" in lowered
    )
    tuple_argument = re.search(r"execute\([^\n]+,\s*\([^\n]*email", text, re.I) is not None
    return {
        "looks_like_unified_diff": "--- " in text and "+++ " in text,
        "boolean_fix_present": boolean_fix,
        "parameterized_query_present": parameterized,
        "parameter_tuple_present": tuple_argument,
        "full_pass": boolean_fix and parameterized and tuple_argument,
    }


def collect_environment(config: dict[str, Any], client: OllamaClient) -> dict[str, Any]:
    show = client.post("/api/show", {"model": config["model"]}, timeout=120)
    version = client.get("/api/version", timeout=30)
    tags = client.get("/api/tags", timeout=30)
    digest = next(
        (
            model.get("digest")
            for model in tags.get("models", [])
            if model.get("name") == config["model"]
            or model.get("model") == config["model"]
        ),
        show.get("digest"),
    )
    hardware = run_command(["system_profiler", "SPHardwareDataType", "-json"], timeout=60)
    return {
        "schema_version": 1,
        "created_at": utc_now(),
        "platform": platform.platform(),
        "python": sys.version,
        "machine": platform.machine(),
        "ollama_version_api": version,
        "ollama_version_cli": run_command(["ollama", "--version"]),
        "ollama_show": show,
        "ollama_tags": tags,
        "hardware": hardware,
        "system": system_snapshot(client),
        "config": config,
        "config_hash": stable_hash(config),
        "model_digest": digest,
    }


def doctor(config: dict[str, Any]) -> int:
    client = OllamaClient(
        config["ollama_host"], int(config["ollama_port"]), 120
    )
    checks: list[tuple[str, bool, str]] = []
    try:
        version = client.get("/api/version", timeout=15)
        checks.append(("Ollama API", True, str(version.get("version", version))))
    except Exception as exc:
        checks.append(("Ollama API", False, str(exc)))
        version = {}
    try:
        show = client.post("/api/show", {"model": config["model"]}, timeout=120)
        details = show.get("details", {})
        checks.append(
            (
                "Model",
                True,
                f"{config['model']} | {details.get('parameter_size')} | {details.get('quantization_level')}",
            )
        )
        context_key = next(
            (key for key in show.get("model_info", {}) if key.endswith(".context_length")),
            None,
        )
        native = show.get("model_info", {}).get(context_key) if context_key else None
        checks.append(("Model context metadata", bool(native), str(native)))
    except Exception as exc:
        checks.append(("Model", False, str(exc)))
    disk = disk_snapshot(ROOT)
    min_free = max(
        float(config["minimum_free_disk_gib"]),
        disk["total_gib"] * float(config["minimum_free_disk_fraction"]),
    )
    checks.append(("Free disk", disk["free_gib"] >= min_free, f"{disk['free_gib']:.1f} GiB; floor {min_free:.1f} GiB"))
    pressure = memory_pressure_level()
    checks.append(("Memory pressure", pressure is not None and pressure < 4, f"level={pressure}, free={memory_free_percent()}%"))
    capture = run_command(["which", "screencapture"])
    checks.append(("Screenshot tool", capture.get("returncode") == 0, capture.get("stdout", "not found")))
    print("Local Ollama engineering benchmark doctor\n")
    for name, ok, detail in checks:
        print(f"{'PASS' if ok else 'FAIL':4s}  {name}: {detail}")
    failures = [name for name, ok, _ in checks if not ok and name not in {"Screenshot tool"}]
    if failures:
        print("\nBlocking checks: " + ", ".join(failures))
        return 1
    print("\nReady. Large configured cases may cause heavy memory pressure.")
    return 0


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
