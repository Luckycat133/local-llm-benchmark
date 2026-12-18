#!/usr/bin/env python3
"""Independently audit completed MTP pairs and produce a fail-closed Agent gate."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

try:
    from scripts.benchmark import benchmark_io, dflash_common
except ModuleNotFoundError:
    import benchmark_io  # type: ignore[no-redef]
    import dflash_common  # type: ignore[no-redef]

ROOT = Path(__file__).resolve().parents[2]
EXPECTED_ROWS = list(dflash_common.EXPECTED_RETAIN_ROWS)
EXPECTED_MODELS = {
    "q4": "mlx-community/Qwen3.8-27B-OptiQ-4bit",
    "q8": "mlx-community/Qwen3.8-27B-8bit",
}


def require(condition: bool, message: str) -> None:
    # These evidence checks must run even with Python optimization enabled.
    if not condition:
        raise ValueError(f"MTP pair audit failed: {message}")


def audit(run: Path, model: str) -> dict[str, Any]:
    state = benchmark_io.read_json(run / "state.json")
    require(state.get("worker_finished") and state["status"] == "complete", "run did not complete")
    snapshot_path = run / "config.snapshot.json"
    snapshot = benchmark_io.read_json(snapshot_path)
    require(
        model in EXPECTED_MODELS and snapshot.get("model") == EXPECTED_MODELS[model],
        f"snapshot model {snapshot.get('model')!r} does not match label {model!r}",
    )
    require(snapshot["points"] == [[8192, 0], [8192, 1]], "unexpected benchmark points")
    require(snapshot["thinking_budget"] is None and snapshot["prefill_step_size"] == 256, "unexpected sampling parameters")
    require("duplicate engine trim removed" in snapshot["mtp_commit"], "expected engine trim fix was not recorded")
    rows = benchmark_io.read_jsonl(run / "results.jsonl")
    cases = [r for r in rows if r.get("event") == "case_end"]
    require(len(cases) == 2 and [r["mtp_depth"] for r in cases] == [0, 1], "expected one case per MTP depth in order")
    hashes: list[str] = []
    for row in cases:
        stem = f"8192-mtp{row['mtp_depth']}"
        hashes.append(benchmark_io.file_sha256(run / "raw" / f"{stem}.prompt.txt"))
        tokens = benchmark_io.read_jsonl(run / "raw" / f"{stem}.tokens.jsonl")
        require(len(tokens) == row["actual_output_tokens"] and tokens[-1]["done"], "token log count or terminal marker is invalid")
        require(row["actual_prompt_tokens"] == 8192 and row["cached_tokens"] == 0, "expected a cold 8192-token prompt")
        require(row["finish_reason"] == "stop" and row["terminal_event"], "case did not record a normal terminal event")
        actual_rows = dflash_common.parse_retain_rows(
            (run / "raw" / f"{stem}.response.txt").read_text(encoding="utf-8")
        )
        require(actual_rows == EXPECTED_ROWS, "response rows differ from the expected result")
        require(row["output_integrity"], "case reports invalid output")
        prefill_ok, decode_ok = dflash_common.verify_throughput_formulas(row)
        require(prefill_ok and decode_ok, "throughput values do not match recorded timing")
    require(hashes[0] == hashes[1], "pair prompt hashes differ")
    require(cases[1]["accepted_emitted"] > 0 and cases[1]["drafts_attempted"] > 0, "missing observed draft acceptance")
    return {
        "passed": True,
        "model": model,
        "run_id": run.name,
        "actual_drafts_accepted": cases[1]["accepted_emitted"],
        "drafts_attempted": cases[1]["drafts_attempted"],
        "prompt_sha256": hashes[0],
        "cases": cases,
        "decode_change_percent": 100 * (cases[1]["decode_tok_s"] / cases[0]["decode_tok_s"] - 1),
        "snapshot_sha256": benchmark_io.file_sha256(snapshot_path),
        "sampling_wrapper_sha256": snapshot["sampling_wrapper_sha256"],
        "scope": "8K direct engine pair; HTTP tools/cache still require current-runtime sanity",
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run-id", required=True)
    p.add_argument("--model", required=True, choices=["q4", "q8"])
    args = p.parse_args()
    require(Path(args.run_id).name == args.run_id, "expected a single run ID")
    run = ROOT / "runs" / args.run_id
    gate = audit(run, args.model)
    dflash_common.write_exclusive_json(run / "independent-pair-gate.json", gate)
    print(
        json.dumps(
            {
                "passed": True,
                "model": args.model,
                "decode_change_percent": gate["decode_change_percent"],
            }
        )
    )


if __name__ == "__main__":
    main()
