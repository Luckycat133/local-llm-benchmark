#!/usr/bin/env python3
"""Resume-safe four-point hard multimodal evaluation through MLX-VLM's OpenAI API."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "configs" / "qwen38_mlx_multimodal_hard4.json"
SERVER_LOG = Path("/Users/jack/.local/state/mlx-qwen38/server.err.log")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_json(path: Path, value: Any) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def append_event(path: Path, value: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False) + "\n")
        handle.flush()


def get_json(url: str, timeout: int = 10) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        value = json.load(response)
    if not isinstance(value, dict):
        raise ValueError(f"expected object from {url}")
    return value


def post_json(url: str, body: dict[str, Any], timeout: int) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        value = json.load(response)
    if not isinstance(value, dict):
        raise ValueError("response is not a JSON object")
    return value


def extract_json(text: str) -> dict[str, Any] | None:
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    try:
        value = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def norm(value: Any) -> str:
    return re.sub(r"\s+", "", str(value)).lower()


def singleton(value: Any) -> Any:
    return value[0] if isinstance(value, list) and len(value) == 1 else value


def number(value: Any) -> float | None:
    try:
        return float(str(value).replace("¥", "").replace("%", ""))
    except (TypeError, ValueError):
        return None


def close(value: Any, expected: float, tolerance: float) -> bool:
    parsed = number(value)
    return parsed is not None and abs(parsed - expected) <= tolerance


def score(case_id: str, answer: str) -> dict[str, Any]:
    parsed = extract_json(answer)
    if case_id == "hard_image_invoice_reasoning":
        checks = {
            "order": parsed is not None and norm(parsed.get("order")) == "sv-3827-91",
            "discount": parsed is not None and close(parsed.get("discount"), 95.28, 0.01),
            "payable": parsed is not None and close(parsed.get("payable"), 724.72, 0.01),
            "pickup_code": parsed is not None and norm(parsed.get("pickup_code")) == norm("雾杉-6418"),
        }
    elif case_id == "hard_multi_image_inventory_changes":
        swapped = parsed.get("swapped", []) if parsed else []
        if isinstance(swapped, str):
            swapped = re.findall(r"[A-Z]\d+", swapped.upper())
        checks = {
            "removed": parsed is not None and norm(singleton(parsed.get("removed"))) == "d11",
            "added": parsed is not None and norm(singleton(parsed.get("added"))) == "g55",
            "swapped": isinstance(swapped, list) and {norm(item) for item in swapped} == {"e08", "f32"},
        }
    elif case_id == "hard_video_crossing_occlusion":
        red = parsed.get("red", {}) if parsed else {}
        blue = parsed.get("blue", {}) if parsed else {}
        checks = {
            "red_start": isinstance(red, dict) and norm(red.get("start")) in {"左", "left"},
            "red_end": isinstance(red, dict) and norm(red.get("end")) in {"右", "right"},
            "red_direction": isinstance(red, dict) and norm(red.get("direction")) in {norm("从左向右"), "lefttoright", "right"},
            "blue_start": isinstance(blue, dict) and norm(blue.get("start")) in {"右", "right"},
            "blue_end": isinstance(blue, dict) and norm(blue.get("end")) in {"左", "left"},
            "blue_direction": isinstance(blue, dict) and norm(blue.get("direction")) in {norm("从右向左"), "righttoleft", "left"},
        }
    elif case_id == "hard_video_alert_code_binding":
        checks = {
            "code": parsed is not None and norm(parsed.get("code")) == "cal-8830",
            "start_seconds": parsed is not None and close(parsed.get("start_seconds"), 4.2, 0.6),
            "end_seconds": parsed is not None and close(parsed.get("end_seconds"), 5.2, 0.6),
        }
    elif case_id == "hard_video_event_sequence":
        events = parsed.get("events", []) if parsed else []
        expected = ["a门开启", "叉车进入", "a门关闭", "人员短暂经过", "b门开启", "叉车离开"]
        checks = {
            "event_order": isinstance(events, list) and [norm(item) for item in events] == expected,
            "shortest": parsed is not None and norm(parsed.get("shortest")) == "人员短暂经过",
        }
    else:
        raise ValueError(f"unknown case {case_id}")
    return {
        "parsed_json": parsed,
        "checks": checks,
        "passed": all(checks.values()),
        "score": sum(checks.values()) / len(checks),
    }


PROMPTS = {
    "hard_image_invoice_reasoning": (
        "读取服务单并计算最终应付金额。只返回 JSON，键为 order、discount、payable、pickup_code；"
        "金额保留两位小数。不要把待计算或中间小计当成答案。"
    ),
    "hard_multi_image_inventory_changes": (
        "按给出的先后顺序比较两张盘点图。只返回 JSON，键为 removed、added、swapped；"
        "swapped 必须是包含两个货箱编号的数组。忽略巡检方向箭头。"
    ),
    "hard_video_crossing_occlusion": (
        "跟踪红色圆和蓝色方块，即使中途被灰色闸门遮挡。只返回 JSON，格式为"
        "{\"red\":{\"start\":...,\"end\":...,\"direction\":...},"
        "\"blue\":{\"start\":...,\"end\":...,\"direction\":...}}。"
    ),
    "hard_video_alert_code_binding": (
        "视频出现多个代码。只返回与琥珀色告警同时出现的代码及其可见的大致起止秒数。"
        "只返回 JSON，键为 code、start_seconds、end_seconds，不要返回其他代码。"
    ),
    "hard_video_event_sequence": (
        "按时间顺序列出视频中的全部事件，并指出持续时间最短的事件。不要把同一扇门的开启和关闭合并。"
        "只返回 JSON，键为 events、shortest；events 必须是按发生顺序排列的字符串数组。"
    ),
}


def active_benchmark_processes() -> list[str]:
    result = subprocess.run(["ps", "ax", "-o", "pid=,command="], capture_output=True, text=True, check=True)
    markers = ("mlx_four_point_eval.py", "mlx_yarn_queue.py", "qwen38_mlx_multimodal_eval.py")
    return [line.strip() for line in result.stdout.splitlines() if any(marker in line for marker in markers)]


def server_pid() -> int:
    result = subprocess.run(
        ["pgrep", "-f", "mlx_vlm.server.*Qwen3.8-27B-8bit"], capture_output=True, text=True
    )
    pids = [int(value) for value in result.stdout.split()]
    # A logging wrapper such as `... 2>&1 | tee ...` can leave both its shell
    # and the actual Python server in the pgrep result. Sample the process that
    # owns the runtime rather than rejecting a correctly logged launch.
    python_pids = []
    for pid in pids:
        command = subprocess.run(
            ["ps", "-p", str(pid), "-o", "comm="], capture_output=True, text=True
        ).stdout.strip().lower()
        if "python" in command:
            python_pids.append(pid)
    if len(python_pids) == 1:
        pids = python_pids
    if len(pids) != 1:
        raise RuntimeError(f"expected exactly one Qwen3.8 MLX-VLM server, found {pids}")
    return pids[0]


def sample_rss(pid: int, stop: threading.Event, samples: list[dict[str, Any]]) -> None:
    while not stop.wait(1):
        result = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True)
        try:
            rss_kib = int(result.stdout.strip())
        except ValueError:
            continue
        samples.append({"at": now(), "server_rss_gib": rss_kib / 1024 / 1024})


def completed_events(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        event = json.loads(line)
        if event.get("event") == "case_end" and event.get("status") == "success":
            result[event["case_id"]] = event
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--rescore", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        samples = {
            "hard_image_invoice_reasoning": '{"order":"SV-3827-91","discount":"95.28","payable":"724.72","pickup_code":"雾杉-6418"}',
            "hard_multi_image_inventory_changes": '{"removed":"D11","added":"G55","swapped":["F32","E08"]}',
            "hard_video_crossing_occlusion": '{"red":{"start":"左","end":"右","direction":"从左向右"},"blue":{"start":"右","end":"左","direction":"从右向左"}}',
            "hard_video_alert_code_binding": '{"code":"CAL-8830","start_seconds":4.2,"end_seconds":5.2}',
            "hard_video_event_sequence": '{"events":["A门开启","叉车进入","A门关闭","人员短暂经过","B门开启","叉车离开"],"shortest":"人员短暂经过"}',
        }
        checks = {case_id: score(case_id, text)["passed"] for case_id, text in samples.items()}
        print(json.dumps(checks, ensure_ascii=False, indent=2))
        return 0 if all(checks.values()) else 1

    config_path = args.config.resolve()
    config = json.loads(config_path.read_text(encoding="utf-8"))
    manifest_path = (ROOT / config["asset_manifest"]).resolve()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_cases = {case["id"]: case for case in manifest["cases"]}
    run_dir = ROOT / "runs" / config["run_id"]
    run_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(exist_ok=True)
    results_path = run_dir / "results.jsonl"
    state_path = run_dir / "state.json"
    snapshot_path = run_dir / "config.snapshot.json"
    manifest_snapshot = run_dir / "asset-manifest.snapshot.json"

    if snapshot_path.exists() and sha256(snapshot_path) != sha256(config_path):
        raise SystemExit("config snapshot differs; use a new run-id")
    if manifest_snapshot.exists() and sha256(manifest_snapshot) != sha256(manifest_path):
        raise SystemExit("asset manifest snapshot differs; use a new run-id")
    if not snapshot_path.exists():
        snapshot_path.write_bytes(config_path.read_bytes())
    if not manifest_snapshot.exists():
        manifest_snapshot.write_bytes(manifest_path.read_bytes())

    if args.rescore:
        revised = {}
        for case_id in config["case_ids"]:
            answer_path = raw_dir / f"{case_id}.answer.txt"
            if not answer_path.exists():
                continue
            assessment = score(case_id, answer_path.read_text(encoding="utf-8"))
            revised[case_id] = assessment
            append_event(results_path, {
                "event": "score_revision", "at": now(), "case_id": case_id,
                "reason": "accept equivalent singleton arrays and unambiguous direction shorthand",
                "score": assessment,
            })
        atomic_json(run_dir / "scorecard.json", {
            "updated_at": now(),
            "scoring_revision": 2,
            "cases": revised,
            "passed_cases": sum(bool(value["passed"]) for value in revised.values()),
            "total_cases": len(config["case_ids"]),
            "component_checks_passed": sum(sum(value["checks"].values()) for value in revised.values()),
            "component_checks_total": sum(len(value["checks"]) for value in revised.values()),
        })
        print(run_dir / "scorecard.json")
        return 0

    finished = completed_events(results_path)
    if finished and not args.resume:
        raise SystemExit("completed cases exist; pass --resume")
    competing = active_benchmark_processes()
    if competing:
        raise SystemExit("another benchmark is active:\n" + "\n".join(competing))

    pid = server_pid()
    health = get_json(config["base_url"].rstrip("/") + "/health")
    if health.get("status") != "healthy":
        raise SystemExit(f"MLX-VLM is not healthy: {health}")

    for case_id in config["case_ids"]:
        case = manifest_cases[case_id]
        for evidence in case["file_evidence"]:
            path = manifest_path.parent / evidence["path"]
            if not path.is_file() or path.stat().st_size != evidence["bytes"] or sha256(path) != evidence["sha256"]:
                raise SystemExit(f"asset verification failed: {path}")

    atomic_json(run_dir / "environment.json", {
        "captured_at": now(),
        "platform": platform.platform(),
        "python": sys.version,
        "mlx_vlm": subprocess.run([sys.executable, "-c", "import mlx_vlm; print(mlx_vlm.__version__)"], capture_output=True, text=True, check=True).stdout.strip(),
        "server_pid": pid,
        "server_health": health,
        "config_sha256": sha256(config_path),
        "asset_manifest_sha256": sha256(manifest_path),
    })

    completed = set(finished)
    state = {
        "schema_version": 1,
        "run_id": config["run_id"],
        "status": "running",
        "current_case": None,
        "completed_case_ids": sorted(completed),
        "updated_at": now(),
    }
    atomic_json(state_path, state)
    append_event(results_path, {"event": "run_started", "at": now(), "resume": args.resume, "server_pid": pid})

    endpoint = config["base_url"].rstrip("/") + "/v1/chat/completions"
    try:
        for case_id in config["case_ids"]:
            if case_id in completed:
                continue
            case = manifest_cases[case_id]
            state.update(current_case=case_id, updated_at=now())
            atomic_json(state_path, state)
            content = []
            media_paths = []
            transport = []
            for relative in case["files"]:
                media_path = (manifest_path.parent / "media" / relative).resolve()
                media_paths.append(str(media_path))
                if case["modality"] == "video":
                    content.append({"type": "video_url", "video_url": {"url": media_path.as_uri()}})
                    transport.append("video_url")
                else:
                    # mlx-vlm 0.6.8 accepts local videos as file:// URIs but passes
                    # image_url strings straight to PIL, which requires a filesystem path.
                    content.append({"type": "image_url", "image_url": {"url": str(media_path)}})
                    transport.append("image_url")
            content.append({"type": "text", "text": PROMPTS[case_id]})
            body = {
                "model": config["model"],
                "messages": [{"role": "user", "content": content}],
                "temperature": config["temperature"],
                "max_tokens": config["max_tokens"],
                "stream": False,
            }
            atomic_json(raw_dir / f"{case_id}.request.json", body)
            append_event(results_path, {
                "event": "case_started", "at": now(), "case_id": case_id,
                "modality": case["modality"], "transport": transport, "media": media_paths,
            })
            log_offset = SERVER_LOG.stat().st_size if SERVER_LOG.exists() else 0
            samples: list[dict[str, Any]] = []
            stop = threading.Event()
            sampler = threading.Thread(target=sample_rss, args=(pid, stop, samples), daemon=True)
            sampler.start()
            started = time.perf_counter()
            try:
                response = post_json(endpoint, body, int(config["request_timeout_seconds"]))
                elapsed = time.perf_counter() - started
            finally:
                stop.set()
                sampler.join(timeout=3)
            atomic_json(raw_dir / f"{case_id}.response.json", response)
            message = response["choices"][0]["message"]
            answer = message.get("content") or message.get("reasoning_content") or message.get("reasoning")
            if not isinstance(answer, str) or not answer.strip():
                raise ValueError(f"{case_id}: response has no text answer")
            (raw_dir / f"{case_id}.answer.txt").write_text(answer.strip() + "\n", encoding="utf-8")
            if SERVER_LOG.exists():
                with SERVER_LOG.open("rb") as handle:
                    handle.seek(log_offset)
                    (raw_dir / f"{case_id}.server.log").write_bytes(handle.read())
            assessment = score(case_id, answer)
            usage = response.get("usage", {})
            event = {
                "event": "case_end", "at": now(), "case_id": case_id, "status": "success",
                "modality": case["modality"], "transport": transport, "wall_seconds": elapsed,
                "usage": usage, "finish_reason": response["choices"][0].get("finish_reason"),
                "server_rss_peak_gib": max((sample["server_rss_gib"] for sample in samples), default=None),
                "score": assessment,
            }
            append_event(results_path, event)
            completed.add(case_id)
            state["completed_case_ids"] = sorted(completed)
            score_events = completed_events(results_path)
            atomic_json(run_dir / "scorecard.json", {
                "updated_at": now(),
                "cases": {key: value["score"] for key, value in score_events.items()},
                "passed_cases": sum(bool(value["score"]["passed"]) for value in score_events.values()),
                "total_cases": len(config["case_ids"]),
            })
            atomic_json(raw_dir / f"{case_id}.resources.json", {"samples": samples})
    except Exception as error:
        if state.get("current_case"):
            append_event(results_path, {
                "event": "case_end", "at": now(), "case_id": state["current_case"],
                "status": "runner_failure", "error": f"{type(error).__name__}: {error}",
            })
        append_event(results_path, {"event": "run_failed", "at": now(), "case_id": state.get("current_case"), "error": f"{type(error).__name__}: {error}"})
        state.update(status="failed", current_case=None, updated_at=now())
        atomic_json(state_path, state)
        raise

    state.update(status="complete", current_case=None, completed_at=now(), updated_at=now())
    atomic_json(state_path, state)
    append_event(results_path, {"event": "run_completed", "at": now(), "completed_case_ids": sorted(completed)})
    print(run_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
