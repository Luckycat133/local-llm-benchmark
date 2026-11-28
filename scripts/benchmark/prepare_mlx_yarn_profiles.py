#!/usr/bin/env python3
"""Create lightweight MLX YaRN profiles using symlinks to existing weights."""

from __future__ import annotations

import json
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MODEL_HF_ROOT = Path(os.environ.get("MODEL_HF_ROOT", str(Path.home() / ".cache" / "huggingface")))
SOURCE = Path(os.environ.get("QWEN38_Q8_MODEL_PATH", str(MODEL_HF_ROOT / "mlx-community/Qwen3.8-27B-8bit")))
PROFILE_ROOT = ROOT / "runs" / "_qwen38-mlx-yarn" / "profiles"


def write_json(path: Path, value: object) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, path)


def build(name: str, factor: float, max_positions: int) -> Path:
    target = PROFILE_ROOT / name
    target.mkdir(parents=True, exist_ok=True)
    for source in sorted(SOURCE.iterdir()):
        if not source.is_file() or source.name in {"config.json", "tokenizer_config.json"}:
            continue
        destination = target / source.name
        if destination.is_symlink() and destination.resolve() == source.resolve():
            continue
        if destination.exists() or destination.is_symlink():
            raise RuntimeError(f"refusing to replace unexpected profile file: {destination}")
        destination.symlink_to(source)

    config = json.loads((SOURCE / "config.json").read_text(encoding="utf-8"))
    text = config["text_config"]
    original_rope = text["rope_parameters"]
    text["max_position_embeddings"] = max_positions
    text["rope_parameters"] = {
        "type": "yarn",
        "factor": factor,
        "original_max_position_embeddings": 262144,
        "beta_fast": 32,
        "beta_slow": 1,
        "mscale": 1,
        "mscale_all_dim": 0,
        "mrope_interleaved": original_rope.get("mrope_interleaved", True),
        "mrope_section": original_rope.get("mrope_section", [11, 11, 10]),
        "partial_rotary_factor": original_rope.get("partial_rotary_factor", 0.25),
        "rope_theta": original_rope.get("rope_theta", 10000000),
    }
    write_json(target / "config.json", config)

    tokenizer = json.loads((SOURCE / "tokenizer_config.json").read_text(encoding="utf-8"))
    tokenizer["model_max_length"] = max_positions
    write_json(target / "tokenizer_config.json", tokenizer)
    return target


def main() -> None:
    profiles = {
        "yarn2": build("yarn2", 2.0, 524288),
        "yarn4": build("yarn4", 4.0, 1048576),
    }
    print(json.dumps({key: str(value) for key, value in profiles.items()}, indent=2))


if __name__ == "__main__":
    main()
