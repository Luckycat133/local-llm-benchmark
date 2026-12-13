"""Local fixtures only. Exercise the real lock, subprocess and event interfaces."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts.benchmark import serial_handoff as handoff


class HandoffTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.plan = self.root / "plan.json"
        self.folder = self.root / "queue"
        self.lock = self.root / "gpu.lock"
        self.started = self.root / "started"
        self.stdout = io.StringIO()
        # Base environment has no psutil. Keep actual process tests below separate.
        if handoff.psutil is None:
            fake = patch.object(handoff, "birth", return_value=1.0)
            fake.start()
            self.addCleanup(fake.stop)

    def stage(self, name, code=0, receipt=True):
        path = self.root / f"{name}.json"
        source = f"open({str(self.started)!r}, 'a').write({name!r})\n"
        if receipt:
            source += f"""open({str(path)!r}, 'w').write('{{"status":"ready"}}')\n"""
        source += f"raise SystemExit({code})"
        return {"id": name, "run": [sys.executable, "-c", source],
                "receipt": str(path), "expect": {"status": "ready"}}

    def execute(self, stages, resume=False, paused=False):
        self.plan.write_text(json.dumps(stages))
        with contextlib.redirect_stdout(self.stdout):
            return handoff.run(self.plan, self.folder, self.lock, resume, [1] if paused else [])

    def test_only_unfinished_and_deduplicated(self):
        stages = [self.stage("a"), self.stage("b"), self.stage("c")]
        done = Path(stages[0]["receipt"])
        done.write_text('{"status": "ready", "unused":"private"}')
        before = done.stat().st_mtime_ns
        self.assertEqual(0, self.execute(stages))
        self.assertEqual(0, self.execute(stages, resume=True))
        self.assertEqual("bc", self.started.read_text())
        self.assertEqual(before, done.stat().st_mtime_ns)
        self.assertEqual({"event": "review_pending"}, json.loads(self.stdout.getvalue()))
        self.assertNotIn("private", (self.folder / "events.jsonl").read_text())
        with self.assertRaisesRegex(ValueError, "changed_plan"):
            self.execute(stages[:-1], resume=True)

    def test_completed_receipt_cannot_disappear_on_resume(self):
        stages = [self.stage("a")]
        self.assertEqual(0, self.execute(stages))
        Path(stages[0]["receipt"]).unlink()
        with self.assertRaisesRegex(ValueError, "changed_receipt"):
            self.execute(stages, resume=True)
        self.assertEqual("a", self.started.read_text())

    def test_failure_resume_requires_explicit_command(self):
        failing = self.stage("b", 130, False)
        failing["resume"] = self.stage("retry")["run"]
        failing["receipt"] = str(self.root / "retry.json")
        stages = [self.stage("a"), failing, self.stage("c")]
        self.assertEqual(1, self.execute(stages))
        self.assertEqual("interrupted", json.loads(self.stdout.getvalue())["event"])
        self.assertEqual("ab", self.started.read_text())
        self.assertEqual(0, self.execute(stages, resume=True))
        self.assertEqual("abretryc", self.started.read_text())
        self.assertTrue((self.folder / "b-1.log").exists())
        self.assertTrue((self.folder / "b-2.log").exists())

    def test_missing_receipt_and_nonzero_exit(self):
        stages = [self.stage("missing", 0, False), self.stage("later")]
        self.assertEqual(1, self.execute(stages))
        self.assertEqual("missing", self.started.read_text())
        with self.assertRaisesRegex(ValueError, "inspect_before_resume"):
            self.execute(stages, resume=True)

    def test_contradictory_receipt(self):
        stages = [self.stage("bad", 1), self.stage("later")]
        self.assertEqual(1, self.execute(stages))
        with self.assertRaisesRegex(ValueError, "exit_receipt_conflict"):
            self.execute(stages, resume=True)
        self.assertEqual("bad", self.started.read_text())

    def test_busy_or_paused(self):
        stages = [self.stage("first")]
        with handoff.locked(self.lock):
            with self.assertRaises(BlockingIOError):
                self.execute(stages)
        self.assertEqual(130, self.execute(stages, paused=True))
        self.assertFalse(self.started.exists())
        self.assertEqual(0, self.execute(stages, resume=True))

    def test_bad_receipt_does_not_trigger_replay(self):
        stage = self.stage("bad")
        Path(stage["receipt"]).write_text("{")
        with self.assertRaises(json.JSONDecodeError):
            self.execute([stage])
        self.assertFalse(self.started.exists())

    def test_no_private_arguments_in_launch_failure(self):
        stage = self.stage("bad")
        stage["run"] = [str(self.root / "private-executable")]
        self.assertEqual(1, self.execute([stage, self.stage("later")]))
        self.assertEqual("launch_failed", json.loads(self.stdout.getvalue())["event"])
        self.assertNotIn("private", self.stdout.getvalue())
        self.assertFalse(self.started.exists())

    def test_wrong_birth(self):
        with patch.object(handoff, "birth", return_value=2.0):
            self.assertEqual("original_absent", handoff.observe(os.getpid(), 1.0))

    @unittest.skipUnless(handoff.psutil, "requires psutil")
    def test_proc_system_error(self):
        with patch.object(handoff.psutil, "Process", side_effect=SystemError("proc_cmdline")):
            with self.assertRaisesRegex(RuntimeError, "identity_unavailable"):
                handoff.birth(os.getpid())

    @unittest.skipUnless(handoff.psutil, "requires psutil")
    def test_kernel_exit(self):
        with subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.4)"]) as child:
            started = handoff.birth(child.pid)
            self.assertEqual("process_exited", handoff.observe(child.pid, started))
            self.assertEqual(0, child.wait())
            self.assertEqual("original_absent", handoff.observe(child.pid, started))
