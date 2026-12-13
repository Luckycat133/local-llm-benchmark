import json
import os
import signal
import tempfile
import threading
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts.benchmark.native_frontend_eval import (
    PROJECTS,
    CaptureProxy,
    build_project_prompt,
    clean_environment,
    cleanup_preview_processes,
    resolve_seed_dir,
)


class NativeFrontendTests(unittest.TestCase):
    def test_preview_cleanup_requires_exact_cwd_and_unchanged_process_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            workspace = Path(temp) / "case"
            workspace.mkdir()
            counts = {}
            reused = False

            def run(argv, **_kwargs):
                if argv[:2] == ["ps", "-axo"]:
                    return SimpleNamespace(
                        stdout="101 node vite preview\n102 node vite preview\n"
                    )
                pid = int(argv[argv.index("-p") + 1])
                if argv[0] == "lsof":
                    cwd = workspace if pid == 101 else Path(temp) / "unrelated"
                    return SimpleNamespace(stdout=f"p{pid}\nn{cwd}\n")
                counts[pid] = counts.get(pid, 0) + 1
                identity = (
                    "new-owner" if reused and counts[pid] > 1 else "original-owner"
                )
                return SimpleNamespace(stdout=f"{pid} {identity} node\n")

            with (
                patch(
                    "scripts.benchmark.native_frontend_eval.subprocess.run",
                    side_effect=run,
                ),
                patch("scripts.benchmark.native_frontend_eval.os.kill") as kill,
            ):
                cleanup_preview_processes(workspace, Path(temp))
                kill.assert_called_once_with(101, signal.SIGTERM)
                kill.reset_mock()
                counts.clear()
                reused = True
                cleanup_preview_processes(workspace, Path(temp))
                kill.assert_not_called()

    def test_clean_environment_excludes_user_customizations_and_credentials(self):
        with patch.dict(
            os.environ,
            {
                "ANTHROPIC_API_KEY": "secret",
                "CLAUDE_CODE_SIMPLE": "1",
                "HTTP_PROXY": "private",
                "CLAUDE_PLUGIN_ROOT": "private",
            },
            clear=False,
        ):
            env = clean_environment(
                Path("/tmp/isolated"), "http://127.0.0.1:1234", "local/model"
            )
        for name in (
            "ANTHROPIC_API_KEY",
            "CLAUDE_CODE_SIMPLE",
            "HTTP_PROXY",
            "CLAUDE_PLUGIN_ROOT",
        ):
            self.assertNotIn(name, env)
        self.assertEqual(env["CLAUDE_CODE_SAFE_MODE"], "1")
        self.assertEqual(env["ANTHROPIC_MODEL"], "local/model")
        self.assertEqual(len(PROJECTS), 7)
        self.assertNotIn("03-energy-dashboard", PROJECTS)

    def test_proxy_preserves_native_terminal_and_does_not_log_auth_headers(self):
        class Upstream(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"metrics":{}}')

            def do_POST(self):
                self.rfile.read(int(self.headers.get("Content-Length", "0")))
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for row in [
                    {
                        "type": "content_block_delta",
                        "delta": {"type": "text_delta", "text": "hello"},
                    },
                    {
                        "type": "message_delta",
                        "usage": {"output_tokens": 10},
                        "timings": {"prompt_n": 20},
                    },
                    {"type": "message_stop"},
                ]:
                    self.wfile.write(b"data: " + json.dumps(row).encode() + b"\n\n")
                    self.wfile.flush()

        server = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                proxy = CaptureProxy(
                    f"http://127.0.0.1:{server.server_port}",
                    root,
                    required_tools=("Bash", "Read", "Write", "Edit", "Glob", "Grep"),
                )
                base = proxy.start()
                try:
                    missing_write = urllib.request.Request(
                        base + "/v1/messages",
                        data=b'{"tools":[{"name":"Bash"},{"name":"Read"}]}',
                        headers={"Content-Type": "application/json"},
                    )
                    with self.assertRaises(urllib.error.HTTPError) as caught:
                        urllib.request.urlopen(missing_write, timeout=5)
                    self.assertEqual(caught.exception.code, 422)
                    self.assertFalse((root / "request-00001.response.raw").exists())
                    request = urllib.request.Request(
                        base + "/v1/messages",
                        data=json.dumps(
                            {
                                "model": "local/model",
                                "tools": [
                                    {"name": name}
                                    for name in (
                                        "Bash",
                                        "Read",
                                        "Write",
                                        "Edit",
                                        "Glob",
                                        "Grep",
                                    )
                                ],
                            }
                        ).encode(),
                        headers={
                            "Authorization": "Bearer DO_NOT_RECORD",
                            "Content-Type": "application/json",
                        },
                    )
                    with urllib.request.urlopen(request, timeout=5) as response:
                        raw = response.read()
                    # Native compaction/helpers may omit tools after the core
                    # client tool set has already been verified at startup.
                    helper = urllib.request.Request(
                        base + "/v1/messages",
                        data=b'{"model":"local/model"}',
                        headers={"Content-Type": "application/json"},
                    )
                    with urllib.request.urlopen(helper, timeout=5) as response:
                        self.assertIn(b"message_stop", response.read())
                finally:
                    proxy.stop()
                self.assertIn(b"message_stop", raw)
                row = json.loads((root / "requests.jsonl").read_text().splitlines()[0])
                helper_gate = json.loads(
                    (root / "request-00003.tool-gate.json").read_text()
                )
                self.assertFalse(helper_gate["enforced"])
                self.assertTrue(row["terminal"])
                self.assertEqual(row["usage"]["output_tokens"], 10)
                self.assertIsNotNone(row["ttft_seconds"])
                self.assertNotIn(
                    "DO_NOT_RECORD",
                    "".join(p.read_text() for p in root.iterdir() if p.is_file()),
                )
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_proxy_refuses_remote_endpoint(self):
        with self.assertRaises(ValueError):
            CaptureProxy("https://example.com", Path("/tmp"))

    def test_full_context_output_replaces_client_cap_and_requires_capability(self):
        received = []
        capability = {"max_context_tokens": 1048576}

        class Upstream(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"capabilities": capability}).encode())

            def do_POST(self):
                received.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                self.wfile.write(b'data: {"type":"message_stop"}\n\n')

        server = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                proxy = CaptureProxy(f"http://127.0.0.1:{server.server_port}", root,
                                     full_context_output=True)
                base = proxy.start()
                original = {"model": "local/test", "max_tokens": 32000,
                            "messages": [{"role": "user", "content": "test"}]}

                def request():
                    return urllib.request.Request(base + "/v1/messages",
                        data=json.dumps(original).encode(),
                        headers={"Content-Type": "application/json"})

                try:
                    with urllib.request.urlopen(request(), timeout=5) as response:
                        self.assertIn(b"message_stop", response.read())
                    self.assertEqual(received, [{**original, "max_tokens": 1048576}])
                    self.assertEqual(json.loads((root / "request-00001.client-request.json").read_text()), original)
                    self.assertEqual(json.loads((root / "request-00001.request.json").read_text()), received[0])
                    capability.clear()
                    with self.assertRaises(urllib.error.HTTPError) as caught:
                        urllib.request.urlopen(request(), timeout=5)
                    self.assertEqual(caught.exception.code, 502)
                    self.assertEqual(len(received), 1)
                    resumed = CaptureProxy(base, root, full_context_output=True)
                    try:
                        self.assertEqual(resumed.counter, 2)
                        self.assertEqual(json.loads((root / "request-00002.client-request.json").read_text()), original)
                    finally:
                        resumed.server.server_close()
                finally:
                    proxy.stop()
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_round2_seed_and_feedback_helpers(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            task = root / "task"
            (task / "starter").mkdir(parents=True)
            (task / "prompt.txt").write_text("制作测试页面。")
            self.assertEqual(
                resolve_seed_dir(task, None, "05-mechanical-life-museum"),
                task / "starter",
            )
            self.assertEqual(
                build_project_prompt(task, None, "05-mechanical-life-museum"),
                "制作测试页面。",
            )
            seed_root = root / "artifacts"
            exported = seed_root / "05-mechanical-life-museum" / "源码"
            exported.mkdir(parents=True)
            (seed_root / "05-mechanical-life-museum" / "独立验收.json").write_text(
                json.dumps(
                    {
                        "acceptance_status": "部分",
                        "observations": ["缺少触屏控件"],
                        "interactions": ["桌面 WASD 正常"],
                    },
                    ensure_ascii=False,
                )
            )
            self.assertEqual(
                resolve_seed_dir(task, seed_root, "05-mechanical-life-museum"),
                exported.resolve(),
            )
            prompt = build_project_prompt(
                task, seed_root, "05-mechanical-life-museum"
            )
            self.assertIn("制作测试页面。", prompt)
            self.assertIn("缺少触屏控件", prompt)
            self.assertIn("桌面 WASD 正常", prompt)


if __name__ == "__main__":
    unittest.main()
