#!/usr/bin/env python3
"""Run foreground jobs serially or observe one existing process, without polling."""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import select
import signal
import subprocess
import sys

if __package__:
    from . import benchmark_io as io
else:
    import benchmark_io as io

try:
    import psutil
except ImportError:
    psutil = None


def require(valid, reason):
    if not valid:
        raise ValueError(reason)


def birth(pid):
    """Never enumerate unrelated processes or ask macOS for proc_cmdline."""
    require(psutil is not None, "psutil_required")
    try:
        proc = psutil.Process(pid)
        if proc.status() == psutil.STATUS_ZOMBIE:
            return None
        return proc.create_time()
    except psutil.NoSuchProcess:
        return None
    except (psutil.Error, OSError, SystemError) as exc:
        raise RuntimeError("identity_unavailable") from exc


def observe(pid, created):
    require(pid > 0 and math.isfinite(created) and created > 0, "invalid_identity")
    if birth(pid) != created:
        return "original_absent"
    with contextlib.ExitStack() as stack:
        try:
            if hasattr(select, "kqueue"):
                queue = stack.enter_context(contextlib.closing(select.kqueue()))
                event = select.kevent(pid, filter=select.KQ_FILTER_PROC,
                                      flags=select.KQ_EV_ADD | select.KQ_EV_ONESHOT,
                                      fflags=select.KQ_NOTE_EXIT)
                queue.control([event], 0, 0)
            else:
                require(hasattr(os, "pidfd_open"), "no_process_event_api")
                fd = os.pidfd_open(pid)
                stack.callback(os.close, fd)
        except ProcessLookupError:
            return "original_absent"
        # Check twice to close the PID reuse window around registration.
        if birth(pid) != created:
            return "original_absent"
        if hasattr(select, "kqueue"):
            item = queue.control(None, 1, None)[0]
            require(item.ident == pid and item.fflags & select.KQ_NOTE_EXIT, "bad_exit_event")
        else:
            select.select([fd], [], [])
        return "process_exited"


@contextlib.contextmanager
def locked(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield handle.fileno()


def read_plan(path):
    stages = io.read_json(path)
    require(isinstance(stages, list) and stages, "empty_plan")
    seen, receipts = set(), set()
    for stage in stages:
        require(isinstance(stage, dict) and {"id", "run", "receipt", "expect"} <= stage.keys()
                and stage.keys() <= {"id", "run", "resume", "receipt", "expect"}, "invalid_stage")
        name = stage["id"]
        require(isinstance(name, str) and re.fullmatch(r"[a-zA-Z0-9_-]+", name)
                and name not in seen, "invalid_stage_id")
        seen.add(name)
        for key in ("run", "resume"):
            if key in stage:
                argv = stage[key]
                require(isinstance(argv, list) and argv and all(
                    isinstance(arg, str) and "\0" not in arg for arg in argv) and argv[0], "invalid_argv")
        expect = stage["expect"]
        require(isinstance(expect, dict) and expect and None not in expect.values(), "invalid_expect")
        require(isinstance(stage["receipt"], str) and stage["receipt"], "invalid_receipt")
        receipt = Path(stage["receipt"]).resolve()
        require(receipt not in receipts, "duplicate_receipt")
        receipts.add(receipt)
    return stages


def complete(stage):
    path = Path(stage["receipt"])
    if not path.exists():
        return False
    data = io.read_json(path)
    require(isinstance(data, dict), "invalid_receipt")
    return all(key in data and type(data[key]) is type(value) and data[key] == value
               for key, value in stage["expect"].items())


def seal(path, receipt):
    """Remember which external receipt was reviewed, without ever owning it."""
    digest = hashlib.sha256(receipt.read_bytes()).hexdigest()
    if path.exists():
        require(path.read_text() == digest, "changed_receipt")
    else:
        io.atomic_text(path, digest)


def notify(folder, event, **info):
    # An idempotent terminal record doubles as a local outbox for a separate listener.
    last = folder / "terminal.json"
    message = {"event": event, **info}
    if last.exists() and io.read_json(last)["message"] == message:
        return
    record = {"at": io.utc_now(), "message": message}
    io.atomic_json(last, record)
    io.append_jsonl(folder / "events.jsonl", record)
    print(json.dumps(message), flush=True)


def run(plan, folder, resource, resume, paused):
    stages = read_plan(plan)
    identity = [str(Path.cwd()), str(resource.resolve()), stages]
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    controller = {"controller_pid": os.getpid(), "controller_birth": birth(os.getpid())}
    require(controller["controller_birth"] is not None, "identity_unavailable")
    with locked(folder / "queue.lock") as own, locked(resource) as common:
        config = folder / "plan.sha256"
        if config.exists():
            require(config.read_text() == digest, "changed_plan")
            require(resume, "use_resume")
        else:
            require(not resume, "unknown_queue")
            io.atomic_text(config, digest)
        state_path = folder / "controller.json"
        if state_path.exists():
            prior = io.read_json(state_path)
            if prior["event"] == "started":
                live = birth(prior["pid"])
                require(live is None or live != prior["birth"], "child_still_live")

        def record(event, **fields):
            row = {"at": io.utc_now(), "event": event, **controller, **fields}
            io.atomic_json(state_path, row)
            io.append_jsonl(folder / "events.jsonl", row)

        for stage in stages:
            name = stage["id"]
            marker = folder / (name + ".attempt")
            attempt = int(marker.read_text()) if marker.exists() else 0
            sealed = folder / (name + ".completed.sha256")
            require(not (folder / (name + ".conflict")).exists(), "exit_receipt_conflict")
            if complete(stage):
                seal(sealed, Path(stage["receipt"]))
                continue
            require(not sealed.exists(), "changed_receipt")
            if paused:
                record("paused", stage=name)
                notify(folder, "paused", stage=name)
                return 130
            continuing = attempt > 0 or Path(stage["receipt"]).exists()
            if continuing:
                require(resume and "resume" in stage, "inspect_before_resume")
            argv = stage["resume" if continuing else "run"]
            attempt += 1
            fields = {"stage": name, "attempt": attempt}
            with (folder / f"{name}-{attempt}.log").open("xb") as log:
                io.atomic_text(marker, str(attempt))
                record("dispatch", **fields)
                try:
                    child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=log,
                                             stderr=subprocess.STDOUT, start_new_session=True,
                                             pass_fds=(own, common))
                except OSError as exc:
                    fields["reason"] = type(exc).__name__
                    record("launch_failed", **fields)
                    notify(folder, "launch_failed", **fields)
                    return 1
                try:
                    record("started", pid=child.pid, birth=birth(child.pid), **fields)
                finally:
                    code = child.wait()
            ok = complete(stage)
            if code or not ok:
                if code and ok:
                    io.atomic_text(folder / (name + ".conflict"), str(code))
                reason = "interrupted" if code in (-2, -15, 130, 143) else "failed"
                fields.update(exit_code=code, receipt_matches=ok)
                record(reason, **fields)
                notify(folder, reason, **fields)
                return 1
            seal(sealed, Path(stage["receipt"]))
            record("stage_finished", **fields)
        record("review_pending")
        notify(folder, "review_pending")
        return 0


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    runner = commands.add_parser("run")
    runner.add_argument("plan", type=Path)
    runner.add_argument("--lock", type=Path, default=Path("runs/.serial-handoff.lock"))
    runner.add_argument("--resume", action="store_true")
    watch = commands.add_parser("watch")
    watch.add_argument("pid", type=int)
    watch.add_argument("birth", type=float)
    for command in (runner, watch):
        command.add_argument("--dir", type=Path, required=True)
    opts = parser.parse_args(args)
    os.umask(0o077)
    try:
        if opts.action == "watch":
            with locked(opts.dir / "queue.lock"):
                marker = opts.dir / "terminal.json"
                if marker.exists():
                    message = io.read_json(marker)["message"]
                    require((message.get("pid"), message.get("birth")) == (opts.pid, opts.birth),
                            "changed_watch_target")
                    return 0
                event = observe(opts.pid, opts.birth)
                notify(opts.dir, event, pid=opts.pid, birth=opts.birth)
                return 0
        paused = []
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda signum, _: paused.append(signum))
        return run(opts.plan, opts.dir, opts.lock, opts.resume, paused)
    except BlockingIOError:
        print("queue_locked", file=sys.stderr)
        return 2
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
        # Never leak arguments or private evidence into an external listener.
        reason = str(exc) if re.fullmatch("[a-z_]+", str(exc)) else type(exc).__name__
        print(json.dumps({"event": "error", "reason": reason}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
