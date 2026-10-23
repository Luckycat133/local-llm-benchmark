"""Pure fake runtime contract checks: no MLX, server, or model loading."""
import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
import tempfile
import json
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/benchmark'))
import q8_optiq_server as adapter


class ContractTests(unittest.TestCase):
    def make(self):
        engine = SimpleNamespace(_attach_runtime=lambda model, tokenizer, model_path: None)
        attach_calls = []
        load_calls = []
        def attach(model, tokenizer, model_path, *, mtp=True, contract=None):
            attach_calls.append((model, tokenizer, model_path, mtp, contract))
            return SimpleNamespace(mtp_enabled=True)
        def load(model_path, *, mtp=True, contract=None, **kwargs):
            load_calls.append((model_path, mtp, contract))
            return SimpleNamespace(mtp_enabled=True)
        runtime = SimpleNamespace(attach=attach, load=load)
        adapter.install_explicit_contract(engine, runtime, SimpleNamespace, Path('/test/reference'), version='0.5.19')
        return engine, runtime, attach_calls, load_calls

    def test_attach_reuses_loaded_trunk_with_exact_donor_contract(self):
        engine, _, calls, _ = self.make()
        model = object()
        engine._attach_runtime(model, 'tokenizer', '/test/reference')
        self.assertIs(calls[0][0], model)
        self.assertTrue(calls[0][3])
        self.assertEqual(vars(calls[0][4]), adapter.CONTRACT)

    def test_attach_failure_is_not_silently_downgraded(self):
        engine, runtime, _, _ = self.make()
        runtime.attach = Mock(side_effect=ValueError('bad head'))
        with self.assertRaisesRegex(ValueError, 'bad head'):
            engine._attach_runtime(object(), object(), '/test/reference')
        self.assertEqual(runtime.attach.call_count, 1)

    def test_no_ar_fallback_or_model_switch(self):
        engine, runtime, _, _ = self.make()
        with self.assertRaisesRegex(RuntimeError, 'AR fallback'):
            runtime.load('/test/reference', mtp=False)
        with self.assertRaisesRegex(RuntimeError, 'silent switch'):
            engine._attach_runtime(None, None, '/other/model')

    def test_standalone_load_also_gets_explicit_contract(self):
        _, runtime, _, calls = self.make()
        runtime.load('/test/reference')
        self.assertEqual(vars(calls[0][2]), adapter.CONTRACT)

    def test_base_identity_attach_redirects_head_not_loaded_model(self):
        engine, _, calls, _ = self.make()
        model = object()
        engine._attach_runtime(model, 'tokenizer', str(adapter.APPROVED_BASE))
        self.assertIs(calls[0][0], model)
        self.assertEqual(calls[0][2], '/test/reference')
        self.assertEqual(vars(calls[0][4]), adapter.CONTRACT)

    def test_base_identity_standalone_load_redirects_to_reference(self):
        _, runtime, _, calls = self.make()
        runtime.load(str(adapter.APPROVED_BASE))
        self.assertEqual(calls[0][0], '/test/reference')
        self.assertTrue(calls[0][1])
        self.assertEqual(vars(calls[0][2]), adapter.CONTRACT)

    def test_missing_head_fails_closed(self):
        engine, runtime, _, _ = self.make()
        runtime.attach = Mock(return_value=SimpleNamespace(mtp_enabled=False))
        with self.assertRaisesRegex(RuntimeError, 'not attached'):
            engine._attach_runtime(None, None, '/test/reference')

    def test_version_guard(self):
        with self.assertRaisesRegex(RuntimeError, '0.5.19'):
            adapter.install_explicit_contract(SimpleNamespace(), SimpleNamespace(), SimpleNamespace,
                                              Path('/test/reference'), version='0.5.20')

    def reference_fixture(self, directory):
        base, donor_root = directory / 'q8', directory / 'q4'
        base.mkdir()
        (donor_root / 'optiq').mkdir(parents=True)
        config = {'text_config': {'hidden_size': 512, 'vocab_size': 100},
                  'quantization': {'bits': 8}}
        (base / 'config.json').write_text(json.dumps(config))
        (base / 'model.safetensors').write_bytes(b'original-q8')
        (donor_root / 'config.json').write_text(json.dumps({**config, 'quantization': {'bits': 4}}))
        donor = donor_root / 'optiq/mtp.safetensors'
        donor.write_bytes(b'approved-test-head')
        return base, donor

    def test_reference_keeps_q8_config_and_weights_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            base, donor = self.reference_fixture(directory)
            before = (base / 'config.json').read_bytes()
            reference = directory / 'reference'
            with patch.object(adapter, 'APPROVED_BASE', base), patch.object(adapter, 'APPROVED_DONOR', donor), \
                 patch.object(adapter, 'DONOR_SHA256', adapter.sha256(donor)), \
                 patch.object(adapter, 'DONOR_BYTES', donor.stat().st_size):
                adapter.prepare_reference(reference)
            self.assertTrue((reference / 'config.json').is_symlink())
            self.assertEqual((reference / 'config.json').read_bytes(), before)
            self.assertEqual((base / 'config.json').read_bytes(), before)
            self.assertEqual((reference / 'optiq/mtp.safetensors').resolve(), donor.resolve())
            self.assertFalse((reference / 'optiq/optiq_vision.safetensors').exists())

    def test_wrong_donor_hash_fails_before_reference_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            base, donor = self.reference_fixture(directory)
            reference = directory / 'reference'
            with patch.object(adapter, 'APPROVED_BASE', base), patch.object(adapter, 'APPROVED_DONOR', donor), \
                 patch.object(adapter, 'DONOR_BYTES', donor.stat().st_size):
                with self.assertRaisesRegex(RuntimeError, 'SHA256 mismatch'):
                    adapter.prepare_reference(reference)
            self.assertFalse(reference.exists())

    def test_clean_resume_reuses_reference_without_rewriting_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            base, donor = self.reference_fixture(directory)
            reference = directory / 'reference'
            with patch.object(adapter, 'APPROVED_BASE', base), patch.object(adapter, 'APPROVED_DONOR', donor), \
                 patch.object(adapter, 'DONOR_SHA256', adapter.sha256(donor)), \
                 patch.object(adapter, 'DONOR_BYTES', donor.stat().st_size):
                first = adapter.prepare_reference(reference)
                evidence = directory / 'q8-http-model-reference.json'
                before, modified = evidence.read_bytes(), evidence.stat().st_mtime_ns
                self.assertEqual(adapter.prepare_reference(reference), first)
                self.assertEqual(evidence.read_bytes(), before)
                self.assertEqual(evidence.stat().st_mtime_ns, modified)

    def test_modified_reference_or_saved_identity_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            base, donor = self.reference_fixture(directory)
            reference = directory / 'reference'
            with patch.object(adapter, 'APPROVED_BASE', base), patch.object(adapter, 'APPROVED_DONOR', donor), \
                 patch.object(adapter, 'DONOR_SHA256', adapter.sha256(donor)), \
                 patch.object(adapter, 'DONOR_BYTES', donor.stat().st_size):
                adapter.prepare_reference(reference)
                linked = reference / 'config.json'
                linked.unlink()
                linked.symlink_to(donor.parent.parent / 'config.json')
                with self.assertRaisesRegex(RuntimeError, 'link changed'):
                    adapter.prepare_reference(reference)
                linked.unlink()
                linked.symlink_to(base / 'config.json')
                evidence = directory / 'q8-http-model-reference.json'
                content = json.loads(evidence.read_text())
                content['base_config_sha256'] = 'tampered'
                evidence.write_text(json.dumps(content))
                with self.assertRaisesRegex(RuntimeError, 'identities changed'):
                    adapter.prepare_reference(reference)

    def test_extra_donor_config_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            base, donor = self.reference_fixture(directory)
            reference = directory / 'reference'
            with patch.object(adapter, 'APPROVED_BASE', base), patch.object(adapter, 'APPROVED_DONOR', donor), \
                 patch.object(adapter, 'DONOR_SHA256', adapter.sha256(donor)), \
                 patch.object(adapter, 'DONOR_BYTES', donor.stat().st_size):
                adapter.prepare_reference(reference)
                (reference / 'optiq/config.json').write_text('{}')
                with self.assertRaisesRegex(RuntimeError, 'unexpected donor/config'):
                    adapter.prepare_reference(reference)


if __name__ == '__main__':
    unittest.main()
