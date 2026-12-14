"""SPEED-Bench resume keeps reports single-experiment and rejects drift before I/O."""

import json
import shutil
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch

import pytest

from scripts.benchmark import speedbench


def _run_files(root):
    return {str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file()}


def test_real_cli_rejects_resume_that_would_mix_models_or_inputs(tmp_path):
    # This runs the public CLI and actual HTTP adapters against an isolated local
    # fixture. No installed model or paid upstream is involved.
    script = tmp_path / "checkout" / "scripts" / "benchmark" / "speedbench.py"
    shutil.copytree(Path(speedbench.__file__).parent, script.parent, ignore=shutil.ignore_patterns("__pycache__"))
    dataset = tmp_path / "cases.jsonl"
    rows = [{"question_id": qid, "category": "fixture", "turns": [qid]} for qid in ("q1", "q2")]
    original = "".join(json.dumps(row) + "\n" for row in rows)
    dataset.write_text(original, encoding="utf-8")
    requests, generations = [], []
    failed_q2 = False

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def send_bytes(self, body, mime="application/json"):
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            requests.append(("GET", self.path))
            docs = {"/props": {"default_generation_settings": {}}, "/slots": []}
            if self.path not in docs:
                self.send_error(404)
                return
            self.send_bytes(json.dumps(docs[self.path]).encode())

        def do_POST(self):
            nonlocal failed_q2
            requests.append(("POST", self.path))
            if self.path != "/v1/chat/completions":
                self.send_error(404)
                return
            args = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            model, qid = args["model"], args["messages"][-1]["content"]
            generations.append((model, qid))
            if qid == "q2" and not failed_q2:
                failed_q2 = True
                self.send_error(503, "Synthetic interruption")
                return
            event = {
                "choices": [{"index": 0, "delta": {"content": f"{model}/{qid}"}, "finish_reason": "stop"}],
                "timings": {"prompt_n": 17, "prompt_ms": 10.0, "predicted_n": 2, "predicted_ms": 50.0},
            }
            self.send_bytes(("data: " + json.dumps(event) + "\n\ndata: [DONE]\n\n").encode(), "text/event-stream")

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        base_url = f"http://127.0.0.1:{server.server_address[1]}"

        def run(model, *extra):
            return subprocess.run(
                [sys.executable, str(script), "--run-id", "fixture-resume", "--backend", "llama-server",
                 "--base-url", base_url, "--model", model, "--dataset-path", str(dataset), *extra],
                cwd=tmp_path, timeout=20, text=True, capture_output=True,
            )

        try:
            first = run("fixture-a")
            assert first.returncode != 0 and "503" in first.stderr
            root = script.parents[2] / "runs" / "fixture-resume"
            saved = _run_files(root)
            assert saved and json.loads(saved["state.json"])["completed_count"] == 1
            assert generations == [("fixture-a", "q1"), ("fixture-a", "q2")]
            before = list(requests)

            wrong_model = run("fixture-b", "--resume")
            assert wrong_model.returncode != 0, {
                "error": "resume accepted a second model",
                "requests": requests[len(before):],
                "generated": generations,
                "state": json.loads((root / "state.json").read_bytes())["status"],
                "label": next(line for line in (root / "REPORT_CN.md").read_text().splitlines() if "后端 / 模型" in line),
            }
            assert "Resume configuration mismatch" in wrong_model.stderr and "model" in wrong_model.stderr
            assert requests == before and _run_files(root) == saved

            rows[-1]["turns"] = ["changed same path"]
            dataset.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            wrong_inputs = run("fixture-a", "--resume")
            assert wrong_inputs.returncode != 0 and "request_set_sha256" in wrong_inputs.stderr
            assert requests == before and _run_files(root) == saved

            dataset.write_text(original, encoding="utf-8")
            valid = run("fixture-a", "--resume")
            assert valid.returncode == 0, valid.stderr
            assert generations == [("fixture-a", "q1"), ("fixture-a", "q2"), ("fixture-a", "q2")]
            output = json.loads(valid.stdout)
            assert output["specbench"]["completed_requests"] == 2
            assert (root / "results.jsonl").read_bytes().startswith(saved["results.jsonl"])
            assert (root / "configuration.json").read_bytes() == saved["configuration.json"]
            responses = [json.loads(line) for line in (root / "specbench_responses.jsonl").read_text().splitlines()]
            assert [r["choices"][0]["turns"][0] for r in responses] == ["fixture-a/q1", "fixture-a/q2"]

            # Formatting-only edits leave selected prompts identical.
            dataset.write_text("".join(json.dumps(json.loads(line), sort_keys=True, separators=(",", ":")) + "\n"
                                       for line in original.splitlines()), encoding="utf-8")
            assert run("fixture-a", "--resume").returncode == 0
            assert len(generations) == 3

            # Legacy snapshots can resume on their documented settings; do not
            # retroactively stamp a fingerprint onto old data.
            legacy = json.loads(saved["configuration.json"])
            del legacy["request_set_sha256"], legacy["keep_alive"]
            legacy_json = json.dumps(legacy).encode()
            (root / "configuration.json").write_bytes(legacy_json)
            assert run("fixture-a", "--resume").returncode == 0
            assert (root / "configuration.json").read_bytes() == legacy_json and len(generations) == 3
            print("BAD MODEL: rejected before any GET/POST; SAME-PATH INPUT DRIFT: rejected unchanged; "
                  "EXACT RESUME: 2/2 same-model terminal requests, original bytes preserved")
        finally:
            server.shutdown()
            worker.join()


@pytest.mark.parametrize("field,value,expected", [
    ("backend", "llama-server", "backend"),
    ("base_url", "http://127.0.0.1:11435", "base_url"),
    ("model", "fixture-b", "model"),
    ("config_name", "throughput_8k", "config"),
    ("dataset_path", Path("different-cases.jsonl"), "dataset_path"),
    ("num_samples", 2, "num_samples"),
    ("quick", True, "quick"),
    ("categories", ["other"], "categories"),
    ("max_turns", 1, "max_turns"),
    ("output_tokens", 400, "sampling"),
    ("num_ctx", 8192, "num_ctx"),
    ("num_batch", 8, "num_batch"),
    ("cold_kv", False, "cold_kv"),
    ("keep_alive", "8m", "keep_alive"),
])
def test_recorded_resume_drift_is_rejected_before_backend_or_dataset(tmp_path, field, value, expected):
    opts = {"run_id": "fixture", "backend": "ollama", "base_url": "http://127.0.0.1:11434",
            "model": "fixture-a", "config_name": "qualitative"}
    config = speedbench.run_speedbench_suite(**opts, plan=True)["configuration"]
    run_dir = tmp_path / "runs" / "fixture"
    run_dir.mkdir(parents=True)
    (run_dir / "configuration.json").write_text(json.dumps(config), encoding="utf-8")
    before = _run_files(run_dir)
    opts[field] = value
    with (
        patch.object(speedbench, "ROOT", tmp_path),
        patch.object(speedbench, "check_backend_ready") as backend,
        patch.object(speedbench, "load_speedbench_requests") as data,
        pytest.raises(ValueError, match=fr"Resume configuration mismatch.*\b{expected}\b"),
    ):
        speedbench.run_speedbench_suite(**opts, resume=True)
    backend.assert_not_called()
    data.assert_not_called()
    assert _run_files(run_dir) == before
