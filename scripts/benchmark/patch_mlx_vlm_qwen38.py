#!/usr/bin/env python3
"""Apply the MLX 0.32 scalar-repeat compatibility fix used by Qwen3.8 VLM."""

from __future__ import annotations

from pathlib import Path

import mlx_vlm


OLD = "cu_seqlens.append(mx.repeat(seq_len, grid_thw[i, 0]))"
NEW = "cu_seqlens.append(mx.repeat(seq_len, int(grid_thw[i, 0].item())))"


def main() -> None:
    target = Path(mlx_vlm.__file__).parent / "models" / "qwen3_vl" / "vision.py"
    source = target.read_text()
    if NEW in source:
        print(f"already patched: {target}")
        return
    if OLD not in source:
        raise SystemExit(f"expected source pattern not found: {target}")
    target.write_text(source.replace(OLD, NEW, 1))
    print(f"patched: {target}")


if __name__ == "__main__":
    main()
