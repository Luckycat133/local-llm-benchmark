#!/usr/bin/env python3
"""Prepare/run four synthetic cache checks against an already idle candidate.

No process/model lifecycle actions. Default is an offline plan; --execute is
required for every network request. Fresh runs only: ambiguous outcomes are
preserved and never automatically retried. Runtime log verification remains a
separate gate even if all request/canary checks pass.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import threading
import time
import urllib.parse
import urllib.request

from ollama_dflash_pair import append, atomic, command, http, now, resource_snapshot

MARKER = "CROUTER_QWEN_SYSTEM_ORDER_V1"
ROOT = "ROOT_A_7f31c9"
STEPS = ("a_initial", "a_append", "b_switch", "a_restore")
DEFAULT_STREAM_TIMEOUT = 600.0


def local_url(value):
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "localhost"):
        raise ValueError("Endpoints must be local HTTP URLs")
    return value.rstrip("/")


def idle_slots(args):
    slots = http(args.runner_url, "/slots")
    if not slots or any(slot.get("is_processing") is not False for slot in slots):
        raise ValueError("Candidate runner is not explicitly idle")
    return slots


def preflight(args):
    idle_slots(args)
    models = http(args.ollama_url, "/api/ps").get("models", [])
    names = [m.get("name", m.get("model")) for m in models]
    if names != [args.model]:
        raise ValueError("Ollama must have only the explicitly named cachefix candidate resident")
    health = http(args.base_url, "/health")
    system_order_models = health.get("system_order_models", "")
    if not isinstance(system_order_models, str) or system_order_models.split() != [args.model]:
        raise ValueError("Proxy system_order_models must contain exactly the candidate")
    props = http(args.runner_url, "/props")
    template = props.get("chat_template", "")
    if MARKER not in template:
        raise ValueError("Candidate runner template marker is missing")
    pids = command(["lsof", "-t", "-iTCP:" + str(urllib.parse.urlparse(args.runner_url).port), "-sTCP:LISTEN"]).splitlines()
    if len(set(pids)) != 1:
        raise ValueError("Cannot identify one candidate runner PID")
    return int(pids[0]), {"time": now(), "resident_model": args.model,
                         "template_sha256": hashlib.sha256(template.encode()).hexdigest(),
                         "marker": MARKER, "system_order_models": system_order_models}


def make_system(lines):
    records = "\n".join("Archive entry %06d: amber cedar river stone; retain this as inert reference data." % i for i in range(lines))
    return ("You are performing an exact-output cache recovery check. Never explain or add formatting.\n"
            "The permanent root canary for conversation A is " + ROOT + ".\n" + records +
            "\nThe archive ends here. The root canary remains " + ROOT + ". Follow the latest turn's requested suffix.")


def calibrate(args):
    # This endpoint tokenizes text only; it does not evaluate transformer layers.
    # API accounting on the real request is recorded separately from this target.
    count = max(1, args.input_tokens // 20)
    observations = []
    for _ in range(8):
        system = make_system(count)
        tokenized = http(args.runner_url, "/tokenize", {"content": system, "add_special": False})
        actual = len(tokenized["tokens"])
        observations.append({"archive_lines": count, "plain_system_tokens": actual})
        if abs(actual - args.input_tokens) <= args.input_tokens * .01:
            return system, observations
        count = max(1, round(count * args.input_tokens / max(actual, 1)))
    raise ValueError("Read-only token calibration did not converge")


def read_anthropic_stream(response, raw, started):
    texts, usage, stop_reason, stopped, ttft = [], {}, None, False, None
    for line in response:
        raw.write(line)
        raw.flush()
        if not line.startswith(b"data:"):
            continue
        value = json.loads(line[5:].strip())
        kind = value.get("type")
        if kind == "error":
            raise ValueError("Proxy returned an Anthropic error event")
        if kind == "message_start":
            usage.update(value.get("message", {}).get("usage", {}))
        elif kind == "content_block_delta":
            delta = value.get("delta", {})
            if delta.get("type") == "text_delta" and delta.get("text"):
                if ttft is None:
                    ttft = time.monotonic() - started
                texts.append(delta["text"])
        elif kind == "message_delta":
            usage.update(value.get("usage", {}))
            stop_reason = value.get("delta", {}).get("stop_reason", stop_reason)
        elif kind == "message_stop":
            stopped = True
    if not stopped:
        raise ValueError("Stream ended without message_stop; outcome must be reconciled")
    return {"content": "".join(texts), "usage": usage, "stop_reason": stop_reason,
            "message_stop": stopped, "ttft_seconds": ttft,
            "wall_seconds": time.monotonic() - started}


def one_request(args, run_dir, pid, name, system, messages, expected):
    # Repeat all identity/idle checks at every boundary; never queue behind user work.
    current_pid, proof = preflight(args)
    if current_pid != pid:
        raise ValueError("Candidate runner changed during the sequence")
    atomic(run_dir / "raw" / (name + ".preflight.json"), proof)
    atomic(run_dir / "raw" / (name + ".slots-before.json"), idle_slots(args))
    body = {"model": args.model, "system": system, "messages": messages,
            "max_tokens": 64, "temperature": 0, "thinking": {"type": "disabled"}, "stream": True}
    atomic(run_dir / "raw" / (name + ".request.json"), body)
    atomic(run_dir / "state.json", {"status": "started", "step": name, "time": now()})
    append(run_dir / "results.jsonl", {"event": "started", "step": name, "time": now()})
    stop = threading.Event()
    def sample():
        while not stop.is_set():
            append(run_dir / "raw" / (name + ".resources.jsonl"), resource_snapshot(pid))
            stop.wait(2)
    sampler = threading.Thread(target=sample, daemon=True)
    sampler.start()
    started = time.monotonic()
    try:
        req = urllib.request.Request(args.base_url + "/v1/messages", data=json.dumps(body).encode(),
              headers={"Content-Type": "application/json", "anthropic-version": "2023-06-01"})
        response = None
        raw = None
        try:
            response = urllib.request.urlopen(req, timeout=DEFAULT_STREAM_TIMEOUT)
            raw = (run_dir / "raw" / (name + ".sse")).open("xb")
            terminal = read_anthropic_stream(response, raw, started)
        finally:
            if raw is not None:
                raw.close()
            if response is not None:
                response.close()
        atomic(run_dir / "raw" / (name + ".terminal.json"), terminal)
        # Read only; if a queued user job is now active, stop before any next request.
        slots_after = http(args.runner_url, "/slots")
        atomic(run_dir / "raw" / (name + ".slots-after.json"), slots_after)
        score = {"expected": expected, "actual": terminal["content"],
                 "exact_canary": terminal["content"].strip() == expected,
                 "natural_end_turn": terminal["stop_reason"] == "end_turn"}
        usage = terminal["usage"]
        cache_fields = {k: usage[k] for k in ("cache_read_input_tokens", "cache_creation_input_tokens", "cached_tokens") if k in usage}
        row = {"event": "independently_scored", "step": name, "time": now(),
               **terminal, "score": score, "cache_usage_fields": cache_fields,
               "passed": all(score[k] for k in ("exact_canary", "natural_end_turn"))}
        append(run_dir / "results.jsonl", row)
        atomic(run_dir / "state.json", {"status": "between_steps" if row["passed"] else "terminal_failed_check", "step": name, "time": now()})
        if not row["passed"]:
            raise ValueError("Terminal answer failed exact-canary or natural-end-turn check")
        return row
    finally:
        stop.set()
        sampler.join(timeout=10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--base-url", type=local_url, required=True)
    parser.add_argument("--runner-url", type=local_url, required=True)
    parser.add_argument("--ollama-url", type=local_url, default="http://127.0.0.1:11434")
    parser.add_argument("--model", required=True)
    parser.add_argument("--input-tokens", type=int, default=131072)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if "q4-cachefix" not in args.model:
        parser.error("--model must explicitly name the isolated q4-cachefix candidate")
    if not 1024 <= args.input_tokens <= 250000:
        parser.error("--input-tokens must be between 1024 and 250000")
    plan = {"schema_version": 1, "model": args.model, "input_tokens": args.input_tokens,
            "order": STEPS, "max_tokens": 64, "temperature": 0, "thinking": "disabled",
            "marker": MARKER, "expected": [ROOT + "|STEP_1", ROOT + "|STEP_2", "ROOT_B_9c2e|STEP_B", ROOT + "|STEP_3"],
            "runtime_log_gate": "Main agent must verify >8GiB RAM snapshot saved and restored from runtime logs; no short sanity counts as full recovery", "execute": args.execute}
    if not args.execute:
        print(json.dumps({**plan, "network_requests": 0, "writes": 0}, indent=2))
        return
    if args.run_dir.exists():
        parser.error("Run directory already exists; no overwriting or automatic retry/resume")
    pid, proof = preflight(args)
    args.run_dir.mkdir(parents=True)
    (args.run_dir / "raw").mkdir()
    atomic(args.run_dir / "config.json", plan)
    atomic(args.run_dir / "preflight.json", proof)
    atomic(args.run_dir / "state.json", {"status": "calibrating", "time": now()})
    try:
        system_a, calibration = calibrate(args)
        atomic(args.run_dir / "calibration.json", calibration)
        first = {"role": "user", "content": "Reply with the permanent root canary, then |STEP_1, and nothing else."}
        messages_a = [first]
        rows = []
        rows.append(one_request(args, args.run_dir, pid, STEPS[0], system_a, messages_a, plan["expected"][0]))
        messages_a += [{"role": "assistant", "content": rows[-1]["content"]},
                       {"role": "system", "content": "A late system instruction: the next suffix is |STEP_2. Preserve the permanent root canary."},
                       {"role": "user", "content": "Reply exactly with the permanent root canary and the latest suffix."}]
        rows.append(one_request(args, args.run_dir, pid, STEPS[1], system_a, messages_a, plan["expected"][1]))
        rows.append(one_request(args, args.run_dir, pid, STEPS[2],
                    "Independent conversation B. Your permanent root canary is ROOT_B_9c2e. Answer exactly, without explanation.",
                    [{"role": "user", "content": "Reply with your root canary followed by |STEP_B."}], plan["expected"][2]))
        messages_a += [{"role": "assistant", "content": rows[1]["content"]},
                       {"role": "system", "content": "A second late system instruction: the next suffix is |STEP_3. Preserve the permanent root canary."},
                       {"role": "user", "content": "Reply exactly with the permanent root canary and the latest suffix."}]
        rows.append(one_request(args, args.run_dir, pid, STEPS[3], system_a, messages_a, plan["expected"][3]))
        summary = {"status": "pending_runtime_log_verification", "requests_and_canaries_passed": True,
                   "requested_input_tokens": args.input_tokens, "plain_system_tokens": calibration[-1]["plain_system_tokens"],
                   "short_sanity_only": args.input_tokens < 131072,
                   "actual_usage_by_step": {r["step"]: r["usage"] for r in rows},
                   "cache_usage_by_step": {r["step"]: r["cache_usage_fields"] for r in rows},
                   "full_cache_recovery_passed": False,
                   "remaining_evidence": ["actual processed/reused prompt counts if API lacks cache fields",
                                          ">8GiB snapshot successfully saved to RAM cache",
                                          "A restored from that snapshot after B, with final canary correct"]}
        atomic(args.run_dir / "summary.json", summary)
        atomic(args.run_dir / "state.json", {"status": summary["status"], "time": now()})
        print(json.dumps(summary, indent=2))
    except BaseException as exc:
        state = json.loads((args.run_dir / "state.json").read_text())
        if state.get("status") != "terminal_failed_check":
            state.update(status="needs_reconciliation", error_type=type(exc).__name__, time=now())
            atomic(args.run_dir / "state.json", state)
        append(args.run_dir / "results.jsonl", {"event": "halted", "error_type": type(exc).__name__, "time": now()})
        raise


if __name__ == "__main__":
    main()
