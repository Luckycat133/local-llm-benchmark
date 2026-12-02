#!/usr/bin/env python3
"""Run crouter without letting leaked Agent descendants stall the harness.

The crouter process is the lifecycle authority. Its stdout is copied both to the
frozen JSONL evidence file and the human-readable renderer. Once crouter exits,
any process still left in its private process group is an orphan and is stopped.
There is deliberately no wall-clock timeout for the Agent itself.
"""

from __future__ import annotations

import argparse
import os
import selectors
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path


class RendererPreview:
    """Tail captured evidence separately, so preview backpressure cannot block it."""

    def __init__(self, process: subprocess.Popen, stream_path: Path):
        self.process = process
        self.finished = threading.Event()
        self.last_progress = time.monotonic()
        self.thread = threading.Thread(target=self._render, args=(stream_path,), daemon=True)
        self.thread.start()

    def _render(self, stream_path: Path) -> None:
        try:
            with stream_path.open("rb") as source:
                while True:
                    # Check completion before reading: the writer may append and
                    # finish between an EOF read and the next event check.
                    finished = self.finished.is_set()
                    chunk = source.read(65536)
                    if chunk:
                        self.process.stdin.write(chunk)
                        self.process.stdin.flush()
                        self.last_progress = time.monotonic()
                    elif finished:
                        break
                    else:
                        self.finished.wait(0.025)
        except (BrokenPipeError, OSError):
            pass
        finally:
            try:
                self.process.stdin.close()
            except BrokenPipeError:
                pass

    def close(self) -> None:
        self.finished.set()
        deadline = time.monotonic() + 5
        while self.thread.is_alive():
            self.thread.join(timeout=0.1)
            deadline = max(deadline, self.last_progress + 5)
            if time.monotonic() >= deadline:
                break
        if self.thread.is_alive():
            print("renderer stalled; complete output remains in the raw stream", file=sys.stderr)
            try:
                self.process.terminate()
            except ProcessLookupError:
                pass


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stream", type=Path, required=True)
    parser.add_argument("--renderer", type=Path, required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("missing command after --")

    agent = None
    renderer = None
    preview = None
    selector = selectors.DefaultSelector()
    previous_handlers = {}
    stopping = False
    stopping_at = None
    stop_signal = signal.SIGTERM

    def forward_signal(signum: int, _frame: object) -> None:
        nonlocal stopping, stopping_at, stop_signal
        stopping = True
        stopping_at = stopping_at or time.monotonic()
        stop_signal = signum
        try:
            os.killpg(agent.pid, signum)
        except ProcessLookupError:
            pass

    try:
        # Evidence must be writable before any Agent work is started.
        args.stream.parent.mkdir(parents=True, exist_ok=True)
        with args.stream.open("wb") as evidence:
            agent = subprocess.Popen(command, stdout=subprocess.PIPE, start_new_session=True)
            assert agent.stdout is not None
            for signum in (signal.SIGINT, signal.SIGTERM):
                previous_handlers[signum] = signal.signal(signum, forward_signal)
            renderer = subprocess.Popen([sys.executable, str(args.renderer)], stdin=subprocess.PIPE)
            assert renderer.stdin is not None
            selector.register(agent.stdout, selectors.EVENT_READ)
            preview = RendererPreview(renderer, args.stream)

            def record(chunk: bytes) -> None:
                evidence.write(chunk)
                evidence.flush()

            while True:
                # Only bound cleanup after an explicit stop, never Agent task time.
                if stopping_at is not None and time.monotonic() - stopping_at > 8:
                    try:
                        os.killpg(agent.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                for key, _ in selector.select(timeout=0.25):
                    chunk = os.read(key.fd, 65536)
                    if not chunk:
                        selector.unregister(agent.stdout)
                        break
                    record(chunk)
                if agent.poll() is not None:
                    # Drain bytes already present, but never wait on stdout inherited
                    # by an orphaned tool process after the crouter parent has exited.
                    drain_until = time.monotonic() + 1.0
                    while selector.get_map() and time.monotonic() < drain_until:
                        ready = selector.select(timeout=0.05)
                        if not ready:
                            break
                        for key, _ in ready:
                            chunk = os.read(key.fd, 65536)
                            if not chunk:
                                selector.unregister(agent.stdout)
                                continue
                            record(chunk)
                    break
    finally:
        # This also owns partial startup and failed evidence writes. Never leave
        # private Agent descendants running when the harness can no longer record.
        if agent is not None:
            try:
                os.killpg(agent.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                agent.wait(timeout=8)
            except subprocess.TimeoutExpired:
                pass
            try:
                os.killpg(agent.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            agent.wait()
            if agent.stdout is not None:
                agent.stdout.close()
        selector.close()
        if renderer is not None:
            if preview is not None:
                preview.close()
            elif renderer.stdin is not None:
                renderer.stdin.close()
            try:
                renderer.wait(timeout=5)
            except subprocess.TimeoutExpired:
                renderer.terminate()
                try:
                    renderer.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    renderer.kill()
                    renderer.wait(timeout=5)
            if preview is not None:
                preview.thread.join(timeout=1)
        for signum, handler in previous_handlers.items():
            signal.signal(signum, handler)
    return 128 + stop_signal if stopping else int(agent.returncode or 0)


if __name__ == "__main__":
    raise SystemExit(main())
