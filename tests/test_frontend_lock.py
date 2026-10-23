import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('lock', Path(__file__).resolve().parents[1] / 'frontend-comparison/scripts/tools/frontend_lock.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class LockTests(unittest.TestCase):
    def test_live_owner_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            lock = Path(directory) / 'exclusive'
            lock.mkdir()
            (lock / 'owner.txt').write_text(f'pid={os.getpid()} task=t started=now')
            with self.assertRaises(RuntimeError):
                module.acquire(lock)
            self.assertTrue((lock / 'owner.txt').exists())

    def test_dead_owner_evidence_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            lock = Path(directory) / 'exclusive'
            lock.mkdir()
            text = 'pid=99999999 task=t started=now'
            (lock / 'owner.txt').write_text(text)
            module.acquire(lock)
            archives = list(Path(directory).glob('stale-*'))
            self.assertEqual(len(archives), 1)
            self.assertEqual((archives[0] / 'owner.txt').read_text(), text)
