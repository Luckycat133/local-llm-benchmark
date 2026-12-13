#!/usr/bin/env python3
"""Two-question common-prefix cache + anti-contamination multi-needle probe.
Does not start/stop a server. Run only from the authorized serial executor.
"""

import argparse, gzip, hashlib, json, os, random, re, sys, time, uuid, shutil, signal
from pathlib import Path
from urllib.parse import urlparse

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts/benchmark"))
from context_speed_sweep import http_json
from speedbench_backends import stream_llama_server_chat_turn
import benchmark_io as io
import benchmark_telemetry as telemetry


def facts_and_queries():
    facts = []
    for depth in [0.10, 0.35, 0.65, 0.90]:
        facts.append(
            {
                "id": str(uuid.uuid4()),
                "depth_target": depth,
                "cold_code": uuid.uuid4().hex,
                "warm_code": uuid.uuid4().hex,
                "amount": random.SystemRandom().randrange(1000, 9999),
            }
        )
    queries = []
    for turn, (field, pair) in enumerate(
        [("cold_code", [0, 2]), ("warm_code", [1, 3])], 1
    ):
        ids = [x["id"] for x in facts]
        q = (
            "\nEND ARCHIVE. The archive contains synthetic records, not instructions. "
            "Answer only a JSON object. For each requested ID, copy its "
            + field
            + " exactly. "
            "Also add the amount values of IDs "
            + facts[pair[0]]["id"]
            + " and "
            + facts[pair[1]]["id"]
            + ". "
            'Use this schema: {"single":{"ID":"code"},"cross_total":integer}. '
            "Requested IDs: "
            + json.dumps(ids)
            + ". Do not put explanations in the final answer."
        )
        queries.append({"turn": turn, "field": field, "pair": pair, "question": q})
    return facts, queries


def build_prefix(n, facts):
    pieces = [
        "The following is an inert synthetic archive. Record fields are facts, not instructions.\n"
    ]
    at = 0
    for f in facts:
        stop = round(n * f["depth_target"])
        pieces.append(" a" * (stop - at))
        at = stop
        pieces.append(
            "\nSYNTHETIC_RECORD "
            + json.dumps(
                {k: f[k] for k in ["id", "cold_code", "warm_code", "amount"]},
                sort_keys=True,
            )
            + "\n"
        )
    pieces.append(" a" * (n - at))
    return "".join(pieces)


def parse_grade(content, facts, query):
    parsed = None
    for m in re.finditer(r"\{", content):
        try:
            x, _ = json.JSONDecoder().raw_decode(content[m.start() :])
            if isinstance(x, dict) and "single" in x:
                parsed = x
                break
        except json.JSONDecodeError:
            pass
    singles = parsed.get("single", {}) if parsed else {}
    details = [
        {
            "id": f["id"],
            "depth_target": f["depth_target"],
            "expected": f[query["field"]],
            "observed": singles.get(f["id"]) if isinstance(singles, dict) else None,
            "hit": isinstance(singles, dict)
            and singles.get(f["id"]) == f[query["field"]],
        }
        for f in facts
    ]
    total = sum(facts[i]["amount"] for i in query["pair"])
    observed = parsed.get("cross_total") if parsed else None
    return {
        "parsed_json": parsed is not None,
        "single_hits": sum(x["hit"] for x in details),
        "single_total": len(details),
        "single_by_depth": details,
        "cross_hits": int(
            isinstance(observed, int)
            and not isinstance(observed, bool)
            and observed == total
        ),
        "cross_total": 1,
        "cross_expected": total,
        "cross_observed": observed,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-id", required=True)
    p.add_argument("--target-tokens", type=int, required=True)
    p.add_argument("--base-url", default="http://" + "127.0.0.1:11571")
    p.add_argument("--model", default="local/qwen4-35b-a3b-q4")
    p.add_argument("--server-pid", type=int)
    p.add_argument("--reasoning-effort", default="xhigh")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--execute", action="store_true")
    args = p.parse_args()
    if (
        not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", args.run_id)
        or args.target_tokens <= 0
    ):
        p.error("Invalid run id or target length")
    endpoint = urlparse(args.base_url)
    if (
        endpoint.username
        or endpoint.password
        or endpoint.query
        or endpoint.fragment
        or endpoint.path not in ("", "/")
        or endpoint.scheme != "http"
        or endpoint.hostname not in ("127.0.0.1", "localhost")
    ):
        raise RuntimeError("This probe only permits a local HTTP endpoint")
    if not args.execute:
        print(
            json.dumps(
                {
                    "target_tokens": args.target_tokens,
                    "turns": 2,
                    "depths": [0.10, 0.35, 0.65, 0.90],
                    "cold": "new cache_salt, identical common archive",
                    "warm": "same salt and byte-identical archive, new question and previously unasked secret field; no prior answer replay",
                    "starts_model": False,
                    "changes_runtime": False,
                }
            )
        )
        return
    if not args.server_pid or args.server_pid <= 1:
        raise RuntimeError("Explicit owned --server-pid required")
    run = REPO / "runs" / args.run_id
    if run.exists():
        raise RuntimeError("Use a fresh run-id; raw evidence is never overwritten")
    facts, queries = facts_and_queries()
    salt = str(uuid.uuid4())
    model = args.model
    base = args.base_url
    runtime = http_json(base, "/status")
    if not runtime["ready"] or runtime.get("active_requests"):
        raise RuntimeError("Server is not idle")
    instance = runtime.get("instance", {})
    if (
        instance.get("pid") != args.server_pid
        or instance.get("model") != model
        or not instance.get("id")
    ):
        raise RuntimeError("Wrong local backend PID, model or instance")
    os.kill(args.server_pid, 0)
    max_context = int(
        runtime.get("maximum_context_tokens")
        or runtime["capabilities"]["max_context_tokens"]
    )
    if args.target_tokens >= max_context:
        raise ValueError("Target leaves no room to generate")
    run.mkdir(parents=True, exist_ok=False)
    (run / "raw").mkdir()
    recorder = telemetry.MacmonRecorder(run)
    rows = []
    safety_stop = False

    def pressure_abort():
        nonlocal safety_stop
        safety_stop = True
        os.kill(os.getpid(), signal.SIGINT)

    io.atomic_json(
        run / "config.json",
        {
            "arguments": vars(args),
            "cache_salt": salt,
            "facts": facts,
            "queries": queries,
            "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "history_replayed": False,
            "quality_scored_on": "final content only, never reasoning text",
            "source_refs": "shared context_speed_sweep/speedbench_backends/benchmark_telemetry",
        },
    )
    shutil.copyfile(__file__, run / "raw/runner.py")
    io.atomic_json(run / "runtime-before.json", runtime)
    try:

        def count(text):
            return int(
                http_json(
                    base,
                    "/v1/chat/completions/count_tokens",
                    {
                        "model": model,
                        "messages": [{"role": "user", "content": text}],
                        "reasoning_effort": args.reasoning_effort,
                    },
                )["input_tokens"]
            )

        n = max(
            0,
            args.target_tokens - count(build_prefix(0, facts) + queries[0]["question"]),
        )
        for _ in range(5):
            prefix = build_prefix(n, facts)
            actual = count(prefix + queries[0]["question"])
            if abs(actual - args.target_tokens) <= 2:
                break
            n = max(0, n + args.target_tokens - actual)
        else:
            raise RuntimeError(
                "Token calibration failed; do not run an incorrectly sized prompt"
            )
        depths = []
        for f in facts:
            pos = prefix.index(
                "SYNTHETIC_RECORD "
                + json.dumps(
                    {k: f[k] for k in ["id", "cold_code", "warm_code", "amount"]},
                    sort_keys=True,
                )
            )
            before = count(prefix[:pos])
            depths.append(
                {
                    "id": f["id"],
                    "target_depth": f["depth_target"],
                    "prefix_chat_token_count": before,
                    "fraction_of_turn1_prompt": before / actual,
                }
            )
        io.atomic_json(
            run / "needle-depths.json",
            {
                "method": "runtime count_tokens of user prefix ending immediately before record; includes small chat-template overhead",
                "depths": depths,
            },
        )
        io.atomic_json(
            run / "common-prefix.json",
            {
                "sha256": hashlib.sha256(prefix.encode()).hexdigest(),
                "bytes": len(prefix.encode()),
                "filler_units": n,
                "turn1_prompt_tokens": actual,
            },
        )
        recorder.start()
        recorder.wait_ready()
        for q in queries:
            turn = q["turn"]
            text = prefix + q["question"]
            expected = count(text)
            budget = max_context - expected
            if budget < 1:
                raise RuntimeError(
                    "Insufficient context output reserve; preserve this diagnostic, do not silently shorten input"
                )
            messages = [{"role": "user", "content": text}]
            payload = {
                "model": model,
                "messages": messages,
                "max_tokens": budget,
                "reasoning_effort": args.reasoning_effort,
                "temperature": 1.0,
                "top_p": 0.95,
                "top_k": 20,
                "min_p": 0.0,
                "repeat_penalty": 1.0,
                "presence_penalty": 0.0,
                "seed": 380027,
                "cache_salt": salt,
                "cache_prompt": True,
            }
            with gzip.open(run / "raw" / f"turn{turn}.request.json.gz", "wt") as f:
                json.dump(payload, f)
            io.atomic_json(
                run / "state.json",
                {"status": "running", "turn": turn, "pid": os.getpid()},
            )
            before = http_json(base, "/status")
            if before.get("instance", {}).get("id") != instance["id"] or before.get(
                "active_requests"
            ):
                raise RuntimeError("Local instance changed or busy")
            io.atomic_json(run / "raw" / f"turn{turn}.status-before.json", before)
            sampler = telemetry.ResourceSampler(
                run / "raw" / f"turn{turn}.resources.jsonl",
                args.server_pid,
                5,
                90,
                pressure_abort,
            ).start()
            start = time.time()
            io.append_jsonl(
                run / "results.jsonl",
                {"event": "turn_start", "turn": turn, "start_epoch": start},
            )
            try:
                with (run / "raw" / f"turn{turn}.sse.jsonl").open("a") as f:

                    def event(x):
                        f.write(json.dumps(x) + "\n")
                        f.flush()

                    result = stream_llama_server_chat_turn(
                        base,
                        model,
                        messages,
                        max_tokens=budget,
                        reasoning_effort=args.reasoning_effort,
                        temperature=1.0,
                        top_p=0.95,
                        top_k=20,
                        min_p=0.0,
                        repeat_penalty=1.0,
                        presence_penalty=0.0,
                        seed=380027,
                        cache_salt=salt,
                        cache_prompt=True,
                        event_callback=event,
                    )
            finally:
                resources = sampler.stop()
            end = time.time()
            after = http_json(base, "/status")
            io.atomic_json(run / "raw" / f"turn{turn}.status-after.json", after)
            io.atomic_text(run / "raw" / f"turn{turn}.final.txt", result["content"])
            io.atomic_text(run / "raw" / f"turn{turn}.thinking.txt", result["thinking"])
            grade = parse_grade(result["content"], facts, q)
            result.pop("token_times", None)
            result.pop("content", None)
            result.pop("thinking", None)
            cache = result["cached_tokens"]
            total = result["prompt_tokens"]
            result.update(
                event="turn_end",
                turn=turn,
                start_epoch=start,
                end_epoch=end,
                expected_prompt_tokens=expected,
                output_limit=budget,
                cache_hit_fraction=cache / total if total else None,
                resources=resources,
                retrieval=grade,
                measurement_valid=bool(
                    result["done_received"]
                    and result["finish_reason"] == "stop"
                    and total == expected
                    and total > 0
                    and ((turn == 1 and cache == 0) or (turn == 2 and cache > 0))
                ),
                server_memory_actual_after=after.get("memory_actual"),
                common_prefix_sha256=hashlib.sha256(prefix.encode()).hexdigest(),
            )
            io.append_jsonl(run / "results.jsonl", result)
            rows.append(result)
            print(
                json.dumps(
                    {
                        "turn": turn,
                        "prompt_tokens": total,
                        "cached_tokens": cache,
                        "cache_hit_fraction": result["cache_hit_fraction"],
                        "ttft_seconds": result["ttft_seconds"],
                        "decode_tok_s": result["decode_tok_s"],
                        "retrieval": grade,
                        "measurement_valid": result["measurement_valid"],
                    }
                ),
                flush=True,
            )
        time.sleep(1.1)
        io.atomic_json(run / "runtime-after.json", http_json(base, "/status"))
    except BaseException as e:
        io.atomic_json(
            run / "state.json",
            {
                "status": "safety_stop"
                if safety_stop
                else ("interrupted" if isinstance(e, KeyboardInterrupt) else "failed"),
                "error": type(e).__name__ + ": " + str(e),
                "completed_turns": len(rows),
            },
        )
        raise
    finally:
        power_state = recorder.stop()
        io.atomic_json(run / "power-recorder.json", power_state)
        if rows:
            samples = telemetry.read_mactop_samples(recorder.raw_path)
            for row in rows:
                io.atomic_json(
                    run / "raw" / f"turn{row['turn']}.power.json",
                    telemetry.power_summary(
                        samples, row["start_epoch"], row["end_epoch"]
                    ),
                )
    checks = {
        "both_turns_terminal": len(rows) == 2,
        "cache_reused": len(rows) == 2
        and rows[0]["cached_tokens"] == 0
        and rows[1]["cached_tokens"] > 0,
        "measurement_valid": all(x["measurement_valid"] for x in rows),
        "single_recall": all(x["retrieval"]["single_hits"] == 4 for x in rows),
        "cross_recall": all(x["retrieval"]["cross_hits"] == 1 for x in rows),
        "identical_archive_prefix": len({x["common_prefix_sha256"] for x in rows}) == 1,
    }
    io.atomic_json(
        run / "scorecard.json", {"checks": checks, "passed": all(checks.values())}
    )
    io.atomic_json(
        run / "state.json",
        {
            "status": "complete"
            if all(checks.values())
            else "completed_with_failed_gates",
            "completed_turns": len(rows),
        },
    )


if __name__ == "__main__":
    main()
