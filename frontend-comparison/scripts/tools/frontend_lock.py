"""Acquire an exclusive harness lock; archive only a proven dead owner's lock."""
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path


def _pid_is_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        # EPERM on POSIX indicates the process exists under another UID.
        return True


def _session_in_processes(session: str, processes: str) -> bool:
    if not session:
        return False
    pattern = rf"(?:^|\s)(?:--resume|--session-id)(?:=|\s+){re.escape(session)}(?:\s|$)"
    return re.search(pattern, processes, flags=re.MULTILINE) is not None


def acquire(lock):
    lock = Path(lock)
    try:
        lock.mkdir()
        return
    except FileExistsError:
        pass
    try:
        initial_ino = lock.stat().st_ino
    except FileNotFoundError as exc:
        raise RuntimeError("lock state changed concurrently during verification") from exc
    owner = lock / "owner.txt"
    text = owner.read_text(encoding="utf-8") if owner.is_file() else ""
    match = re.match(r"^pid=(\d+) task=\S+ started=\S+", text)
    if not match:
        raise RuntimeError("lock owner missing or malformed; refusing to reclaim")
    pid = int(match[1])
    if _pid_is_alive(pid):
        raise RuntimeError(f"lock owner {pid} still exists; refusing to reclaim")
    # A client can outlive the owner. Preserve this guard before reclamation.
    run_id = lock / "run.id"
    if run_id.is_file():
        run = run_id.read_text(encoding="utf-8").strip()
        if not run or Path(run).name != run:
            raise RuntimeError("invalid lock run identity")
        runs_dir = (
            lock.parents[0]
            if lock.parents[0].name == "runs"
            else (lock.parents[1] if len(lock.parents) > 1 and lock.parents[1].name == "runs" else lock.parents[1] / "runs")
        )
        session_file = runs_dir / run / "claude-session-id.txt"
        if session_file.is_file():
            session = session_file.read_text(encoding="utf-8").strip()
            if session:
                processes = subprocess.check_output(["ps", "-axo", "command="], text=True)
                if _session_in_processes(session, processes):
                    raise RuntimeError("Agent client still owns the locked session")
    if not owner.is_file() or owner.read_text(encoding="utf-8") != text:
        raise RuntimeError("lock ownership changed during verification")
    try:
        if lock.stat().st_ino != initial_ino:
            raise RuntimeError("lock ownership changed during verification")
        archive = lock.with_name("stale-frontend-agent-" + uuid.uuid4().hex)
        lock.rename(archive)
        lock.mkdir()
    except (FileNotFoundError, FileExistsError) as exc:
        raise RuntimeError("lock ownership changed during verification") from exc
    print(f"Archived dead owner lock: {archive}", flush=True)


if __name__ == "__main__":
    try:
        acquire(sys.argv[1])
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(75)
