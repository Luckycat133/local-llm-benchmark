import subprocess
import signal
import os
import shlex
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AgentStopTests(unittest.TestCase):
    def test_zsh_harness_stop_forwards_and_reaps_private_agent_group(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            renderer = run / 'renderer.py'
            renderer.write_text('import sys\nfor line in sys.stdin: pass\n')
            command = [sys.executable, str(ROOT / 'frontend-comparison/scripts/tools/run_agent_stream.py'),
                       '--stream', str(run / 'stream'), '--renderer', str(renderer), '--', sys.executable, '-u', '-c',
                       'import os,time; print(os.getpid(),flush=True); time.sleep(100)']
            source = (ROOT / 'frontend-comparison/scripts/run_project.zsh').read_text()
            start = source.index('stop_and_reap() {')
            end = source.index('\n}\n', start) + 3
            wrapper = run / 'wrapper.zsh'
            wrapper.write_text(source[start:end] + '\ntrap \'stop_and_reap "$AGENT_STREAM_PID" TERM; exit 143\' TERM\n'
                               + shlex.join(command) + ' &\nAGENT_STREAM_PID=$!\nwait "$AGENT_STREAM_PID"\n')
            process = subprocess.Popen(['zsh', str(wrapper)])
            try:
                until = time.monotonic() + 5
                while time.monotonic() < until:
                    if (run / 'stream').exists() and (run / 'stream').read_text().strip():
                        break
                    time.sleep(.05)
                else:
                    self.fail('private Agent group did not start')
                child_pid = int((run / 'stream').read_text().strip())
                process.terminate()
                self.assertEqual(process.wait(timeout=15), 143)
                with self.assertRaises(ProcessLookupError):
                    os.kill(child_pid, 0)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()

    def test_explicit_stop_reaps_agent_without_model(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            renderer = run / 'renderer.py'
            renderer.write_text('import sys\nfor line in sys.stdin: pass\n')
            command = [sys.executable, str(ROOT / 'frontend-comparison/scripts/tools/run_agent_stream.py'),
                       '--stream', str(run / 'stream.jsonl'), '--renderer', str(renderer), '--',
                       sys.executable, '-u', '-c', 'import time; print("READY", flush=True); time.sleep(100)']
            process = subprocess.Popen(command)
            try:
                until = time.monotonic() + 5
                while time.monotonic() < until:
                    if (run / 'stream.jsonl').exists() and 'READY' in (run / 'stream.jsonl').read_text():
                        break
                    time.sleep(.05)
                else:
                    self.fail('fake Agent did not start')
                process.terminate()
                self.assertEqual(process.wait(timeout=12), 143)
                self.assertIn('READY', (run / 'stream.jsonl').read_text())
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()

    def test_unresponsive_agent_is_bounded_only_after_explicit_stop(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            renderer = run / 'renderer.py'
            renderer.write_text('import sys\nfor line in sys.stdin: pass\n')
            process = subprocess.Popen([sys.executable,
                str(ROOT / 'frontend-comparison/scripts/tools/run_agent_stream.py'),
                '--stream', str(run / 'stream'), '--renderer', str(renderer), '--', sys.executable, '-u', '-c',
                'import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); print("READY",flush=True); time.sleep(100)'])
            try:
                until = time.monotonic() + 5
                while time.monotonic() < until:
                    if (run / 'stream').exists() and 'READY' in (run / 'stream').read_text():
                        break
                    time.sleep(.05)
                else:
                    self.fail('fake Agent did not start')
                self.assertIsNone(process.poll())
                process.terminate()
                self.assertEqual(process.wait(timeout=12), 143)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()


class RendererBackpressureTests(unittest.TestCase):
    def run_pipeline(self, renderer_body, timeout=15):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            renderer = run / 'renderer.py'
            renderer.write_text(renderer_body)
            agent = run / 'agent.py'
            agent.write_text('import os,sys\nfrom pathlib import Path\n'
                             + 'Path(' + repr(str(run / 'agent.pid')) + ').write_text(str(os.getpid()))\n'
                             + 'sys.stdout.buffer.write(b"x" * (2 * 1024 * 1024))\nsys.exit(7)\n')
            command = [sys.executable, str(ROOT / 'frontend-comparison/scripts/tools/run_agent_stream.py'),
                       '--stream', str(run / 'stream'), '--renderer', str(renderer), '--', sys.executable, str(agent)]
            process = subprocess.Popen(command, start_new_session=True, stderr=subprocess.PIPE)
            try:
                _, errors = process.communicate(timeout=timeout)
                self.assertEqual(process.returncode, 7, errors.decode())
                self.assertEqual((run / 'stream').read_bytes(), b'x' * (2 * 1024 * 1024))
                return errors.decode(), (run / 'rendered').read_bytes() if (run / 'rendered').exists() else None
            finally:
                if process.poll() is None:
                    # Only the fixture-owned groups, whose IDs were created above.
                    if (run / 'agent.pid').exists():
                        try: os.killpg(int((run / 'agent.pid').read_text()), signal.SIGKILL)
                        except ProcessLookupError: pass
                    os.killpg(process.pid, signal.SIGKILL)
                    process.communicate(timeout=5)

    def test_stalled_renderer_cannot_block_evidence_or_agent_completion(self):
        errors, _ = self.run_pipeline('import time\ntime.sleep(100)\n')
        self.assertIn('renderer', errors)

    def test_normal_renderer_receives_the_complete_stream(self):
        errors, rendered = self.run_pipeline(
            'import sys\nfrom pathlib import Path\n'
            'Path(__file__).with_name("rendered").write_bytes(sys.stdin.buffer.read())\n')
        self.assertEqual(errors, '')
        self.assertEqual(rendered, b'x' * (2 * 1024 * 1024))

    def test_slow_starting_renderer_is_not_mistaken_for_a_stall(self):
        errors, rendered = self.run_pipeline(
            'import sys,time\nfrom pathlib import Path\n'
            'time.sleep(2)\n'
            'Path(__file__).with_name("rendered").write_bytes(sys.stdin.buffer.read())\n')
        self.assertEqual(errors, '')
        self.assertEqual(rendered, b'x' * (2 * 1024 * 1024))
