"""Real OptiQ loop with fake logits/cache: no model load or inference."""
import os
import sys
from pathlib import Path
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts/benchmark'))
try:
    import mlx.core as mx
    from optiq.runtime import engine
    from optiq.runtime.mtp import gdn_capture, cache_state
except ModuleNotFoundError:
    if sys.platform == 'darwin':
        try:
            import pytest
            pytest.skip('mlx/optiq not available in this environment', allow_module_level=True)
        except ImportError:
            raise unittest.SkipTest('mlx/optiq not available in this environment') from None
    raise unittest.SkipTest('mlx/optiq requires Apple Silicon / macOS') from None
from q4_optiq_server import install_engine_mtp_commit


class KV:
    def __init__(self):
        self.offset=100
        self.trims=[]
    def is_trimmable(self):
        return True
    def trim(self,n):
        self.trims.append(n)
        self.offset-=n
        return n


class CommitTests(unittest.TestCase):
    def run_rejection(self, loop):
        kv=KV()
        fake=engine.OptiqEngine.__new__(engine.OptiqEngine)
        fake._model=object()
        fake._mtp_draft=lambda *args: (mx.zeros((1,1,3)),mx.zeros((1,1,1)))
        def verify(*args,**kwargs):
            kv.offset+=2
            return mx.zeros((1,2,3)),mx.zeros((1,2,1)),{}
        with patch.object(engine,'_sample_with_dist',return_value=(0,None)), \
             patch.object(engine,'_verify_speculative',return_value=(False,2)), \
             patch.object(cache_state,'snapshot_untrimmable_cache',return_value=[]), \
             patch.object(gdn_capture,'forward_with_gdn_capture',side_effect=verify):
            output=list(loop(fake,[kv],mx.zeros((1,1,1)),1,1,1,0,{99},engine.GenStats(prompt_tokens=100)))
        self.assertEqual(output,[(2,False)])
        return kv

    def test_reject_commits_one_token_and_trims_once(self):
        original=engine.OptiqEngine._mtp_loop_iter
        try:
            bad=self.run_rejection(original)
            self.assertEqual(bad.offset,100)
            self.assertEqual(bad.trims,[1,1])
            with patch.dict(os.environ, {'OPTIQ_ALLOW_UNSAFE_MTP_EXEC': '0'}):
                install_engine_mtp_commit(engine.OptiqEngine)
                self.assertIs(engine.OptiqEngine._mtp_loop_iter, original)
            with patch.dict(os.environ, {'OPTIQ_ALLOW_UNSAFE_MTP_EXEC': '1'}):
                install_engine_mtp_commit(engine.OptiqEngine)
                good=self.run_rejection(engine.OptiqEngine._mtp_loop_iter)
                self.assertEqual(good.offset,101)
                self.assertEqual(good.trims,[1])
                install_engine_mtp_commit(engine.OptiqEngine)
                again=self.run_rejection(engine.OptiqEngine._mtp_loop_iter)
                self.assertEqual(again.offset,101)
        finally:
            engine.OptiqEngine._mtp_loop_iter=original


if __name__=='__main__':
    unittest.main()
