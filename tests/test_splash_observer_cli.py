import importlib.util
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/benchmark/collect_agent_speed.py'
spec = importlib.util.spec_from_file_location('observer_cli', SCRIPT)
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


class SplashObserverCLITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.args = [sys.executable, str(SCRIPT), '--runtime', 'splash', '--run-id', 'fixture',
                     '--run-root', str(self.root / 'runs'), '--output', str(self.root / 'data'),
                     '--splash-state-dir', str(self.root / 'empty-state')]

    def test_one_shot_resume_requires_explicit_flag(self):
        first = subprocess.run(self.args, capture_output=True, text=True)
        self.assertEqual(first.returncode, 0, first.stderr)
        owner = json.loads((self.root / 'runs/fixture/observer.json').read_text())
        self.assertEqual(owner['status'], 'complete')
        self.assertEqual(subprocess.run(self.args, capture_output=True).returncode, 2)
        resumed = subprocess.run(self.args + ['--resume'], capture_output=True, text=True)
        self.assertEqual(resumed.returncode, 0, resumed.stderr)

    def test_watch_single_owner_and_stop_without_model(self):
        process = subprocess.Popen(self.args + ['--watch', '--interval', '0.5'],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.addCleanup(lambda: process.poll() is None and process.kill())
        deadline = time.monotonic() + 5
        owner_path = self.root / 'runs/fixture/observer.json'
        while not owner_path.exists() and time.monotonic() < deadline:
            time.sleep(.03)
        duplicate = subprocess.run(self.args + ['--resume'], capture_output=True, text=True)
        self.assertEqual(duplicate.returncode, 2, duplicate.stderr)
        stopped = subprocess.run(self.args + ['--stop'], capture_output=True, text=True)
        self.assertEqual(stopped.returncode, 0, stopped.stderr)
        self.assertEqual(json.loads(stopped.stdout)['status'], 'stopped')
        self.assertEqual(process.wait(timeout=5), 0)
        process.stderr.close()
        self.assertEqual(json.loads(owner_path.read_text())['status'], 'stopped')

    def test_stop_rejects_malformed_and_foreign_owners(self):
        run = self.root / 'fixture'
        run.mkdir()
        for pid in (0, -1, True):
            (run / 'observer.json').write_text(json.dumps({'runtime': 'splash', 'pid': pid}))
            with patch.object(cli.os, 'kill') as kill:
                self.assertEqual(cli._stop_splash_observer(run)['status'], 'not_running')
                kill.assert_not_called()
        owner = {'runtime': 'splash', 'run_id': 'fixture', 'pid': 123, 'process_started_at': 'stamp'}
        (run / 'observer.json').write_text(json.dumps(owner))
        with patch.object(cli, '_observer_stamp', return_value='stamp'), \
             patch.object(cli.subprocess, 'check_output', return_value='python server.server model'), \
             patch.object(cli.os, 'kill') as kill:
            with self.assertRaises(RuntimeError):
                cli._stop_splash_observer(run)
            kill.assert_not_called()

    def test_legacy_mlx_interval_and_splash_flags_remain_guarded(self):
        result = subprocess.run([sys.executable, str(SCRIPT), '--run-id', 'fixture',
                                 '--output', str(self.root), '--interval', '2'], capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn(b'interval must be at least 10', result.stderr)


if __name__ == '__main__':
    unittest.main()
