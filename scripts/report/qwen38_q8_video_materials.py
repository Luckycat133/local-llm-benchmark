#!/usr/bin/env python3
"""Build edit-ready Qwen3.8 Q8 video cards from reviewed local evidence."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "artifacts" / "Qwen3.8-Q8完整评测"
MATERIALS = PACKAGE / "录制素材"
CARDS = MATERIALS / "答题对照"
MEDIA = MATERIALS / "多模态原题"
DEMOS = MATERIALS / "网页演示"

PURPLE = "#7043C6"
PURPLE_DARK = "#392260"
LAVENDER = "#F3EFF9"
TEXT = "#282138"
MUTED = "#756983"
GREEN = "#218B63"
AMBER = "#D9822B"
WHITE = "#FFFFFF"

FONT_CANDIDATES = [
    Path("/System/Library/Fonts/PingFang.ttc"),
    Path("/System/Library/Fonts/Hiragino Sans GB.ttc"),
    Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
]
FONT_PATH = next(path for path in FONT_CANDIDATES if path.exists())


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    index = 1 if bold and FONT_PATH.suffix == ".ttc" else 0
    return ImageFont.truetype(str(FONT_PATH), size=size, index=index)


def text(draw: ImageDraw.ImageDraw, xy: tuple[int, int], value: str, size: int,
         color: str = TEXT, bold: bool = False, anchor: str | None = None) -> None:
    draw.text(xy, value, font=font(size, bold), fill=color, anchor=anchor)


def rounded(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], fill: str,
            outline: str = "#DCCFEB", radius: int = 28, width: int = 2) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def contain(path: Path, size: tuple[int, int], background: str = WHITE) -> Image.Image:
    image = Image.open(path).convert("RGB")
    fitted = ImageOps.contain(image, size, Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", size, background)
    canvas.paste(fitted, ((size[0] - fitted.width) // 2, (size[1] - fitted.height) // 2))
    return canvas


def frame(video: Path, timestamp: float, output: Path) -> None:
    subprocess.run([
        "ffmpeg", "-loglevel", "error", "-y", "-ss", f"{timestamp:.2f}",
        "-i", str(video), "-frames:v", "1", str(output),
    ], check=True)


def header(canvas: Image.Image, title: str, subtitle: str, status: str, status_color: str) -> ImageDraw.ImageDraw:
    draw = ImageDraw.Draw(canvas)
    text(draw, (92, 70), title, 62, bold=True)
    text(draw, (94, 148), subtitle, 28, MUTED)
    rounded(draw, (1575, 62, 1828, 132), "#FFFFFF", status_color, 34, 3)
    text(draw, (1702, 97), status, 29, status_color, True, "mm")
    return draw


def card_invoice() -> None:
    canvas = Image.new("RGB", (1920, 1080), WHITE)
    draw = header(canvas, "复杂服务单：金额算对，单号读错", "中文密集OCR + 计算 + 干扰信息", "未整题通过", AMBER)
    source = contain(MEDIA / "复杂服务单.png", (1050, 775), "#F7F5FA")
    canvas.paste(source, (72, 225))
    rounded(draw, (1170, 225, 1848, 1000), LAVENDER)
    text(draw, (1230, 280), "模型回答", 32, bold=True)
    text(draw, (1230, 345), "order", 24, MUTED)
    text(draw, (1450, 345), "794.00", 34, AMBER, True)
    text(draw, (1230, 420), "discount", 24, MUTED)
    text(draw, (1450, 420), "95.28  正确", 30, GREEN, True)
    text(draw, (1230, 495), "payable", 24, MUTED)
    text(draw, (1450, 495), "724.72  正确", 30, GREEN, True)
    text(draw, (1230, 570), "pickup_code", 24, MUTED)
    text(draw, (1450, 570), "雾杉-6418  正确", 28, GREEN, True)
    draw.line((1230, 655, 1780, 655), fill="#D8CBEA", width=2)
    text(draw, (1230, 700), "正确单号", 24, MUTED)
    text(draw, (1230, 755), "SV-3827-91", 40, PURPLE_DARK, True)
    text(draw, (1230, 845), "分项 3 / 4", 30, PURPLE_DARK, True)
    text(draw, (1230, 905), "错误：把金额 794 当成单号", 25, AMBER)
    canvas.save(CARDS / "答题对照-复杂服务单.png")


def video_strip(video: Path, timestamps: list[float], temp: Path, size: tuple[int, int]) -> Image.Image:
    frames = []
    for index, timestamp in enumerate(timestamps):
        path = temp / f"frame-{index}.png"
        frame(video, timestamp, path)
        frames.append(ImageOps.fit(Image.open(path).convert("RGB"), size, Image.Resampling.LANCZOS))
    strip = Image.new("RGB", (size[0], size[1] * len(frames)), WHITE)
    for index, image in enumerate(frames):
        strip.paste(image, (0, index * size[1]))
    return strip


def card_alert(temp: Path) -> None:
    canvas = Image.new("RGB", (1920, 1080), WHITE)
    draw = header(canvas, "视频告警绑定：代码正确，时间窗过宽", "跨帧OCR + 告警事件绑定", "1 / 3 分项", AMBER)
    strip = video_strip(MEDIA / "告警代码绑定.mp4", [3.2, 4.6, 5.8], temp, (990, 245))
    canvas.paste(strip, (80, 230))
    rounded(draw, (1125, 230, 1840, 965), LAVENDER)
    text(draw, (1185, 285), "模型回答", 31, bold=True)
    text(draw, (1185, 355), "代码", 24, MUTED)
    text(draw, (1430, 355), "CAL-8830  正确", 30, GREEN, True)
    text(draw, (1185, 435), "起止时间", 24, MUTED)
    text(draw, (1430, 435), "3.0–6.0秒", 34, AMBER, True)
    draw.line((1185, 535, 1780, 535), fill="#D8CBEA", width=2)
    text(draw, (1185, 585), "正确时间窗", 24, MUTED)
    text(draw, (1185, 645), "4.2–5.2秒", 40, PURPLE_DARK, True)
    text(draw, (1185, 735), "容差", 24, MUTED)
    text(draw, (1430, 735), "±0.6秒", 32, PURPLE_DARK, True)
    text(draw, (1185, 825), "结论", 24, MUTED)
    text(draw, (1185, 875), "看到了告警，但时序定位不精确", 26, AMBER, True)
    canvas.save(CARDS / "答题对照-告警代码绑定.png")


def card_sequence(temp: Path) -> None:
    canvas = Image.new("RGB", (1920, 1080), WHITE)
    draw = header(canvas, "原生视频事件排序：6个事件全对", "直接提交MP4 · 识别短暂事件", "2 / 2 分项", GREEN)
    timestamps = [0.8, 2.0, 3.2, 4.5, 6.1, 7.7]
    frames = []
    for index, timestamp in enumerate(timestamps):
        path = temp / f"seq-{index}.png"
        frame(MEDIA / "事件顺序与短暂事件.mp4", timestamp, path)
        frames.append(ImageOps.fit(Image.open(path).convert("RGB"), (470, 260), Image.Resampling.LANCZOS))
    labels = ["A门开启", "叉车进入", "A门关闭", "人员短暂经过", "B门开启", "叉车离开"]
    for index, (image, label) in enumerate(zip(frames, labels)):
        col, row = index % 3, index // 3
        x, y = 95 + col * 580, 245 + row * 350
        canvas.paste(image, (x, y))
        rounded(draw, (x, y + 268, x + 470, y + 325), WHITE, "#D8CBEA", 18, 2)
        text(draw, (x + 235, y + 296), f"{index + 1}. {label}", 24, PURPLE_DARK, True, "mm")
    rounded(draw, (560, 950, 1360, 1025), "#E6F5EE", "#B9E3D0", 28, 2)
    text(draw, (960, 988), "最短事件：人员短暂经过  ·  正确", 29, GREEN, True, "mm")
    canvas.save(CARDS / "答题对照-事件顺序.png")


def thumbnail(temp: Path) -> None:
    source = temp / "thumb-source.png"
    frame(DEMOS / "水滴之城-交互演示.mp4", 11.0, source)
    bg = ImageOps.fit(Image.open(source).convert("RGB"), (1280, 720), Image.Resampling.LANCZOS)
    bg = ImageEnhance.Brightness(bg).enhance(0.38).filter(ImageFilter.GaussianBlur(1.2))
    overlay = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    odraw.rectangle((0, 0, 1280, 720), fill=(21, 10, 38, 70))
    odraw.rounded_rectangle((55, 48, 1225, 672), radius=34, outline=(196, 160, 255, 190), width=3)
    composed = Image.alpha_composite(bg.convert("RGBA"), overlay)
    draw = ImageDraw.Draw(composed)
    text(draw, (92, 92), "Qwen3.8 27B Q8", 60, WHITE, True)
    text(draw, (92, 185), "本地实测", 92, WHITE, True)
    rounded(draw, (88, 330, 725, 520), "#F4EEFF", "#DCC8FF", 32, 3)
    text(draw, (130, 360), "DFlash", 46, PURPLE_DARK, True)
    text(draw, (130, 420), "2.22×", 84, PURPLE, True)
    text(draw, (92, 588), "原生视频  ·  256K  ·  Agent", 34, WHITE, True)
    composed.convert("RGB").save(MATERIALS / "封面候选.png", quality=95)


def main() -> None:
    CARDS.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="qwen38-q8-video-") as directory:
        temp = Path(directory)
        card_invoice()
        card_alert(temp)
        card_sequence(temp)
        thumbnail(temp)
    for output in sorted(CARDS.glob("*.png")):
        print(output)
    print(MATERIALS / "封面候选.png")


if __name__ == "__main__":
    main()
