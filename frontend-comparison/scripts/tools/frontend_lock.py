"""Acquire an exclusive harness lock; archive only a proven dead owner's lock."""
import os
import re
import sys
import uuid
from pathlib import Path


def acquire(lock):
    lock = Path(lock)
    try:
        lock.mkdir()
        return
    except FileExistsError:
        pass
    owner = lock / 'owner.txt'
    text = owner.read_text() if owner.is_file() else ''
    match = re.match(r'^pid=(\d+) task=\S+ started=\S+', text)
    if not match:
        raise RuntimeError('lock owner missing or malformed; refusing to reclaim')
    pid = int(match[1])
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        pass
    else:
        raise RuntimeError(f'lock owner {pid} still exists; refusing to reclaim')
    # A client can outlive the owner. Preserve this guard before reclamation.
    run_id = lock / 'run.id'
    if run_id.is_file():
        import subprocess
        run = run_id.read_text().strip()
        if Path(run).name != run:
            raise RuntimeError('invalid lock run identity')
        session_file = lock.parents[1] / 'runs' / run / 'claude-session-id.txt'
        if session_file.is_file():
            session = session_file.read_text().strip()
            processes = subprocess.check_output(['ps', '-axo', 'command='], text=True)
            if '--resume ' + session in processes or '--session-id ' + session in processes:
                raise RuntimeError('Agent client still owns the locked session')
    if owner.read_text() != text:
        raise RuntimeError('lock ownership changed during verification')
    archive = lock.with_name('stale-frontend-agent-' + uuid.uuid4().hex)
    lock.rename(archive)
    lock.mkdir()
    print(f'Archived dead owner lock: {archive}', flush=True)


if __name__ == '__main__':
    try:
        acquire(sys.argv[1])
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(75)
