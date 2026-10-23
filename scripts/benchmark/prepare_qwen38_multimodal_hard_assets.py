#!/usr/bin/env python3
"""Generate a compact medium-hard multimodal fixture set for Qwen3.8."""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw

from prepare_qwen38_multimodal_assets import (
    FPS,
    ROOT,
    VIDEO_SIZE,
    centered,
    encode_video,
    font,
    save,
    sha256,
)


DEFAULT_OUTPUT = ROOT / "runs" / "qwen38-multimodal-assets-hard-20260912"


def make_images(media: Path) -> list[dict[str, object]]:
    cases: list[dict[str, object]] = []

    # OCR + arithmetic + distractors: the answer is not printed as a single field.
    image = Image.new("RGB", (1500, 1050), "#f1f5f9")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((120, 55, 1380, 995), 28, fill="white", outline="#0f172a", width=5)
    centered(draw, (750, 125), "云杉设备服务单", font(58, True), "#0f172a")
    draw.text((190, 190), "单号  SV-3827-91", font=font(33), fill="#475569")
    draw.text((960, 190), "日期  2026-09-12", font=font(31), fill="#475569")
    headers = ["项目", "数量", "单价", "小计"]
    rows = [
        ["传感器 A7", "3", "¥128.00", "¥384.00"],
        ["耐热线缆", "5", "¥46.00", "¥230.00"],
        ["校准服务", "1", "¥180.00", "¥180.00"],
    ]
    x = [190, 720, 900, 1110]
    for i, label in enumerate(headers):
        draw.text((x[i], 270), label, font=font(34, True), fill="#1e293b")
    draw.line((185, 325, 1315, 325), fill="#64748b", width=3)
    for row_index, row in enumerate(rows):
        y = 360 + row_index * 92
        for col, value in enumerate(row):
            draw.text((x[col], y), value, font=font(32, col == 0), fill="#0f172a")
    draw.line((185, 650, 1315, 650), fill="#cbd5e1", width=3)
    totals = [
        ("商品与服务合计", "¥794.00"),
        ("会员优惠（合计的 12%）", "待计算"),
        ("运费", "¥26.00"),
    ]
    for i, (label, value) in enumerate(totals):
        y = 685 + i * 62
        draw.text((710, y), label, font=font(29), fill="#475569")
        draw.text((1130, y), value, font=font(30, True), fill="#0f172a")
    draw.rounded_rectangle((185, 865, 650, 945), 14, fill="#fef3c7")
    centered(draw, (417, 905), "取件口令：雾杉-6418", font(31, True), "#78350f")
    draw.text((760, 880), "应付 = 合计 - 优惠 + 运费", font=font(28), fill="#7c3aed")
    path = media / "hard-image-01-service-order.png"
    save(image, path)
    cases.append({
        "id": "hard_image_invoice_reasoning",
        "difficulty": "medium_hard",
        "modality": "image",
        "files": [path.name],
        "prompt": "读取服务单并计算最终应付金额。返回单号、优惠金额、应付金额和取件口令；金额保留两位小数。不要把待计算当成答案。",
        "expected": {"order": "SV-3827-91", "discount": "95.28", "payable": "724.72", "pickup_code": "雾杉-6418"},
        "skills": ["dense_chinese_ocr", "arithmetic", "distractor_resistance"],
    })

    # Chart + footnote + conditional selection.
    image = Image.new("RGB", (1500, 1000), "#f8fafc")
    draw = ImageDraw.Draw(image)
    draw.text((85, 45), "四条产线周报", font=font(54, True), fill="#0f172a")
    draw.text((85, 110), "目标：产量 ≥ 900 且返工率 < 3.0%", font=font(30), fill="#475569")
    lines = [
        ("甲线", 960, 3.4, "夜班温控告警"),
        ("乙线", 910, 2.6, "正常"),
        ("丙线", 880, 1.8, "正常"),
        ("丁线", 940, 2.9, "抽检发现：其中 70 件需返工"),
    ]
    x0, y0, row_h = 85, 205, 145
    widths = [230, 245, 245, 610]
    headers = ["产线", "报告产量", "返工率", "备注"]
    cursor = x0
    for label, width in zip(headers, widths):
        draw.rectangle((cursor, y0, cursor + width, y0 + 90), fill="#1e293b", outline="white", width=2)
        centered(draw, (cursor + width // 2, y0 + 45), label, font(31, True), "white")
        cursor += width
    for ri, row in enumerate(lines):
        cursor = x0
        values = [row[0], str(row[1]), f"{row[2]:.1f}%", row[3]]
        for ci, (value, width) in enumerate(zip(values, widths)):
            y = y0 + 90 + ri * row_h
            draw.rectangle((cursor, y, cursor + width, y + row_h), fill="#ffffff" if ri % 2 == 0 else "#eff6ff", outline="#94a3b8", width=2)
            if ci == 3:
                draw.text((cursor + 18, y + 48), value, font=font(26), fill="#0f172a")
            else:
                centered(draw, (cursor + width // 2, y + row_h // 2), value, font(32, ci == 0), "#0f172a")
            cursor += width
    draw.rounded_rectangle((85, 900, 1415, 970), 14, fill="#ede9fe")
    draw.text((115, 919), "评选规则：备注中的明确返工数量须从报告产量扣除后，再判断产量门槛。", font=font(27, True), fill="#5b21b6")
    path = media / "hard-image-02-production-dashboard.png"
    save(image, path)
    cases.append({
        "id": "hard_image_chart_rule_binding",
        "difficulty": "medium_hard",
        "modality": "image",
        "files": [path.name],
        "prompt": "按图中完整规则判断哪些产线达标，并给出每条达标产线用于判断的有效产量和返工率。",
        "expected": {"qualified": [{"line": "乙线", "effective_output": 910, "rework_rate": "2.6%"}]},
        "skills": ["table_reasoning", "footnote_binding", "conditional_filtering"],
    })

    # Multi-image change detection with add/remove/move and a visual distractor.
    layouts = [
        ("调整前", {"A17": (130, 220), "B04": (430, 220), "C29": (730, 220), "D11": (1030, 220), "E08": (280, 540), "F32": (820, 540)}),
        ("调整后", {"A17": (130, 220), "B04": (430, 220), "C29": (730, 220), "G55": (1030, 220), "E08": (820, 540), "F32": (280, 540)}),
    ]
    pair: list[str] = []
    for index, (title, layout) in enumerate(layouts, 1):
        image = Image.new("RGB", (1400, 900), "#f8fafc")
        draw = ImageDraw.Draw(image)
        draw.text((70, 45), title, font=font(54, True), fill="#0f172a")
        draw.text((980, 65), "箭头仅表示巡检方向", font=font(25), fill="#64748b")
        draw.line((1020, 125, 1270, 125), fill="#64748b", width=5)
        draw.polygon([(1270, 125), (1235, 105), (1235, 145)], fill="#64748b")
        for code, (xpos, ypos) in layout.items():
            fill = "#f59e0b" if code != "G55" else "#22c55e"
            draw.rounded_rectangle((xpos, ypos, xpos + 235, ypos + 165), 18, fill=fill, outline="#78350f", width=4)
            centered(draw, (xpos + 117, ypos + 82), code, font(42, True, True), "#451a03")
        path = media / f"hard-image-03-inventory-{index}.png"
        save(image, path)
        pair.append(path.name)
    cases.append({
        "id": "hard_multi_image_inventory_changes",
        "difficulty": "hard",
        "modality": "multi_image",
        "files": pair,
        "prompt": "比较两张盘点图：分别返回被移除、新增和交换位置的货箱。忽略巡检方向箭头。交换位置请作为一对返回。",
        "expected": {"removed": "D11", "added": "G55", "swapped": ["E08", "F32"]},
        "skills": ["multi_image_alignment", "change_detection", "distractor_resistance"],
    })
    return cases


def base_video_frame(seconds: float) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", VIDEO_SIZE, "#eef2ff")
    draw = ImageDraw.Draw(image)
    draw.text((28, 20), f"{seconds:04.1f}s", font=font(24, mono=True), fill="#64748b")
    return image, draw


def make_videos(media: Path) -> list[dict[str, object]]:
    cases: list[dict[str, object]] = []

    # Crossing trajectories plus occlusion: identity must be retained through the overlap.
    frames = []
    total = 8 * FPS
    for i in range(total):
        seconds = i / FPS
        image, draw = base_video_frame(seconds)
        t = i / (total - 1)
        red_x = 110 + int(720 * t)
        blue_x = 830 - int(720 * t)
        draw.ellipse((red_x - 45, 225, red_x + 45, 315), fill="#ef4444", outline="#7f1d1d", width=4)
        draw.rectangle((blue_x - 45, 225, blue_x + 45, 315), fill="#2563eb", outline="#1e3a8a", width=4)
        # An opaque gate hides both objects around the crossing point.
        draw.rectangle((425, 160, 535, 390), fill="#334155", outline="#0f172a", width=4)
        centered(draw, (480, 420), "灰色闸门会遮挡物体", font(28), "#475569")
        frames.append(image)
    path = media / "hard-video-01-crossing-occlusion.mp4"
    encode_video(frames, path)
    cases.append({
        "id": "hard_video_crossing_occlusion",
        "difficulty": "hard",
        "modality": "video",
        "files": [path.name],
        "prompt": "跟踪红色圆和蓝色方块，即使中途被灰色闸门遮挡。分别返回它们的起点侧、终点侧和移动方向。",
        "expected": {"red": {"start": "左", "end": "右", "direction": "从左向右"}, "blue": {"start": "右", "end": "左", "direction": "从右向左"}},
        "sampling": {"fps": 3.0, "duration_seconds": 8},
        "skills": ["object_tracking", "occlusion_reasoning", "temporal_consistency"],
    })

    # Temporal binding: three codes appear; only the code coincident with amber alarm counts.
    frames = []
    total = 10 * FPS
    for i in range(total):
        seconds = i / FPS
        image = Image.new("RGB", VIDEO_SIZE, "#111827")
        draw = ImageDraw.Draw(image)
        centered(draw, (480, 95), "设备巡检记录", font(43, True), "#e2e8f0")
        code = "SYS-2041" if 1.0 <= seconds < 2.0 else "CAL-8830" if 4.2 <= seconds < 5.2 else "NET-5716" if 7.0 <= seconds < 8.0 else "运行正常"
        amber = 4.0 <= seconds < 5.7
        panel_fill = "#f59e0b" if amber else "#1e293b"
        draw.rounded_rectangle((185, 205, 775, 375), 24, fill=panel_fill, outline="#f8fafc", width=4)
        centered(draw, (480, 290), code, font(56, True, code != "运行正常"), "#111827" if amber else "#f8fafc")
        status = "琥珀色告警" if amber else "状态正常"
        centered(draw, (480, 440), status, font(31, True), "#fbbf24" if amber else "#22c55e")
        draw.text((35, 495), f"{seconds:04.1f}s", font=font(25, mono=True), fill="#94a3b8")
        frames.append(image)
    path = media / "hard-video-02-alert-code-binding.mp4"
    encode_video(frames, path)
    cases.append({
        "id": "hard_video_alert_code_binding",
        "difficulty": "hard",
        "modality": "video",
        "files": [path.name],
        "prompt": "视频出现多个代码。只返回与琥珀色告警同时出现的代码，以及该代码可见的大致起止时间；不要返回其他代码。",
        "expected": {"code": "CAL-8830", "start_seconds": 4.2, "end_seconds": 5.2},
        "tolerance": {"time_seconds": 0.6},
        "sampling": {"fps": 3.0, "duration_seconds": 10},
        "skills": ["temporal_ocr", "event_attribute_binding", "distractor_resistance"],
    })

    # Event ordering with a repeated state and a short intrusion.
    frames = []
    total = 9 * FPS
    for i in range(total):
        seconds = i / FPS
        image = Image.new("RGB", VIDEO_SIZE, "#f8fafc")
        draw = ImageDraw.Draw(image)
        if seconds < 2.0:
            label, color = "A 门开启", "#0f766e"
        elif seconds < 3.0:
            label, color = "叉车进入", "#7c3aed"
        elif seconds < 5.0:
            label, color = "A 门关闭", "#0f766e"
        elif seconds < 5.5:
            label, color = "人员短暂经过", "#dc2626"
        elif seconds < 7.0:
            label, color = "B 门开启", "#2563eb"
        else:
            label, color = "叉车离开", "#7c3aed"
        draw.rounded_rectangle((145, 130, 815, 400), 30, fill=color)
        centered(draw, (480, 265), label, font(55, True), "white")
        draw.text((35, 495), f"{seconds:04.1f}s", font=font(25, mono=True), fill="#64748b")
        frames.append(image)
    path = media / "hard-video-03-event-sequence.mp4"
    encode_video(frames, path)
    cases.append({
        "id": "hard_video_event_sequence",
        "difficulty": "medium_hard",
        "modality": "video",
        "files": [path.name],
        "prompt": "按时间顺序列出全部事件，并指出持续时间最短的事件。不要把同一扇门的开启和关闭合并。",
        "expected": {"events": ["A 门开启", "叉车进入", "A 门关闭", "人员短暂经过", "B 门开启", "叉车离开"], "shortest": "人员短暂经过"},
        "sampling": {"fps": 4.0, "duration_seconds": 9},
        "skills": ["fine_grained_event_order", "brief_event_retrieval", "state_transition"],
    })
    return cases


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        raise SystemExit(f"output already exists: {output}; use a new run id instead of overwriting evidence")
    if shutil.which("ffmpeg") is None:
        raise SystemExit("ffmpeg is required")
    media = output / "media"
    media.mkdir(parents=True, exist_ok=False)
    cases = make_images(media) + make_videos(media)
    for case in cases:
        case["file_evidence"] = [
            {"path": f"media/{name}", "bytes": (media / str(name)).stat().st_size, "sha256": sha256(media / str(name))}
            for name in case["files"]
        ]
    created_at = datetime.now(timezone.utc).isoformat()
    manifest = {
        "schema_version": 1,
        "suite_id": output.name,
        "created_at": created_at,
        "status": "prepared",
        "model_target": "Qwen3.8-27B MLX-VLM",
        "case_count": len(cases),
        "recommended_subset": [
            "hard_image_invoice_reasoning",
            "hard_multi_image_inventory_changes",
            "hard_video_crossing_occlusion",
            "hard_video_alert_code_binding",
        ],
        "cases": cases,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    state = {"schema_version": 1, "run_id": manifest["suite_id"], "status": "prepared", "completed_case_ids": [], "updated_at": created_at}
    (output / "state.json").write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(output)
    print(f"prepared {len(cases)} cases; recommended subset: {len(manifest['recommended_subset'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
