#!/usr/bin/env python3
"""Shared Matplotlib CJK typography, framing, pills, CSV readers, and figure persistence for report charts."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Mapping

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch

CJK_FONT_CANDIDATES: tuple[str, ...] = (
    "PingFang SC",
    "Hiragino Sans GB",
    "Arial Unicode MS",
    "Noto Sans CJK SC",
)


def resolve_cjk_font(default: str = "DejaVu Sans") -> str:
    installed = {font.name for font in font_manager.fontManager.ttflist}
    return next((name for name in CJK_FONT_CANDIDATES if name in installed), default)


def configure_cjk_style(extra_rc: Mapping[str, Any] | None = None, *, explicit_family: str | None = None) -> str:
    family = explicit_family or resolve_cjk_font()
    rc: dict[str, Any] = {
        "font.family": family,
        "axes.unicode_minus": False,
    }
    if extra_rc:
        rc.update(extra_rc)
    plt.rcParams.update(rc)
    return family


def read_utf8_csv(path: Path) -> list[dict[str, str]]:
    assert path.exists(), path
    with path.open(encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def write_utf8_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def make_widescreen_frame(
    title: str,
    subtitle: str,
    *,
    badge_text: str,
    badge_color: str = "#7043C6",
    subtitle_color: str = "#756983",
    title_y: float = 0.94,
    subtitle_y: float = 0.887,
) -> plt.Figure:
    fig = plt.figure(figsize=(16, 9), dpi=120)
    fig.text(0.065, title_y, title, fontsize=31, fontweight="bold")
    fig.text(0.065, subtitle_y, subtitle, fontsize=16, color=subtitle_color)
    fig.text(0.935, title_y, badge_text, ha="right", fontsize=17, color=badge_color)
    return fig


def draw_footer(fig: plt.Figure, text: str, *, x: float = 0.065, y: float = 0.043, color: str = "#756983", fontsize: float = 11.5) -> None:
    fig.text(x, y, text, fontsize=fontsize, color=color, ha="left")


def save_figure(fig: plt.Figure, destination_path: Path, *, facecolor: str = "white", dpi: int | None = 180) -> None:
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    kwargs: dict[str, Any] = {"facecolor": facecolor}
    if dpi is not None:
        kwargs["dpi"] = dpi
    try:
        fig.savefig(destination_path, **kwargs)
    finally:
        plt.close(fig)


def clean_axis(ax: plt.Axes, grid_color: str, grid_axis: str = "y") -> None:
    ax.grid(axis=grid_axis, color=grid_color, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(grid_color)


def draw_pill(
    fig: plt.Figure,
    x: float,
    y: float,
    width: float,
    title: str,
    value: str,
    *,
    note: str = "",
    color: str = "#432477",
    fill: str = "#F7F3FB",
    muted: str = "#756983",
) -> None:
    box = FancyBboxPatch(
        (x, y),
        width,
        0.105,
        boxstyle="round,pad=0.012,rounding_size=0.012",
        transform=fig.transFigure,
        facecolor=fill,
        edgecolor="#D8CBEA",
        linewidth=1.2,
    )
    fig.add_artist(box)
    fig.text(x + 0.018, y + 0.073, title, fontsize=11.5, color=muted)
    fig.text(x + 0.018, y + 0.029, value, fontsize=22, fontweight="bold", color=color)
    if note:
        fig.text(x + width - 0.018, y + 0.033, note, fontsize=10.5, color=muted, ha="right")
