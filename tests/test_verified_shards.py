"""Synthetic bytes only. Never contact a network service or an installed model."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.benchmark import verified_shards as shards


class FakeResponse(io.BytesIO):
    def __init__(self, body, span, code=206):
        super().__init__(body)
        self.status = code
        self.headers = {"Content-Range": span}

    def geturl(self):
        return "https://example.invalid/file"


class VerifiedShardsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.library = Path(tmp.name)
        self.item = dict(name="test.safetensors", bytes=6, sha256=hashlib.sha256(b"abcdef").hexdigest())
        self.model = dict(repo="example/model", revision="a" * 40, directory="model", files=[self.item])
        self.manifest = self.library / "plan.json"
        self.manifest.write_text(json.dumps([self.model]))
        stub = patch.object(shards.urllib.request, "urlopen")
        self.request = stub.start()
        self.addCleanup(stub.stop)

    def invoke(self, *opts):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            shards.main(["--manifest", str(self.manifest), "--library", str(self.library), *opts])
        return json.loads(output.getvalue())

    def test_default_plan_read_only(self):
        self.assertEqual("offline_plan", self.invoke()["action"])
        self.assertEqual([self.manifest], list(self.library.iterdir()))
        self.request.assert_not_called()

    def test_bad_manifest(self):
        for update in [{"revision": "main"}, {"directory": ".."}, {"repo": "unsafe/../repo"},
                       {"files": [{**self.item, "name": "../file"}]}, {"files": [self.item, self.item]},
                       {"files": [{**self.item, "name": "test-1-of-2.gguf"}]},
                       {"files": [{**self.item, "sha256": None, "blobId": "c" * 40}]}]:
            with self.subTest(update=update), self.assertRaises(ValueError):
                shards.models({**self.model, **update})

    def test_interrupted_resume_and_verify(self):
        self.request.side_effect = [FakeResponse(b"ab", "bytes 0-5/6"), FakeResponse(b"cdef", "bytes 2-5/6")]
        with self.assertRaisesRegex(ValueError, "incomplete range"):
            self.invoke("--download")
        self.assertFalse((self.library / "model").exists())
        self.assertEqual(6, self.invoke("--download")["total_bytes"])
        self.assertEqual("bytes=2-5", self.request.call_args.args[0].get_header("Range"))
        self.assertTrue(self.invoke("--verify")["complete"])
        self.assertTrue(self.invoke("--download")["complete"])
        self.assertEqual(2, self.request.call_count)
        self.assertTrue((self.library / "model/acquisition.json").is_file())

    def test_bad_range_and_hash(self):
        self.request.side_effect = [FakeResponse(b"abcdef", "bytes 1-6/7"),
                                    FakeResponse(b"broken", "bytes 0-5/6")]
        for reason in ("Content-Range", "hash mismatch"):
            with self.assertRaisesRegex(ValueError, reason):
                self.invoke("--download")
            self.assertFalse((self.library / "model").exists())

    def test_no_implicit_replacement(self):
        old = self.library / "model" / self.item["name"]
        old.parent.mkdir()
        old.write_bytes(b"broken")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            self.invoke("--download")
        self.assertEqual(b"broken", old.read_bytes())
        self.request.assert_not_called()

    def test_git_blob(self):
        self.model["files"].append(dict(name="config.json", bytes=2,
                                        blobId=hashlib.sha1(b"blob 2\0{}").hexdigest()))
        self.request.side_effect = [FakeResponse(b"abcdef", "bytes 0-5/6"), FakeResponse(b"{}", None, 200)]
        result = shards.process(shards.models(self.model)[0], self.library, True)
        self.assertEqual(hashlib.sha256(b"{}").hexdigest(), result["metadata_sha256"]["config.json"])

    def test_ignore_range_only_allowed_for_complete_response(self):
        self.request.return_value = FakeResponse(b"abcdef", None, 200)
        with patch.object(shards, "STEP", 3), self.assertRaisesRegex(ValueError, "range request ignored"):
            self.invoke("--download")
        self.assertFalse((self.library / "model").exists())

    def test_linked_destination(self):
        (self.library / "model").symlink_to(self.library)
        with self.assertRaisesRegex(ValueError, "linked destination"):
            self.invoke("--download")
        self.request.assert_not_called()
