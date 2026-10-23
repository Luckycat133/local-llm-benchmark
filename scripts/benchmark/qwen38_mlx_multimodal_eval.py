#!/usr/bin/env python3
"""Small, resume-safe multimodal benchmark for local Qwen3.8 MLX weights."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "configs" / "qwen38_mlx_multimodal.json"


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def atomic_json(path: Path, value: Any) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def append_event(path: Path, value: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(value, ensure_ascii=False) + "\n")
        handle.flush()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def make_fixtures(run_dir: Path) -> dict[str, list[str]]:
    fixtures = run_dir / "fixtures"
    fixtures.mkdir(parents=True, exist_ok=True)

    receipt = Image.new("RGB", (1280, 820), "white")
    draw = ImageDraw.Draw(receipt)
    draw.rounded_rectangle((100, 70, 1180, 750), radius=28, outline="#111827", width=5)
    draw.text((170, 130), "VISION CHECKOUT", fill="#111827", font=font(62, True))
    draw.line((170, 225, 1110, 225), fill="#9ca3af", width=4)
    draw.text((170, 290), "ORDER    Q38-MLX", fill="#111827", font=font(48))
    draw.text((170, 405), "TOTAL    274.50", fill="#111827", font=font(48))
    draw.text((170, 520), "CODE     BLUE-7319", fill="#111827", font=font(48))
    draw.text((170, 650), "THANK YOU", fill="#2563eb", font=font(40, True))
    receipt_path = fixtures / "ocr_receipt.png"
    receipt.save(receipt_path)

    spatial = Image.new("RGB", (1280, 820), "#f8fafc")
    draw = ImageDraw.Draw(spatial)
    draw.ellipse((100, 90, 280, 270), fill="#ef4444")
    draw.rectangle((540, 320, 740, 520), fill="#2563eb")
    draw.polygon([(990, 680), (1100, 460), (1210, 680)], fill="#16a34a")
    for cx, cy in [(390, 630), (600, 120)]:
        points = []
        import math
        for index in range(10):
            radius = 72 if index % 2 == 0 else 31
            angle = -math.pi / 2 + index * math.pi / 5
            points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
        draw.polygon(points, fill="#eab308")
    spatial_path = fixtures / "spatial_shapes.png"
    spatial.save(spatial_path)

    chart_source = ROOT / "artifacts" / "Qwen3.8-Q8完整评测" / "图表" / "上下文吞吐.png"
    chart_path = fixtures / "chart_reading.png"
    shutil.copy2(chart_source, chart_path)

    comparison_paths = []
    for index, (label, count, color) in enumerate([("ALPHA", 3, "#ef4444"), ("BETA", 5, "#f97316")], 1):
        image = Image.new("RGB", (900, 700), "white")
        draw = ImageDraw.Draw(image)
        draw.text((55, 45), label, fill="#111827", font=font(68, True))
        for fruit_index in range(count):
            x = 95 + (fruit_index % 3) * 250
            y = 210 + (fruit_index // 3) * 230
            draw.ellipse((x, y, x + 150, y + 150), fill=color, outline="#7f1d1d", width=4)
            draw.line((x + 75, y, x + 85, y - 35), fill="#166534", width=10)
        image_path = fixtures / f"compare_{index}.png"
        image.save(image_path)
        comparison_paths.append(str(image_path))

    return {
        "ocr_receipt": [str(receipt_path)],
        "spatial_shapes": [str(spatial_path)],
        "chart_reading": [str(chart_path)],
        "multi_image_compare": comparison_paths,
    }


def extract_json(text: str) -> dict[str, Any] | None:
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    try:
        value = json.loads(match.group(0))
        return value if isinstance(value, dict) else None
    except json.JSONDecodeError:
        return None


def close_number(value: Any, expected: float, tolerance: float = 0.15) -> bool:
    try:
        return abs(float(value) - expected) <= tolerance
    except (TypeError, ValueError):
        return False


def score(case_id: str, text: str) -> dict[str, Any]:
    parsed = extract_json(text)
    checks: dict[str, bool]
    if case_id == "ocr_receipt":
        checks = {
            "order": parsed is not None and str(parsed.get("order", "")).upper() == "Q38-MLX",
            "total": parsed is not None and close_number(str(parsed.get("total", "")).replace("¥", ""), 274.50, 0.01),
            "code": parsed is not None and str(parsed.get("code", "")).upper() == "BLUE-7319",
        }
    elif case_id == "spatial_shapes":
        checks = {
            "red": parsed is not None and str(parsed.get("red_circle_position", "")).lower() == "upper-left",
            "blue": parsed is not None and str(parsed.get("blue_square_position", "")).lower() == "center",
            "green": parsed is not None and str(parsed.get("green_triangle_position", "")).lower() == "lower-right",
            "stars": parsed is not None and close_number(parsed.get("yellow_star_count"), 2, 0),
        }
    elif case_id == "chart_reading":
        checks = {
            "prefill_1k": parsed is not None and close_number(parsed.get("prefill_1k"), 259.5),
            "prefill_256k": parsed is not None and close_number(parsed.get("prefill_256k"), 112.6),
            "decode_256k": parsed is not None and close_number(parsed.get("decode_256k"), 8.9),
        }
    elif case_id == "multi_image_compare":
        checks = {
            "more": parsed is not None and str(parsed.get("image_with_more_fruit")) == "2",
            "difference": parsed is not None and close_number(parsed.get("fruit_count_difference"), 2, 0),
            "label_1": parsed is not None and str(parsed.get("image_1_label", "")).upper() == "ALPHA",
            "label_2": parsed is not None and str(parsed.get("image_2_label", "")).upper() == "BETA",
        }
    else:
        raise ValueError(f"unknown case: {case_id}")
    return {"parsed_json": parsed, "checks": checks, "passed": all(checks.values()), "score": sum(checks.values()) / len(checks)}


def active_large_model_processes() -> list[str]:
    result = subprocess.run(["ps", "ax", "-o", "pid=,command="], capture_output=True, text=True, check=True)
    markers = ("mlx_lm.server", "mlx_vlm", "ollama runner", "llama-server")
    return [line.strip() for line in result.stdout.splitlines() if any(marker in line for marker in markers) and "qwen38_mlx_multimodal_eval.py" not in line]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        samples = {
            "ocr_receipt": '{"order":"Q38-MLX","total":274.50,"code":"BLUE-7319"}',
            "spatial_shapes": '{"red_circle_position":"upper-left","blue_square_position":"center","green_triangle_position":"lower-right","yellow_star_count":2}',
            "chart_reading": '{"prefill_1k":259.5,"prefill_256k":112.6,"decode_256k":8.9}',
            "multi_image_compare": '{"image_with_more_fruit":2,"fruit_count_difference":2,"image_1_label":"ALPHA","image_2_label":"BETA"}',
        }
        outcomes = {case_id: score(case_id, text)["passed"] for case_id, text in samples.items()}
        print(json.dumps(outcomes, indent=2))
        return 0 if all(outcomes.values()) else 1

    config = json.loads(args.config.read_text(encoding="utf-8"))
    run_dir = ROOT / "runs" / config["run_id"]
    run_dir.mkdir(parents=True, exist_ok=True)
    results_path = run_dir / "results.jsonl"
    state_path = run_dir / "state.json"
    snapshot_path = run_dir / "config.snapshot.json"
    config_hash = file_sha256(args.config)

    if snapshot_path.exists() and file_sha256(snapshot_path) != config_hash:
        raise SystemExit("config snapshot differs; use a new run-id")
    if not snapshot_path.exists():
        shutil.copy2(args.config, snapshot_path)

    fixtures = make_fixtures(run_dir)
    completed: set[str] = set()
    if results_path.exists():
        for line in results_path.read_text(encoding="utf-8").splitlines():
            event = json.loads(line)
            if event.get("event") == "case_end" and event.get("status") == "success":
                completed.add(event["case_id"])

    state = {
        "schema_version": 1,
        "run_id": config["run_id"],
        "status": "prepared",
        "current_case": None,
        "completed_case_ids": sorted(completed),
        "config_hash": config_hash,
        "updated_at": now(),
    }
    atomic_json(state_path, state)
    atomic_json(run_dir / "environment.json", {
        "captured_at": now(),
        "platform": platform.platform(),
        "python": sys.version,
        "model_path": config["model_path"],
        "model_config_sha256": file_sha256(Path(config["model_path"]) / "config.json"),
        "model_index_sha256": file_sha256(Path(config["model_path"]) / "model.safetensors.index.json"),
        "mlx_vlm": subprocess.run([sys.executable, "-c", "import mlx_vlm; print(mlx_vlm.__version__)"], capture_output=True, text=True, check=True).stdout.strip(),
    })
    if args.prepare_only:
        print(run_dir)
        return 0

    competing = active_large_model_processes()
    if competing:
        print("Refusing to start while another local model process is active:", file=sys.stderr)
        print("\n".join(competing), file=sys.stderr)
        return 3
    if completed and not args.resume:
        raise SystemExit("completed cases exist; pass --resume")

    from mlx_vlm import generate, load
    from mlx_vlm.prompt_utils import apply_chat_template
    import mlx.core as mx

    state.update(status="loading", updated_at=now())
    atomic_json(state_path, state)
    append_event(results_path, {"event": "run_started", "at": now(), "model_path": config["model_path"]})
    load_started = time.perf_counter()
    model, processor = load(config["model_path"])
    load_seconds = time.perf_counter() - load_started
    append_event(results_path, {"event": "model_loaded", "at": now(), "load_seconds": load_seconds})

    for case in config["cases"]:
        case_id = case["case_id"]
        if case_id in completed:
            continue
        state.update(status="running", current_case=case_id, updated_at=now())
        atomic_json(state_path, state)
        images = fixtures[case_id]
        append_event(results_path, {"event": "case_started", "at": now(), "case_id": case_id, "images": images, "prompt": case["prompt"]})
        started = time.perf_counter()
        try:
            formatted = apply_chat_template(processor, model.config, case["prompt"], num_images=len(images), enable_thinking=False)
            result = generate(model, processor, formatted, image=images, max_tokens=config["max_tokens"], temperature=config["temperature"], verbose=False, enable_thinking=False)
            elapsed = time.perf_counter() - started
            assessment = score(case_id, result.text)
            raw_path = run_dir / "raw" / f"{case_id}.txt"
            raw_path.parent.mkdir(exist_ok=True)
            raw_path.write_text(result.text, encoding="utf-8")
            append_event(results_path, {
                "event": "case_end", "at": now(), "case_id": case_id, "status": "success",
                "wall_seconds": elapsed, "answer": result.text,
                "prompt_tokens": result.prompt_tokens, "generation_tokens": result.generation_tokens,
                "prompt_tok_s": result.prompt_tps, "generation_tok_s": result.generation_tps,
                "peak_memory_gb": result.peak_memory, "finish_reason": result.finish_reason,
                "score": assessment,
            })
            completed.add(case_id)
            state["completed_case_ids"] = sorted(completed)
            atomic_json(run_dir / "scorecard.json", {"updated_at": now(), "cases": {event["case_id"]: event["score"] for event in terminal_events(results_path)}})
        except Exception as error:
            append_event(results_path, {"event": "case_end", "at": now(), "case_id": case_id, "status": "runner_failure", "error": repr(error)})
            state.update(status="failed", current_case=None, updated_at=now())
            atomic_json(state_path, state)
            raise
        finally:
            mx.clear_cache()

    state.update(status="complete", current_case=None, completed_at=now(), updated_at=now())
    atomic_json(state_path, state)
    append_event(results_path, {"event": "run_completed", "at": now(), "completed_case_ids": sorted(completed)})
    print(run_dir)
    return 0


def terminal_events(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [event for event in (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()) if event.get("event") == "case_end" and event.get("status") == "success"]


if __name__ == "__main__":
    raise SystemExit(main())
