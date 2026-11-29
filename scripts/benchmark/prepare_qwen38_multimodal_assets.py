#!/usr/bin/env python3
"""Generate compact, deterministic image/video fixtures for Qwen3.8 VLM tests."""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


if __package__:
    from . import benchmark_io
else:
    directory = str(Path(__file__).resolve().parent)
    if directory not in sys.path:
        sys.path.insert(0, directory)
    import benchmark_io

sha256 = benchmark_io.file_sha256


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = ROOT / "runs" / "qwen38-multimodal-assets-20260912"
FPS = 12
VIDEO_SIZE = (960, 540)


def font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if mono:
        candidates = ["/System/Library/Fonts/Menlo.ttc"]
    elif bold:
        candidates = [
            "/System/Library/Fonts/STHeiti Medium.ttc",
            "/System/Library/Fonts/Hiragino Sans GB.ttc",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        ]
    else:
        candidates = [
            "/System/Library/Fonts/STHeiti Light.ttc",
            "/System/Library/Fonts/Hiragino Sans GB.ttc",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
        ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def centered(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, text_font, fill: str) -> None:
    box = draw.textbbox((0, 0), text, font=text_font)
    draw.text((xy[0] - (box[2] - box[0]) / 2, xy[1] - (box[3] - box[1]) / 2), text, font=text_font, fill=fill)


def save(image: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, optimize=True)


def make_images(media: Path) -> list[dict[str, object]]:
    cases: list[dict[str, object]] = []

    image = Image.new("RGB", (1400, 900), "#f8fafc")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((120, 60, 1280, 840), 30, fill="white", outline="#0f172a", width=5)
    centered(draw, (700, 145), "青岚便利店", font(64, True), "#0f172a")
    draw.line((210, 215, 1190, 215), fill="#94a3b8", width=3)
    rows = [("订单编号", "QWEN-3827"), ("购买日期", "2026-09-12"), ("商品数量", "7"), ("总计", "¥638.40"), ("取货码", "松竹-5921")]
    for index, (label, value) in enumerate(rows):
        y = 270 + index * 100
        draw.text((230, y), label, font=font(40), fill="#475569")
        draw.text((650, y), value, font=font(42, True), fill="#111827")
    path = media / "image-01-cn-receipt.png"
    save(image, path)
    cases.append({
        "id": "image_cn_receipt",
        "modality": "image",
        "files": [path.name],
        "prompt": "读取小票，只返回订单编号、总计和取货码。",
        "expected": {"order": "QWEN-3827", "total": "638.40", "pickup_code": "松竹-5921"},
        "skills": ["chinese_ocr", "structured_extraction"],
    })

    image = Image.new("RGB", (1500, 920), "white")
    draw = ImageDraw.Draw(image)
    draw.text((90, 55), "2026 年区域出货量（台）", font=font(54, True), fill="#0f172a")
    headers = ["区域", "Q1", "Q2", "Q3", "Q4", "全年"]
    data = [
        ["华东", 128, 146, 171, 205, 650],
        ["华南", 115, 139, 158, 192, 604],
        ["华北", 104, 121, 149, 183, 557],
        ["西部", 88, 103, 127, 166, 484],
    ]
    x0, y0, cw, rh = 90, 170, 220, 120
    for col, value in enumerate(headers):
        draw.rectangle((x0 + col * cw, y0, x0 + (col + 1) * cw, y0 + rh), fill="#111827", outline="white", width=2)
        centered(draw, (x0 + col * cw + cw // 2, y0 + rh // 2), str(value), font(36, True), "white")
    for row, values in enumerate(data, 1):
        for col, value in enumerate(values):
            fill = "#eff6ff" if row % 2 else "#f8fafc"
            draw.rectangle((x0 + col * cw, y0 + row * rh, x0 + (col + 1) * cw, y0 + (row + 1) * rh), fill=fill, outline="#94a3b8", width=2)
            centered(draw, (x0 + col * cw + cw // 2, y0 + row * rh + rh // 2), str(value), font(34, col == 0), "#0f172a")
    path = media / "image-02-cn-table.png"
    save(image, path)
    cases.append({
        "id": "image_cn_table",
        "modality": "image",
        "files": [path.name],
        "prompt": "读取表格，返回全年出货量最高的区域、该区域全年数值，以及四个区域 Q4 合计。",
        "expected": {"top_region": "华东", "top_annual": 650, "q4_total": 746},
        "skills": ["table_reading", "aggregation"],
    })

    image = Image.new("RGB", (1500, 920), "#f8fafc")
    draw = ImageDraw.Draw(image)
    draw.text((100, 55), "长上下文 Prefill 速度", font=font(56, True), fill="#0f172a")
    plot = (150, 180, 1380, 780)
    draw.rectangle(plot, fill="white", outline="#cbd5e1", width=3)
    labels = ["1K", "32K", "128K", "256K", "512K"]
    values = [260, 221, 165, 113, 72]
    max_value = 280
    for tick in range(0, 281, 70):
        y = plot[3] - tick / max_value * (plot[3] - plot[1])
        draw.line((plot[0], y, plot[2], y), fill="#e2e8f0", width=2)
        draw.text((70, y - 18), str(tick), font=font(28), fill="#64748b")
    points = []
    for index, (label, value) in enumerate(zip(labels, values)):
        x = plot[0] + 120 + index * 250
        y = plot[3] - value / max_value * (plot[3] - plot[1])
        points.append((x, y))
        draw.text((x - 30, 805), label, font=font(30, True), fill="#475569")
    draw.line(points, fill="#615fff", width=8, joint="curve")
    for (x, y), value in zip(points, values):
        draw.ellipse((x - 13, y - 13, x + 13, y + 13), fill="#615fff")
        centered(draw, (x, int(y - 42)), str(value), font(29, True), "#312e81")
    draw.text((1120, 110), "tokens/s", font=font(30), fill="#64748b")
    path = media / "image-03-line-chart.png"
    save(image, path)
    cases.append({
        "id": "image_line_chart",
        "modality": "image",
        "files": [path.name],
        "prompt": "读取折线图，返回 128K、256K、512K 的速度，以及 1K 到 512K 的降幅百分比。",
        "expected": {"128k": 165, "256k": 113, "512k": 72, "decline_percent": 72.31},
        "tolerance": {"decline_percent": 0.1},
        "skills": ["chart_reading", "calculation"],
    })

    image = Image.new("RGB", (1400, 900), "#ecfeff")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((90, 70, 1310, 830), 30, fill="white", outline="#0891b2", width=5)
    centered(draw, (700, 140), "仓储机器人路线图", font(52, True), "#164e63")
    draw.rectangle((560, 340, 840, 580), fill="#dbeafe", outline="#2563eb", width=5)
    centered(draw, (700, 460), "充电站", font(42, True), "#1e3a8a")
    landmarks = [
        ((230, 230), "红色箱", "#ef4444"),
        ((1130, 230), "黄色门", "#eab308"),
        ((230, 700), "绿色桶", "#16a34a"),
        ((1130, 700), "紫色架", "#9333ea"),
    ]
    for (x, y), label, color in landmarks:
        draw.rounded_rectangle((x - 105, y - 70, x + 105, y + 70), 18, fill=color)
        centered(draw, (x, y), label, font(30, True), "white" if color != "#eab308" else "#422006")
    draw.line((700, 340, 700, 220), fill="#0f172a", width=8)
    draw.polygon([(680, 230), (720, 230), (700, 195)], fill="#0f172a")
    path = media / "image-04-spatial-map.png"
    save(image, path)
    cases.append({
        "id": "image_spatial_map",
        "modality": "image",
        "files": [path.name],
        "prompt": "以充电站为中心，返回红色箱、黄色门、绿色桶、紫色架所在方向，并指出箭头朝向。",
        "expected": {"red": "西北", "yellow": "东北", "green": "西南", "purple": "东南", "arrow": "北"},
        "skills": ["spatial_reasoning", "chinese_ocr"],
    })

    pair = []
    for number, (label, boxes, missing) in enumerate([
        ("盘点前", ["A17", "B04", "C29", "D11", "E08", "F32"], None),
        ("盘点后", ["A17", "B04", "C29", "E08", "F32"], "D11"),
    ], 1):
        image = Image.new("RGB", (1100, 780), "#f8fafc")
        draw = ImageDraw.Draw(image)
        draw.text((70, 45), label, font=font(58, True), fill="#0f172a")
        for index, code in enumerate(boxes):
            col, row = index % 3, index // 3
            x, y = 95 + col * 335, 190 + row * 260
            draw.rounded_rectangle((x, y, x + 245, y + 175), 18, fill="#f59e0b", outline="#92400e", width=4)
            centered(draw, (x + 122, y + 88), code, font(43, True, True), "#451a03")
        if missing:
            draw.text((70, 700), "有一个货箱被移走", font=font(30), fill="#64748b")
        path = media / f"image-05-warehouse-{number}.png"
        save(image, path)
        pair.append(path.name)
    cases.append({
        "id": "multi_image_warehouse",
        "modality": "multi_image",
        "files": pair,
        "prompt": "比较盘点前后两张图，返回被移走的货箱编号，以及前后数量差。",
        "expected": {"removed_box": "D11", "count_difference": 1},
        "skills": ["multi_image_comparison", "ocr"],
    })
    return cases


def encode_video(frames: list[Image.Image], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="qwen38-video-") as temporary:
        frame_dir = Path(temporary)
        for index, frame in enumerate(frames):
            frame.save(frame_dir / f"frame-{index:04d}.png")
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-framerate", str(FPS), "-i", str(frame_dir / "frame-%04d.png"),
                "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-pix_fmt", "yuv420p", "-map_metadata", "-1", "-movflags", "+faststart",
                str(path),
            ],
            check=True,
        )


def video_frame(background: str, title: str, subtitle: str = "") -> Image.Image:
    image = Image.new("RGB", VIDEO_SIZE, background)
    draw = ImageDraw.Draw(image)
    centered(draw, (480, 245), title, font(74, True), "white")
    if subtitle:
        centered(draw, (480, 360), subtitle, font(35), "white")
    return image


def make_videos(media: Path) -> list[dict[str, object]]:
    cases: list[dict[str, object]] = []

    frames = []
    for color, label in [("#dc2626", "红色"), ("#16a34a", "绿色"), ("#2563eb", "蓝色")]:
        frames.extend([video_frame(color, label)] * (2 * FPS))
    path = media / "video-01-color-order.mp4"
    encode_video(frames, path)
    cases.append({
        "id": "video_color_order",
        "modality": "video",
        "files": [path.name],
        "prompt": "按时间顺序返回三个全屏颜色。",
        "expected": {"sequence": ["红色", "绿色", "蓝色"]},
        "sampling": {"fps": 2.0, "duration_seconds": 6},
        "skills": ["temporal_order"],
    })

    frames = []
    total = 6 * FPS
    for index in range(total):
        image = Image.new("RGB", VIDEO_SIZE, "#f8fafc")
        draw = ImageDraw.Draw(image)
        draw.line((90, 420, 870, 420), fill="#94a3b8", width=6)
        x = 110 + int(700 * index / (total - 1))
        draw.ellipse((x - 55, 300, x + 55, 410), fill="#ef4444", outline="#991b1b", width=4)
        draw.rectangle((430, 120, 550, 240), fill="#2563eb")
        draw.text((55, 35), f"时间 {index / FPS:04.1f}s", font=font(29), fill="#334155")
        frames.append(image)
    path = media / "video-02-moving-object.mp4"
    encode_video(frames, path)
    cases.append({
        "id": "video_moving_object",
        "modality": "video",
        "files": [path.name],
        "prompt": "描述红色圆的移动方向、最终所在侧，并说明蓝色方块是否移动。",
        "expected": {"red_direction": "从左向右", "red_final_side": "右侧", "blue_moved": False},
        "sampling": {"fps": 2.0, "duration_seconds": 6},
        "skills": ["motion", "object_tracking"],
    })

    frames = []
    events = [
        ("步骤一", "打开闸门", "#0f766e"),
        ("步骤二", "机器人进入", "#7c3aed"),
        ("步骤三", "警示灯亮", "#b91c1c"),
    ]
    for heading, event, color in events:
        frames.extend([video_frame(color, heading, event)] * (2 * FPS))
    path = media / "video-03-event-order.mp4"
    encode_video(frames, path)
    cases.append({
        "id": "video_event_order",
        "modality": "video",
        "files": [path.name],
        "prompt": "按出现顺序返回三个事件，不要按步骤编号猜测。",
        "expected": {"events": ["打开闸门", "机器人进入", "警示灯亮"]},
        "sampling": {"fps": 2.0, "duration_seconds": 6},
        "skills": ["temporal_ocr", "event_order"],
    })

    frames = []
    total = 8 * FPS
    for index in range(total):
        seconds = index / FPS
        image = Image.new("RGB", VIDEO_SIZE, "#111827")
        draw = ImageDraw.Draw(image)
        centered(draw, (480, 160), "设备状态监控", font(49, True), "#cbd5e1")
        if 3.0 <= seconds < 4.0:
            draw.rounded_rectangle((210, 250, 750, 390), 24, fill="#fef3c7", outline="#f59e0b", width=5)
            centered(draw, (480, 320), "FRAME-7294", font(58, True, True), "#7c2d12")
        else:
            centered(draw, (480, 320), "运行正常", font(50), "#22c55e")
        draw.text((40, 485), f"{seconds:04.1f}s", font=font(29, mono=True), fill="#94a3b8")
        frames.append(image)
    path = media / "video-04-transient-code.mp4"
    encode_video(frames, path)
    cases.append({
        "id": "video_transient_code",
        "modality": "video",
        "files": [path.name],
        "prompt": "视频中短暂出现过什么代码？大约在哪个时间段出现？",
        "expected": {"code": "FRAME-7294", "start_seconds": 3.0, "end_seconds": 4.0},
        "tolerance": {"time_seconds": 0.6},
        "sampling": {"fps": 2.0, "duration_seconds": 8},
        "skills": ["temporal_ocr", "brief_event_retrieval"],
    })
    return cases


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() and not args.force:
        raise SystemExit(f"output already exists: {output}; pass --force to regenerate")
    if shutil.which("ffmpeg") is None:
        raise SystemExit("ffmpeg is required")
    media = output / "media"
    media.mkdir(parents=True, exist_ok=True)
    cases = make_images(media) + make_videos(media)
    for case in cases:
        case["file_evidence"] = [
            {
                "path": f"media/{name}",
                "bytes": (media / str(name)).stat().st_size,
                "sha256": sha256(media / str(name)),
            }
            for name in case["files"]
        ]
    manifest = {
        "schema_version": 1,
        "suite_id": "qwen38-multimodal-assets-20260912",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "prepared",
        "model_target": "Qwen3.8-27B MLX-VLM",
        "case_count": len(cases),
        "cases": cases,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    state = {
        "schema_version": 1,
        "run_id": manifest["suite_id"],
        "status": "prepared",
        "completed_case_ids": [],
        "updated_at": manifest["created_at"],
    }
    (output / "state.json").write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(output)
    print(f"prepared {len(cases)} cases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
