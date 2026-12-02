"""Real synthetic children must not survive harness initialization/I/O failures."""
import importlib.util
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'frontend-comparison/scripts/tools/run_agent_stream.py'


def load_runner():
    spec = importlib.util.spec_from_file_location('stream_failure_fixture', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def stop_owned(process):
    if process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            process.kill()
        process.wait(timeout=5)


class AgentFailureTests(unittest.TestCase):
    def test_invalid_output_does_not_start_agent(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            pidfile = run / 'agent.pid'
            renderer = run / 'renderer.py'
            renderer.write_text('import sys\nsys.stdin.buffer.read()\n')
            agent_code = ('import os,time; from pathlib import Path; Path('
                          + repr(str(pidfile)) + ').write_text(str(os.getpid())); time.sleep(30)')
            try:
                result = subprocess.run([sys.executable, str(SCRIPT), '--stream', str(run),
                    '--renderer', str(renderer), '--', sys.executable, '-c', agent_code],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
                self.assertNotEqual(result.returncode, 0)
                time.sleep(.2)
                self.assertFalse(pidfile.exists(), 'Agent started despite unusable evidence path')
            finally:
                if pidfile.exists():
                    try:
                        os.killpg(int(pidfile.read_text()), signal.SIGKILL)
                    except ProcessLookupError:
                        pass

    def exercise_failure(self, *, renderer_start=False):
        runner = load_runner()
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            renderer = run / 'renderer.py'
            renderer.write_text('import sys\nsys.stdin.buffer.read()\n')
            argv = [str(SCRIPT), '--stream', str(run / 'stream'), '--renderer', str(renderer),
                    '--', sys.executable, '-u', '-c',
                    'import time; print("READY",flush=True); time.sleep(30)']
            children = []
            real_popen = subprocess.Popen
            real_open = Path.open
            prior_handlers = {sig: signal.getsignal(sig) for sig in (signal.SIGINT, signal.SIGTERM)}

            def popen(*args, **kwargs):
                if renderer_start and children:
                    raise OSError('synthetic renderer startup failure')
                child = real_popen(*args, **kwargs)
                children.append(child)
                return child

            class FailingOutput:
                def __init__(self, handle): self.handle = handle
                def __enter__(self): return self
                def __exit__(self, *args): return self.handle.__exit__(*args)
                def write(self, chunk): raise OSError('synthetic disk write failure')
                def flush(self): self.handle.flush()

            def open_path(path, mode='r', *args, **kwargs):
                handle = real_open(path, mode, *args, **kwargs)
                return FailingOutput(handle) if mode == 'wb' and not renderer_start else handle

            try:
                with patch.object(sys, 'argv', argv), patch.object(runner.subprocess, 'Popen', popen), patch.object(Path, 'open', open_path):
                    with self.assertRaisesRegex(OSError, 'synthetic'):
                        runner.main()
                self.assertTrue(children)
                self.assertTrue(all(child.poll() is not None for child in children),
                                'synthetic child survived harness failure')
                with self.assertRaises(ProcessLookupError):
                    os.killpg(children[0].pid, 0)
            finally:
                for child in children:
                    stop_owned(child)
                for signum, handler in prior_handlers.items():
                    signal.signal(signum, handler)

    def test_renderer_start_failure_reaps_started_agent(self):
        self.exercise_failure(renderer_start=True)

    def test_disk_failure_reaps_agent_and_renderer(self):
        self.exercise_failure()
