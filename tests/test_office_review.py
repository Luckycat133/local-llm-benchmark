import json
from io import BytesIO
from unittest.mock import patch
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from scripts.benchmark.office_review import classic, guest, mailbox, media, workspace


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def put(self, key, *rows):
        path = self.root / key
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        return path

    def test_stage_requires_digest_and_disjoint_new_destination(self):
        inp = self.root / "data"
        inp.mkdir()
        src = self.put("data/doc", {"private": True})
        self.put("data/excluded", {})
        manifest = self.put("manifest", [{"path": "doc", "sha256": workspace.digest(src)}])
        staged = self.root / "staged"
        workspace.materialize(inp, manifest, staged)
        self.assertEqual(list(staged.iterdir()), [staged / "doc"])
        self.assertFalse((staged / "doc").samefile(src))
        with self.assertRaises(FileExistsError):
            workspace.materialize(inp, manifest, staged)
        with self.assertRaises(ValueError):
            workspace.materialize(inp, manifest, inp / "copy")
        src.write_text("changed")
        with self.assertRaises(ValueError):
            workspace.materialize(inp, manifest)

    def test_reject_link_and_escape(self):
        (self.root / "link").symlink_to(self.root)
        for name in ("../doc", "a/../doc", "link/doc", "/doc"):
            with self.assertRaises(ValueError):
                workspace.checked_path(self.root, name)

    def test_gate(self):
        ident = ("com.apple.mail", 11, 209.5, 21)
        gate = mailbox.InboxGate(ident)
        win = dict(window_id=21, pid=11, title="Inbox", is_on_screen=True, layer=0)
        def snap():
            gate.snapshot(ident, [win], {"a": True, "b": False, "c": None}, ["d"])
        for name, args in [("click", {"element_token": "b"}), ("click", {"element_token": "c"}),
                           ("click", {"element_token": "a", "count": 2}),
                           ("scroll", {"element_token": "a", "direction": "up"}),
                           ("type", {"element_token": "a"})]:
            snap()
            with self.assertRaises(ValueError):
                gate.authorize(ident, name, args)
        snap()
        args = {"element_token": "a"}
        self.assertEqual(gate.authorize(ident, "click", args)["count"], 1)
        with self.assertRaises(ValueError):
            gate.authorize(ident, "click", args)
        snap()
        with self.assertRaises(ValueError):
            gate.authorize(("com.apple.mail", 11, 211, 21), "click", args)
        with self.assertRaises(ValueError):
            gate.snapshot(ident, [win, win], {}, [])

    def test_mail_redaction(self):
        before = self.put("before", [{"id": "sensitive", "read": False}])
        after = self.put("after", [{"id": "sensitive", "read": True}])
        def call(name):
            return {"request": {"method": "tools/call", "params": {"name": name}},
                    "response": {"result": {"content": [{"text": "sensitive"}]}}}
        log = self.put("log", call("get_window_state"), call("sensitive"))
        run = subprocess.run([sys.executable, "-m", "scripts.benchmark.office_review",
                              "mail", log, before, after], capture_output=True, text=True)
        self.assertEqual(run.returncode, 2)
        self.assertNotIn("sensitive", run.stdout + run.stderr)
        report = json.loads(run.stdout)
        self.assertEqual(report["outside_allowlist"], 1)
        self.assertEqual(report["read_state_changes"], 1)

    def test_overlap(self):
        shared = "abcdefghijklmnopqrstuvwxyz"
        row = dict(doc_id="private", text="ＡＢＣ，" + shared[3:])
        train = self.put("train", row, row, dict(doc_id="private", text="other"))
        held = self.put("held", dict(doc_id="evaluation", text="xyz" + shared.upper()[:3] + shared[3:]))
        report = classic.audit([train], [held])
        self.assertEqual(report["longest_ge24"], 26)
        self.assertEqual(report["id_text_conflicts"], 1)
        self.assertEqual(report["repeated_ids"], 2)
        self.assertEqual(report["pairs_ge"]["24"], 1)

    @unittest.skipUnless(sys.platform == "darwin", "macOS ICU")
    def test_icu(self):
        conv, close = classic.apple_icu()
        try:
            self.assertEqual(conv("漢詩龍國開頭"), "汉诗龙国开头")
        finally:
            close()

    def test_media(self):
        one = dict(file="a", bytes=100, frames=b"x"*16, audio=[b"1"], format=(12, 12, "rgb24"))
        two = dict(one, file="b", frames=b"y"*16 + one["frames"], audio=[b"2"])
        self.assertEqual(media.compare([one] * 3)["duplicate_bytes"], 200)
        pair = media.compare([two, one])["pairs"][0]
        self.assertEqual((pair["video"], pair["offset_frames"]), ("part", 1))
        self.assertFalse(pair["whole_audio_packets_equal"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "optional media tools")
    def test_generated_stream(self):
        video = self.root / "tiny.mkv"
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i",
                        "color=size=16x16:duration=0.2:rate=10", "-f", "lavfi", "-i",
                        "sine=duration=0.2", "-c:v", "ffv1", "-c:a", "pcm_s16le", video], check=True)
        report = media.stream_hashes(video)
        self.assertEqual(len(report["frames"]), 32)
        self.assertEqual(len(report["audio"]), 1)


class GuestTests(unittest.TestCase):
    def test_isolation(self):
        facts = dict(uid=1000, cwd="/work", empty=True, interfaces=["lo"],
                     capabilities=0, env={}, exposed=False)
        guest.validate_guest(**facts)
        for changed in (dict(uid=0), dict(empty=False), dict(interfaces=["lo", "eth0"]),
                        dict(capabilities=1), dict(env={"HTTPS_PROXY": ""}), dict(exposed=True)):
            with self.assertRaises(ValueError):
                guest.validate_guest(**(facts | changed))

    @patch.object(guest.http.client, "HTTPConnection")
    def test_both_routes_and_streaming(self, connect):
        response = connect.return_value.getresponse.return_value
        response.status = 200
        response.length = 0
        raw = b'{"model":"fixture","messages":[{"role":"user","content":"test"}]}'
        headers = {"Authorization": "sensitive", "Cookie": "sensitive", "x-api-key": "sensitive",
                   "anthropic-beta": "tools-1"}
        for path, mime in zip(guest.ENDPOINTS, ["text/event-stream", "application/json"]):
            response.getheader.return_value = mime + "; charset=utf-8"
            response.read1.side_effect = [b"abc", b"def", b""]
            frame = guest.request_frame(path, raw, headers)
            wire = json.dumps(frame, separators=(",", ":")).encode() + b"\n"
            self.assertNotIn(b"sensitive", wire)
            out = BytesIO()
            guest.serve(BytesIO(wire), out, port=9001, model="fixture")
            connect.assert_called_with("127.0.0.1", 9001, timeout=None)
            connect.return_value.request.assert_called_with("POST", path, body=raw,
                headers={"Content-Type": "application/json", "anthropic-version": "2023-06-01",
                         "anthropic-beta": "tools-1"})
            chunks, sent = [], BytesIO()
            guest.exchange(BytesIO(out.getvalue()), sent, path, raw, headers,
                           lambda *args: chunks.append(args), chunks.append)
            self.assertEqual(chunks, [(200, mime), b"abc", b"def"])
            self.assertEqual(sent.getvalue(), wire)

    @patch.object(guest.http.client, "HTTPConnection")
    def test_untrusted_routes_fail_closed(self, connect):
        frame = guest.request_frame("/v1/messages", b'{"model":"fixture","messages":[{}]}', {})
        for change in (dict(path="//host/v1/messages"), dict(path="/v1/messages?query"),
                       dict(kind="mail"), dict(port=9999), dict(beta="x\r\ny"), dict(body="!")):
            with self.assertRaises(ValueError):
                guest.route(frame | change, BytesIO(), port=9001, model="fixture")
        with self.assertRaises(ValueError):
            guest.route(frame, BytesIO(), port=9001, model="other")
        connect.assert_not_called()
        response = connect.return_value.getresponse.return_value
        response.getheader.return_value = "application/json"
        response.status = 302
        with self.assertRaises(ValueError):
            guest.route(frame, BytesIO(), port=9001, model="fixture")
        connect.return_value.close.assert_called_once()
        with self.assertRaises(ValueError):
            guest.exchange(BytesIO(b'{"code":200,"mime":"application/json"}\n'), BytesIO(),
                           "/v1/messages", b"{}", {}, lambda *_: None, lambda _: None)


if __name__ == "__main__":
    unittest.main()
