#!/usr/bin/env python3
"""Run a small, reproducible llama.cpp DSpark ON/OFF comparison on this Mac."""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BENCHMARK_DIR = ROOT / "scripts" / "benchmark"
if str(BENCHMARK_DIR) not in sys.path:
    sys.path.insert(0, str(BENCHMARK_DIR))

from benchmark_memory import raw_resource_snapshot, swap_gib, utc_now
DEFAULT_MODEL = (
    Path.home()
    / ".ollama/models/blobs/sha256-8c606b61b527df9f6a47c67cae40392c9a19c0ad42407d0a1aa625dd9b06d7f3"
)
DEFAULT_DRAFTER = ROOT / "models/dspark/dspark-DeepSeek-V4-Flash-0731-Q8_0.gguf"
PROMPT = """You are testing sustained coding generation. Explain B-tree insertion in detail, then implement a complete Python B-tree with search, split_child, insert_non_full, insert, traversal, and a short deterministic demonstration. Discuss invariants and edge cases. Do not use markdown tables. Continue until the implementation and explanation are complete."""


def post_json(url: str, payload: dict, timeout: float = 300.0) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def is_ready(port: int, timeout: float = 5.0) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=timeout) as response:
            return response.status == 200
    except (urllib.error.URLError, ConnectionError, TimeoutError):
        return False


def read_swap_mb() -> float:
    gib = swap_gib(
        lambda cmd: {
            "stdout": subprocess.check_output(cmd, text=True),
        }
    )
    if gib is None:
        output = subprocess.check_output(["sysctl", "-n", "vm.swapusage"], text=True)
        raise ValueError(f"Unable to parse vm.swapusage value: {output!r}")
    return gib * 1024.0


def read_memory() -> dict:
    snap = raw_resource_snapshot(timestamp=utc_now())
    pressure = subprocess.run(
        ["memory_pressure", "-Q"], capture_output=True, text=True, check=False
    ).stdout.strip()
    return {
        "time": time.time(),
        "swap_used_mb": read_swap_mb(),
        "memory_pressure": pressure,
        "vm_stat": snap.get("vm_stat"),
        "pressure_level": snap.get("pressure"),
    }


def monitor_memory(
    stop: threading.Event, rows: list[dict], lock: threading.Lock | None = None
) -> None:
    while not stop.wait(2):
        try:
            row = read_memory()
            if lock is not None:
                with lock:
                    rows.append(row)
            else:
                rows.append(row)
        except (OSError, subprocess.SubprocessError, ValueError):
            pass


def build_command(args: argparse.Namespace, mode: str, port: int) -> list[str]:
    command = [
        args.llama_server,
        "--model", str(args.model),
        "--host", "127.0.0.1",
        "--port", str(port),
        "--ctx-size", str(args.context),
        "--parallel", "1",
        "--gpu-layers", "99",
        "--flash-attn", "on",
        "--fit", "off",
        "--no-webui",
    ]
    if mode == "on":
        command += [
            "--spec-draft-model", str(args.drafter),
            "--spec-type", "draft-dspark",
            "--spec-draft-n-max", str(args.draft_n),
            "--gpu-layers-draft", "99",
        ]
        if args.draft_cpu_moe_layers:
            command += ["--spec-draft-n-cpu-moe", str(args.draft_cpu_moe_layers)]
    else:
        command += ["--spec-type", "none"]
    return command


def run_mode(args: argparse.Namespace, mode: str, run_dir: Path, port: int) -> dict:
    mode_dir = run_dir / mode
    mode_dir.mkdir(parents=True, exist_ok=True)
    command = build_command(args, mode, port)
    (mode_dir / "command.json").write_text(
        json.dumps(command, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with (mode_dir / "llama-server.log").open("w", encoding="utf-8") as log_handle:
        started = time.time()
        process = subprocess.Popen(command, stdout=log_handle, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        memory_rows: list[dict] = []
        memory_lock = threading.Lock()
        stop_monitor = threading.Event()
        monitor = threading.Thread(
            target=monitor_memory, args=(stop_monitor, memory_rows, memory_lock), daemon=True
        )
        monitor.start()
        try:
            while not is_ready(port):
                return_code = process.poll()
                if return_code is not None:
                    raise RuntimeError(f"llama-server exited during load with code {return_code}")
                time.sleep(2)
            ready_at = time.time()
            payload = {
                "prompt": PROMPT,
                "n_predict": args.output_tokens,
                "temperature": 0,
                "seed": 20260825,
                "stream": False,
                "cache_prompt": False,
            }
            response_started = time.time()
            response = post_json(f"http://127.0.0.1:{port}/completion", payload)
            response_finished = time.time()
            (mode_dir / "response.json").write_text(
                json.dumps(response, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            timings = response.get("timings", {})
            with memory_lock:
                memory_snapshot = list(memory_rows)
            result = {
                "mode": mode,
                "status": "ok",
                "command": command,
                "load_seconds": ready_at - started,
                "request_seconds": response_finished - response_started,
                "prompt_tokens": timings.get("prompt_n"),
                "predicted_tokens": timings.get("predicted_n"),
                "prefill_tok_s": timings.get("prompt_per_second"),
                "decode_tok_s": timings.get("predicted_per_second"),
                "stop_reason": response.get("stop_type"),
                "content_chars": len(response.get("content", "")),
                "swap_start_mb": memory_snapshot[0]["swap_used_mb"] if memory_snapshot else None,
                "swap_peak_mb": max((row["swap_used_mb"] for row in memory_snapshot), default=None),
                "memory_samples": len(memory_snapshot),
            }
            (mode_dir / "summary.json").write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            return result
        except (OSError, RuntimeError, ValueError, TimeoutError) as exc:
            with memory_lock:
                memory_snapshot = list(memory_rows)
            failure_summary = {
                "mode": mode,
                "status": "failed",
                "error": str(exc),
                "command": command,
                "elapsed_seconds": time.time() - started,
                "swap_start_mb": memory_snapshot[0]["swap_used_mb"] if memory_snapshot else None,
                "swap_peak_mb": max((row["swap_used_mb"] for row in memory_snapshot), default=None),
                "memory_samples": len(memory_snapshot),
            }
            (mode_dir / "summary.json").write_text(
                json.dumps(failure_summary, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            raise
        finally:
            stop_monitor.set()
            monitor.join(timeout=5)
            with memory_lock:
                memory_snapshot = list(memory_rows)
            (mode_dir / "memory.jsonl").write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in memory_snapshot),
                encoding="utf-8",
            )
            if process.poll() is None:
                pid = process.pid
                try:
                    pgid = os.getpgid(pid) if pid > 1 else None
                except ProcessLookupError:
                    pgid = None
                if pgid is not None and pgid > 1:
                    try:
                        os.killpg(pgid, signal.SIGINT)
                    except ProcessLookupError:
                        pass
                else:
                    process.send_signal(signal.SIGINT)
                try:
                    process.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    if pgid is not None and pgid > 1:
                        try:
                            os.killpg(pgid, signal.SIGTERM)
                        except ProcessLookupError:
                            pass
                    else:
                        process.terminate()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        if pgid is not None and pgid > 1:
                            try:
                                os.killpg(pgid, signal.SIGKILL)
                            except ProcessLookupError:
                                pass
                        else:
                            process.kill()
                        process.wait()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--llama-server", default="llama-server")
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--drafter", type=Path, default=DEFAULT_DRAFTER)
    parser.add_argument("--context", type=int, default=8192)
    parser.add_argument("--output-tokens", type=int, default=512)
    parser.add_argument("--draft-n", type=int, default=3)
    parser.add_argument(
        "--draft-cpu-moe-layers",
        type=int,
        default=3,
        help="Place this many drafter MoE layers on CPU; 3 lets Q8 DSpark fit this 192GB Mac",
    )
    parser.add_argument("--modes", nargs="+", choices=("off", "on"), default=("off", "on"))
    parser.add_argument("--run-id", default=datetime.now().strftime("dspark-%Y%m%d-%H%M%S"))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    for path in (args.model, args.drafter):
        if not path.is_file():
            raise SystemExit(f"missing model file: {path}")
    run_dir = ROOT / "runs" / args.run_id
    try:
        run_dir.mkdir(parents=True, exist_ok=False)
    except FileExistsError as exc:
        raise SystemExit(f"run directory already exists: {run_dir}") from exc
    metadata = {
        "created_at": datetime.now().astimezone().isoformat(),
        "model": str(args.model),
        "drafter": str(args.drafter),
        "context": args.context,
        "output_tokens": args.output_tokens,
        "draft_n": args.draft_n,
        "draft_cpu_moe_layers": args.draft_cpu_moe_layers,
        "modes": args.modes,
        "platform": subprocess.check_output(["uname", "-a"], text=True).strip(),
        "llama_version": subprocess.check_output([args.llama_server, "--version"], text=True).strip(),
    }
    (run_dir / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    results = []
    try:
        for index, mode in enumerate(args.modes):
            print(f"[{mode}] loading llama.cpp server", flush=True)
            result = run_mode(args, mode, run_dir, 18080 + index)
            results.append(result)
            print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
    finally:
        (run_dir / "results.json").write_text(
            json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    by_mode = {row.get("mode"): row for row in results if row.get("mode")}
    off_res = by_mode.get("off")
    on_res = by_mode.get("on")
    if off_res and on_res and off_res.get("decode_tok_s") and on_res.get("decode_tok_s"):
        speedup = on_res["decode_tok_s"] / off_res["decode_tok_s"]
        comparison = {"speedup_on_vs_off": speedup, "results": results}
        (run_dir / "comparison.json").write_text(
            json.dumps(comparison, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"DSpark speedup: {speedup:.3f}x", flush=True)
    print(f"run_dir={run_dir}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
