#!/usr/bin/env python3
"""Offline plan / one-arm-at-a-time llama.cpp DFlash OFF/ON measurement.

Never launches, stops or reconfigures a server. b11351 disables per-request
speculative controls (#if 0 in server-schema.cpp); each invocation requires the
operator to start the matching server AFTER existing user work finishes.
Use the same already chat-template-rendered prompt for every arm. --plan is
strictly offline and does not create a run. No third-party dependencies.
"""
from __future__ import annotations
import argparse
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shlex
import statistics
import subprocess
import threading
import tempfile
import time
import urllib.parse
import urllib.request

ARMS = ("off_1", "on_1", "on_2", "off_2")


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def atomic(path, obj):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")
    os.replace(temp, path)


def append(path, obj):
    with path.open("a") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def command(argv):
    return subprocess.check_output(argv, text=True, stderr=subprocess.STDOUT).strip()


def http(base, route, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(base + route, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def flag(argv, *names):
    for i, item in enumerate(argv):
        if item in names and i + 1 < len(argv):
            return argv[i + 1]
        for name in names:
            if item.startswith(name + "="):
                return item.split("=", 1)[1]
    return None


def verify_argv(argv, args):
    if flag(argv, "-b", "--batch-size") != "2048":
        raise ValueError("Server batch size must explicitly be 2048")
    if flag(argv, "-ub", "--ubatch-size") != "2048":
        raise ValueError("Server physical batch size must explicitly be 2048")
    if flag(argv, "-np", "--parallel") != "1":
        raise ValueError("Server concurrency must explicitly be 1")
    if flag(argv, "-c", "--ctx-size") != "262144":
        raise ValueError("Server context must remain 262144")
    model = flag(argv, "-m", "--model")
    if not model or Path(model).resolve() != args.model_file.resolve():
        raise ValueError("PID model path differs from the specified existing weight")
    kind = flag(argv, "--spec-type") or "none"
    is_on = args.arm.startswith("on")
    if (is_on and kind != "draft-dflash") or (not is_on and kind != "none"):
        raise ValueError("Server speculative mode does not match this arm")
    if is_on:
        draft = flag(argv, "--spec-draft-model", "-md", "--model-draft")
        if not draft or Path(draft).resolve() != args.draft_file.resolve():
            raise ValueError("Draft model path differs")
        if flag(argv, "--spec-draft-n-max") != str(args.draft_tokens):
            raise ValueError("Draft token count differs")


def preflight(args):
    parsed = urllib.parse.urlparse(args.base_url)
    if parsed.hostname not in ("127.0.0.1", "localhost") or parsed.scheme != "http":
        raise ValueError("Only a local HTTP server is supported")
    pids = command(["lsof", "-t", "-iTCP:" + str(parsed.port), "-sTCP:LISTEN"]).splitlines()
    if set(pids) != {str(args.server_pid)}:
        raise ValueError("Endpoint listener is not exactly --server-pid")
    argv = shlex.split(command(["ps", "-p", str(args.server_pid), "-o", "command="]))
    verify_argv(argv, args)
    # Inspect exact model-worker processes; never kill them. Ollama daemon alone is fine.
    for line in command(["ps", "-axo", "pid=,comm="]).splitlines():
        pid, executable = line.strip().split(None, 1)
        if Path(executable).name in ("llama-server", "ollama_llama_server") and int(pid) != args.server_pid:
            raise ValueError("Another model worker exists; wait for it to finish")
    if http(args.ollama_url, "/api/ps").get("models"):
        raise ValueError("Ollama has a resident model; do not displace existing user work")
    slots = http(args.base_url, "/slots")
    if len(slots) != 1 or any(s.get("is_processing") is not False for s in slots):
        raise ValueError("Server must have one explicitly idle slot")
    props = http(args.base_url, "/props")
    if hashlib.sha256(props.get("chat_template", "").encode()).hexdigest() != args.template_sha256:
        raise ValueError("Server template digest differs")
    if sha(args.model_file) != args.model_sha256 or sha(args.draft_file) != args.draft_sha256:
        raise ValueError("Existing main/draft weight digest differs")
    version = command([argv[0], "--version"])
    if args.runtime_version not in version:
        raise ValueError("Runtime version does not match expected build")
    return {"time": now(), "runtime_version": version, "batch": 2048, "ubatch": 2048,
            "concurrency": 1, "slot_idle": True, "ollama_loaded_models": 0,
            "verified_model_sha256": args.model_sha256,
            "verified_draft_sha256": args.draft_sha256,
            "verified_template_sha256": args.template_sha256}


def resource_snapshot(pid):
    result = {"time": now(), "pid": pid}
    for name, cmd in (("process", ["ps", "-p", str(pid), "-o", "pid=,rss=,%cpu="]),
                      ("vm_stat", ["vm_stat"]), ("swap", ["sysctl", "vm.swapusage"]),
                      ("disk", ["df", "-k", "."])):
        try:
            value = command(cmd)
            # Avoid filesystem mount or personal paths in persistent evidence.
            result[name] = value.splitlines()[-1].split()[1:5] if name == "disk" else value
        except (OSError, subprocess.CalledProcessError) as exc:
            result[name] = {"unavailable": type(exc).__name__}
    return result


def parse_stream(lines, started, clock=time.monotonic):
    content, tokens, terminal, first = [], [], None, None
    for raw in lines:
        line = raw.decode("utf-8").strip()
        if not line or line.startswith(":") or line.startswith("event:"):
            continue
        if line.startswith("data:"):
            line = line[5:].strip()
        if line == "[DONE]":
            continue
        obj = json.loads(line)
        if "error" in obj:
            raise ValueError("Server returned an error object")
        chunk = obj.get("content", "")
        if chunk:
            if first is None:
                first = clock() - started
            content.append(chunk)
        tokens.extend(obj.get("tokens", []))
        if obj.get("stop") is True:
            if terminal is not None:
                raise ValueError("Duplicate terminal event")
            terminal = obj
    if terminal is None:
        raise ValueError("Stream closed without terminal stop=true")
    return "".join(content), tokens, terminal, first


def score_output(output, expected):
    # Independent fixed expected answer. No model self-scoring or repair.
    actual_lines = [line.rstrip() for line in output.strip().splitlines()]
    expected_lines = [line.rstrip() for line in expected.strip().splitlines()]
    return {"exact_lines": actual_lines == expected_lines,
            "expected_lines": len(expected_lines), "actual_lines": len(actual_lines),
            "matching_lines": sum(a == b for a, b in zip(actual_lines, expected_lines)),
            "passed": actual_lines == expected_lines}


def metrics(terminal):
    t = terminal.get("timings", {})
    prompt_n, output_n = t.get("prompt_n"), t.get("predicted_n")
    def rate(count, ms):
        return count * 1000 / ms if isinstance(count, (float, int)) and ms and ms > 0 else None
    # b11351: tokens_evaluated=task.n_tokens; timings.cache_n=reused prompt tokens.
    # Top-level tokens_cached instead means total post-generation slot residency.
    return {"actual_prompt_tokens": terminal.get("tokens_evaluated"),
            "processed_prompt_tokens": prompt_n, "actual_output_tokens": output_n,
            "cached_tokens": t.get("cache_n"), "prefill_ms": t.get("prompt_ms"),
            "decode_ms": t.get("predicted_ms"),
            "prefill_tok_s": rate(prompt_n, t.get("prompt_ms")),
            "decode_tok_s": rate(output_n, t.get("predicted_ms")),
            "draft_n": t.get("draft_n", 0), "draft_n_accepted": t.get("draft_n_accepted", 0),
            "stop_type": terminal.get("stop_type")}


def summarize(rows, target_prompt_tokens=8192):
    by_arm = {r["arm"]: r for r in rows if r.get("event") == "independently_scored"}
    if set(by_arm) != set(ARMS):
        return {"status": "incomplete", "completed_arms": list(by_arm)}
    arms = list(by_arm.values())
    gates = {"cold_kv": all(r["cached_tokens"] == 0 for r in arms),
             "actual_target_input": all(target_prompt_tokens * 0.95 <= (r["actual_prompt_tokens"] or 0) <= target_prompt_tokens * 1.05 for r in arms),
             "equal_input_tokens": len({r["actual_prompt_tokens"] for r in arms}) == 1,
             "equal_output_tokens": len({r["actual_output_tokens"] for r in arms}) == 1,
             "streamed_first_output": all(r["ttft_seconds"] is not None for r in arms),
             "natural_terminal": all(r["stop_type"] in ("eos", "word") for r in arms),
             "all_independent_scores_pass": all(r["score"]["passed"] for r in arms),
             "output_parity": len({r["output_sha256"] for r in arms}) == 1,
             "actual_tokens_and_timings": all(r["actual_output_tokens"] and r["decode_tok_s"] and r["prefill_tok_s"] for r in arms),
             "off_no_drafting": all(by_arm[a]["draft_n"] == 0 for a in ("off_1", "off_2")),
             "on_drafting_observed": all(by_arm[a]["draft_n"] > 0 and by_arm[a]["draft_n_accepted"] > 0 for a in ("on_1", "on_2"))}
    result = {"status": "complete", "target_prompt_tokens": target_prompt_tokens, "gates": gates, "comparison_valid": all(gates.values()),
              "scope": "Greedy fixed-prompt compatibility/speed diagnostic, not official quality benchmark"}
    if all(gates.values()):
        off = statistics.median(by_arm[a]["decode_tok_s"] for a in ("off_1", "off_2"))
        on = statistics.median(by_arm[a]["decode_tok_s"] for a in ("on_1", "on_2"))
        result.update(decode_speedup=on/off, off_decode_tok_s=off, on_decode_tok_s=on,
                      end_to_end_speedup=statistics.median(by_arm[a]["wall_seconds"] for a in ("off_1", "off_2"))/statistics.median(by_arm[a]["wall_seconds"] for a in ("on_1", "on_2")))
    return result


def run(args):
    if not 0 < args.target_prompt_tokens <= 262144 - args.output_tokens:
        raise ValueError("Target prompt tokens must fit the 262144 context with the output limit")
    if args.plan:
        print(json.dumps({"mode": "offline_plan", "order": ARMS, "batch": 2048,
                          "ubatch": 2048, "concurrency": 1, "temperature": 0, "seed": args.seed,
                          "output_limit": args.output_tokens, "target_prompt_tokens": args.target_prompt_tokens, "cold_kv": "cache_prompt=false, verify timings.cache_n=0",
                          "control": "operator starts matching independent server only after user work finishes",
                          "required_inputs": ["existing IQ4_NL main/draft SHA256", "runtime version", "template SHA256", "rendered prompt within target token count +/-5%", "fixed expected output"],
                          "per_request_speculative_switch": "unsupported in llama.cpp b11351",
                          "network_requests": 0}, indent=2))
        return
    required = ("run_dir", "arm", "base_url", "server_pid", "model_file", "model_sha256", "draft_file", "draft_sha256", "template_sha256", "runtime_version", "prompt_file", "expected_file")
    if any(getattr(args, k) is None for k in required):
        raise ValueError("Execution requires explicit " + ", ".join(required))
    config = {k: getattr(args, k) for k in ("model_sha256", "draft_sha256", "template_sha256", "runtime_version", "seed", "output_tokens", "draft_tokens", "target_prompt_tokens")}
    config.update(prompt_sha256=sha(args.prompt_file), expected_sha256=sha(args.expected_file),
                  order=ARMS, batch=2048, ubatch=2048, concurrency=1, context=262144, temperature=0,
                  cache_prompt=False, schema_version=1)
    # Normalize tuples before equality checks on resume.
    config = json.loads(json.dumps(config))
    run_dir = args.run_dir
    if run_dir.exists():
        if not args.resume:
            raise ValueError("Existing run requires --resume; no historical files overwritten")
        if json.loads((run_dir / "config.json").read_text()) != config:
            raise ValueError("Resume config/digest/prompt changed")
        state = json.loads((run_dir / "state.json").read_text())
        if state["status"] not in ("planned", "between_arms", "complete"):
            raise ValueError("Previous attempt outcome unresolved; reconcile evidence before another run")
    elif args.resume:
        raise ValueError("Cannot resume missing run")
    rows = [json.loads(x) for x in (run_dir / "results.jsonl").read_text().splitlines()] if (run_dir / "results.jsonl").exists() else []
    completed = [r["arm"] for r in rows if r.get("event") == "independently_scored"]
    if len(completed) == 4 or completed != list(ARMS[:len(completed)]) or args.arm != ARMS[len(completed)]:
        raise ValueError("Arm must be the next uncompleted OFF,ON,ON,OFF arm")
    proof = preflight(args)
    if not run_dir.exists():
        run_dir.mkdir(parents=True)
        (run_dir / "raw").mkdir()
        atomic(run_dir / "config.json", config)
        (run_dir / "prompt.txt").write_bytes(args.prompt_file.read_bytes())
        (run_dir / "expected.txt").write_bytes(args.expected_file.read_bytes())
    atomic(run_dir / "state.json", {"status": "planned", "next_arm": args.arm, "time": now()})
    arm = args.arm
    atomic(run_dir / "raw" / (arm + ".preflight.json"), proof)
    prompt = args.prompt_file.read_text()
    payload = {"prompt": prompt, "stream": True, "n_predict": args.output_tokens,
               "temperature": 0, "seed": args.seed, "cache_prompt": False,
               "return_tokens": True, "timings_per_token": True,
               "repeat_penalty": 1.0, "frequency_penalty": 0.0, "presence_penalty": 0.0}
    atomic(run_dir / "raw" / (arm + ".request.json"), payload)
    stop = threading.Event()
    def sample():
        while not stop.is_set():
            append(run_dir / "raw" / (arm + ".resources.jsonl"), resource_snapshot(args.server_pid))
            stop.wait(2)
    sampler = threading.Thread(target=sample, daemon=True)
    sampler.start()
    atomic(run_dir / "state.json", {"status": "started", "arm": arm, "time": now()})
    append(run_dir / "results.jsonl", {"event": "started", "arm": arm, "time": now()})
    started = time.monotonic()
    try:
        req = urllib.request.Request(args.base_url + "/completion", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=None) as response, (run_dir / "raw" / (arm + ".sse")).open("xb") as raw:
            def lines():
                for line in response:
                    raw.write(line)
                    raw.flush()
                    yield line
            output, tokens, terminal, ttft = parse_stream(lines(), started)
        row = {"event": "independently_scored", "arm": arm, "time": now(), "terminal": True,
               "wall_seconds": time.monotonic()-started, "ttft_seconds": ttft,
               "score": score_output(output, args.expected_file.read_text()),
               "output_sha256": hashlib.sha256(output.encode()).hexdigest(), **metrics(terminal)}
        atomic(run_dir / "raw" / (arm + ".terminal.json"), terminal)
        atomic(run_dir / "raw" / (arm + ".tokens.json"), tokens)
        (run_dir / "raw" / (arm + ".output.txt")).write_text(output)
        append(run_dir / "results.jsonl", row)
        rows.append(row)
        summary = summarize(rows, args.target_prompt_tokens)
        atomic(run_dir / "scorecard.json", summary)
        atomic(run_dir / "state.json", {"status": "complete" if len(completed)==3 else "between_arms", "last_arm": arm, "time": now()})
        print(json.dumps({"arm": row, "summary": summary}, indent=2))
    except BaseException as exc:
        append(run_dir / "results.jsonl", {"event": "unresolved_attempt", "arm": arm, "error_type": type(exc).__name__, "time": now()})
        atomic(run_dir / "state.json", {"status": "needs_reconciliation", "arm": arm, "error_type": type(exc).__name__, "time": now()})
        raise
    finally:
        stop.set()
        sampler.join(timeout=10)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", action="store_true")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--run-dir", type=Path)
    p.add_argument("--arm", choices=ARMS)
    p.add_argument("--base-url")
    p.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    p.add_argument("--server-pid", type=int)
    for name in ("model-file", "draft-file", "prompt-file", "expected-file"):
        p.add_argument("--" + name, type=Path)
    for name in ("model-sha256", "draft-sha256", "template-sha256", "runtime-version"):
        p.add_argument("--" + name)
    p.add_argument("--draft-tokens", type=int, default=5)
    p.add_argument("--seed", type=int, default=20261011)
    p.add_argument("--output-tokens", type=int, choices=(256, 512), default=512)
    p.add_argument("--target-prompt-tokens", type=int, default=8192,
                   help="Actual input token target; scoring allows +/-5%% (default: 8192)")
    args = p.parse_args()
    if args.plan:
        run(args)
    else:
        # Serialize all harness invocations without creating/removing user process locks.
        lock_path = Path(tempfile.gettempdir()) / "ollama-dflash-pair-harness.lock"
        with lock_path.open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            run(args)


if __name__ == "__main__":
    main()
