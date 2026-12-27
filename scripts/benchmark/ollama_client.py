"""Ollama HTTP streaming client, run resource monitor, and environment diagnostics."""
from __future__ import annotations

import contextlib
import dataclasses
import datetime as dt
import http.client
import json
import platform
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

if __package__:
    from . import benchmark_io, benchmark_memory
else:
    import benchmark_io
    import benchmark_memory

ROOT = Path(__file__).resolve().parents[2]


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
            payload = response.read(65536) if response.status >= 400 else response.read()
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

        def record_window(now: float) -> None:
            duration = now - window_started
            windows.append({
                "chunk_start": chunk_count - window_chunks,
                "chunk_end": chunk_count,
                "seconds": duration,
                "chunks_per_second": window_chunks / max(duration, 1e-9),
            })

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
                    record_window(now)
                    window_chunks = 0
                    window_started = now
                if event.get("done"):
                    final = event
                    break
            if window_chunks:
                now = time.monotonic()
                record_window(now)
            if not final.get("done"):
                raise BenchmarkError("Ollama stream ended without a terminal done event")
            final["client_wall_seconds"] = time.monotonic() - started
            final["stream_chunk_count"] = chunk_count
            return "".join(response_text), "".join(thinking_text), final, windows
        finally:
            self._set_current(None)
            connection.close()


def system_snapshot(
    client: OllamaClient | None = None,
    *,
    root: Path = ROOT,
    command_fn: Callable[..., dict[str, Any]] = benchmark_io.run_command,
) -> dict[str, Any]:
    snapshot: dict[str, Any] = {
        "timestamp": benchmark_io.utc_now(),
        "swap_used_gib": benchmark_memory.swap_gib(command_fn),
        "memory_pressure_level": benchmark_memory.pressure_level(command_fn),
        "memory_free_percent": benchmark_memory.free_percent(command_fn),
        "disk": benchmark_memory.disk_snapshot(root, rounded=True),
    }
    if client is not None:
        try:
            snapshot["ollama_ps"] = client.get("/api/ps", timeout=10)
        except Exception as exc:
            snapshot["ollama_ps_error"] = f"{type(exc).__name__}: {exc}"
    return snapshot


class ResourceMonitor:
    def __init__(
        self,
        paths: RunPaths,
        case_id: str,
        config: dict[str, Any],
        client: OllamaClient,
        capture_screen: bool,
        *,
        root: Path = ROOT,
    ):
        self.paths = paths
        self.case_id = case_id
        self.config = config
        self.client = client
        self.capture_screen = capture_screen
        self.root = root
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
        final_sample = system_snapshot(self.client, root=self.root)
        self.samples.append(final_sample)
        raw_dir = (
            getattr(self.paths, "raw", None)
            or getattr(self.paths, "run_dir", None)
            or Path(tempfile.gettempdir()) / "local-llm-benchmark-raw"
        )
        raw_path = Path(raw_dir)
        if raw_path.name != "raw" and getattr(self.paths, "raw", None) is None:
            raw_path = raw_path / "raw"
        benchmark_io.append_jsonl(
            raw_path / f"{benchmark_io.safe_name(self.case_id)}.resources.jsonl",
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
        interval = max(5, int(self.config.get("resource_sample_seconds", 5)))
        grace = int(self.config.get("critical_memory_grace_seconds", 30))
        raw_dir = (
            getattr(self.paths, "raw", None)
            or getattr(self.paths, "run_dir", None)
            or Path(tempfile.gettempdir()) / "local-llm-benchmark-raw"
        )
        sample_path = Path(raw_dir) / f"{benchmark_io.safe_name(self.case_id)}.resources.jsonl"
        while not self.stop_event.is_set():
            started = time.monotonic()
            sample = system_snapshot(self.client, root=self.root)
            self.samples.append(sample)
            benchmark_io.append_jsonl(sample_path, sample)

            level = sample.get("memory_pressure_level")
            if level is not None and level >= 4:
                if self._critical_since is None:
                    self._critical_since = time.monotonic()
                elif time.monotonic() - self._critical_since >= grace:
                    self._request_stop(f"macOS memory pressure stayed critical for {grace}s")
            else:
                self._critical_since = None

            disk = sample["disk"]
            min_free = max(
                float(self.config.get("minimum_free_disk_gib", 10)),
                disk["total_gib"] * float(self.config.get("minimum_free_disk_fraction", 0.05)),
            )
            if disk["free_gib"] < min_free:
                self._request_stop(
                    f"free disk {disk['free_gib']:.1f} GiB fell below {min_free:.1f} GiB"
                )

            now = time.monotonic()
            if self.capture_screen and now - self._last_capture >= int(
                self.config.get("capture_interval_seconds", 60)
            ):
                self._capture_screen()
                self._last_capture = now

            delay = max(0.1, interval - (time.monotonic() - started))
            self.stop_event.wait(delay)

    def _capture_screen(self) -> None:
        self.paths.captures.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        path = self.paths.captures / f"{benchmark_io.safe_name(self.case_id)}-{stamp}.png"
        result = benchmark_io.run_command(["screencapture", "-x", str(path)], timeout=30)
        if result.get("returncode") != 0:
            benchmark_io.append_jsonl(
                self.paths.captures / "capture-errors.jsonl",
                {"timestamp": benchmark_io.utc_now(), "case_id": self.case_id, **result},
            )


def collect_environment(
    config: dict[str, Any],
    client: OllamaClient,
    *,
    root: Path = ROOT,
) -> dict[str, Any]:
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
    hardware = benchmark_io.run_command(["system_profiler", "SPHardwareDataType", "-json"], timeout=60)
    return {
        "schema_version": 1,
        "created_at": benchmark_io.utc_now(),
        "platform": platform.platform(),
        "python": sys.version,
        "machine": platform.machine(),
        "ollama_version_api": version,
        "ollama_version_cli": benchmark_io.run_command(["ollama", "--version"]),
        "ollama_show": show,
        "ollama_tags": tags,
        "hardware": hardware,
        "system": system_snapshot(client, root=root),
        "config": config,
        "config_hash": benchmark_io.stable_hash(config),
        "model_digest": digest,
    }


def doctor(config: dict[str, Any], *, root: Path = ROOT) -> int:
    client = OllamaClient(config["ollama_host"], int(config["ollama_port"]), 120)
    checks: list[tuple[str, bool, str]] = []
    try:
        version = client.get("/api/version", timeout=15)
        checks.append(("Ollama API", True, str(version.get("version", version))))
    except Exception as exc:
        checks.append(("Ollama API", False, str(exc)))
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
    disk = benchmark_memory.disk_snapshot(root, rounded=True)
    min_free = max(
        float(config["minimum_free_disk_gib"]),
        disk["total_gib"] * float(config["minimum_free_disk_fraction"]),
    )
    checks.append(("Free disk", disk["free_gib"] >= min_free, f"{disk['free_gib']:.1f} GiB; floor {min_free:.1f} GiB"))
    pressure = benchmark_memory.pressure_level(benchmark_io.run_command)
    free_pct = benchmark_memory.free_percent(benchmark_io.run_command)
    checks.append(("Memory pressure", pressure is not None and pressure < 4, f"level={pressure}, free={free_pct}%"))
    capture = benchmark_io.run_command(["which", "screencapture"])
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
