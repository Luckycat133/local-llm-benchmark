#!/usr/bin/env python3
"""Resume-safe four-point MLX context and decode-decay benchmark.

The MLX OpenAI-compatible server does not expose its internal prefill duration.
This runner therefore records TTFT and an explicitly named client-side prefill
proxy, while deriving decode throughput and 256-token rolling windows from the
stream. Actual token counts come from the server's terminal usage event.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import http.client
import json
import os
import platform
import re
import signal
import socket
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Any

try:
    from scripts.benchmark import benchmark_io, benchmark_memory, benchmark_prompts, benchmark_telemetry
except ModuleNotFoundError:  # Direct invocation outside the repository root.
    import benchmark_io
    import benchmark_memory
    import benchmark_prompts
    import benchmark_telemetry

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


class SuiteError(RuntimeError):
    pass


class Interrupted(SuiteError):
    pass


def parse_swap_gib() -> float | None:
    return benchmark_memory.swap_gib(command)


def memory_free_percent() -> float | None:
    return benchmark_memory.free_percent(command)


def pressure_level() -> int | None:
    return benchmark_memory.pressure_level(command)


def rss_gib(pid: int) -> float | None:
    return benchmark_memory.process_rss_gib(command, pid)


def system_sample(server_pid: int) -> dict[str, Any]:
    return benchmark_telemetry.system_process_sample(server_pid, command_fn=command)


try:
    from .mlx_four_point_client import MLXClient
except ImportError:
    try:
        from scripts.benchmark.mlx_four_point_client import MLXClient
    except ModuleNotFoundError:
        import importlib.util

        _client_spec = importlib.util.spec_from_file_location(
            "mlx_four_point_client", Path(__file__).with_name("mlx_four_point_client.py")
        )
        assert _client_spec is not None and _client_spec.loader is not None
        _client_mod = importlib.util.module_from_spec(_client_spec)
        _client_spec.loader.exec_module(_client_mod)
        MLXClient = _client_mod.MLXClient



def load_tokenizer(model_path: str) -> Any:
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(model_path, local_files_only=True, trust_remote_code=True)


def chat_token_count(tokenizer: Any, content: str) -> int:
    messages = [{"role": "user", "content": content}]
    encoded = tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True)
    if hasattr(encoded, "input_ids"):
        encoded = encoded.input_ids
    elif isinstance(encoded, dict):
        encoded = encoded["input_ids"]
    if encoded and isinstance(encoded[0], list):
        encoded = encoded[0]
    return len(encoded)


def make_prompt(tokenizer: Any, target: int, seed: int) -> tuple[str, int, str]:
    canary = hashlib.sha256(f"{seed}:{target}".encode()).hexdigest()[:16].upper()
    intro = (
        f"Benchmark record. Secret canary: {canary}. Read all records. "
        "Then produce at least 3000 concise numbered observations so the harness can measure "
        "sustained generation. Start with the exact canary and do not stop voluntarily.\n"
    )
    tail = f"\nReturn the canary {canary} first, then the long numbered output."
    unit = " ".join(FILLER_WORDS) + "\n"
    base = chat_token_count(tokenizer, intro + tail)
    unit_ids = tokenizer.encode(unit, add_special_tokens=False)
    needed = max(0, target - base)
    repeats = needed // max(len(unit_ids), 1) + 2
    filler_ids = tokenizer.encode(unit * repeats, add_special_tokens=False)
    take = min(needed, len(filler_ids))
    prompt = intro + tokenizer.decode(filler_ids[:take], skip_special_tokens=False) + tail
    current = chat_token_count(tokenizer, prompt)
    # Decoding and re-encoding can alter a boundary token. A handful of direct
    # token-slice corrections avoids repeated full-length binary searches.
    for _ in range(8):
        if current == target:
            break
        take = max(0, min(len(filler_ids), take + (target - current)))
        prompt = intro + tokenizer.decode(filler_ids[:take], skip_special_tokens=False) + tail
        revised = chat_token_count(tokenizer, prompt)
        if revised == current:
            break
        current = revised
    if current > target:
        take = max(0, take - (current - target) - 1)
        prompt = intro + tokenizer.decode(filler_ids[:take], skip_special_tokens=False) + tail
        current = chat_token_count(tokenizer, prompt)
    return prompt, current, canary


def model_manifest(model_path: Path) -> dict[str, Any]:
    files = []
    for path in sorted(model_path.glob("*")):
        if path.is_file():
            files.append({"name": path.name, "bytes": path.stat().st_size})
    identity_files = [model_path / "config.json", model_path / "model.safetensors.index.json"]
    identity = hashlib.sha256()
    for path in identity_files:
        identity.update(path.name.encode())
        identity.update(path.read_bytes())
    identity.update(json.dumps(files, sort_keys=True).encode())
    return {"path": str(model_path), "identity_sha256": identity.hexdigest(), "files": files}


def expanded_cases(config: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for case in config["cases"]:
        for repeat in range(1, int(case["repeats"]) + 1):
            rows.append({
                "case_id": f"{case['point']}-r{repeat}",
                "point": case["point"],
                "repeat": repeat,
                "target_prompt_tokens": int(case["target_prompt_tokens"]),
            })
    return rows


try:
    from .mlx_four_point_runner import Runner
except ImportError:
    from mlx_four_point_runner import Runner


def default_run_id() -> str:
    return "qwen38-mlx-8bit-four-point-20260906"


def status(run_id: str) -> int:
    run_dir = RUNS_DIR / run_id
    if not (run_dir / "state.json").exists():
        print(json.dumps({"run_id": run_id, "status": "not_created"}, ensure_ascii=False))
        return 1
    print(json.dumps(read_json(run_dir / "state.json"), ensure_ascii=False, indent=2))
    return 0


def stop(run_id: str) -> int:
    pid_path = CONTROL_DIR / f"{run_id}.pid"
    if not pid_path.exists():
        print(f"no runner pid file for {run_id}")
        return 1
    pid = int(pid_path.read_text().strip())
    result = command(["ps", "-p", str(pid), "-o", "pid=,command="])
    if result.get("returncode") != 0:
        with contextlib.suppress(FileNotFoundError):
            pid_path.unlink()
        print(f"runner PID {pid} is not active")
        return 1
    process_command = result.get("stdout", "")
    if "mlx_four_point_eval.py" not in process_command or run_id not in process_command:
        raise SuiteError(f"refusing to signal unexpected PID {pid}: {process_command}")
    os.kill(pid, signal.SIGINT)
    print(f"sent SIGINT to runner PID {pid}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("run", "plan", "doctor", "status", "stop"))
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--run-id", default=default_run_id())
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    config = read_json(args.config)
    if args.action == "plan":
        print(json.dumps(expanded_cases(config), ensure_ascii=False, indent=2))
        return 0
    if args.action == "status":
        return status(args.run_id)
    if args.action == "stop":
        return stop(args.run_id)
    runner = Runner(args.config, args.run_id, args.resume)
    if args.action == "doctor":
        runner.initialize()
        print(json.dumps({"status": "ok", "run_id": args.run_id, "models": runner.client.models()}, ensure_ascii=False, indent=2))
        return 0
    runner.run()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Interrupted as exc:
        print(f"paused: {exc}", file=sys.stderr)
        raise SystemExit(130) from exc
    except Exception as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
