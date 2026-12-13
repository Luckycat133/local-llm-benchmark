"""Compare decoded video and compressed audio separately. No file mutation."""
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
from .workspace import digest


def stream_hashes(path):
    path = str(Path(path).resolve(strict=True))
    probe = subprocess.check_output(
        ["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-show_streams",
         "-of", "json", path], stderr=subprocess.DEVNULL)
    streams = json.loads(probe)["streams"]
    video = next(s for s in streams if s["codec_type"] == "video")
    frames = subprocess.check_output(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-xerror", "-protocol_whitelist",
         "file", "-i", path, "-map", "0:v:0", "-fps_mode", "passthrough",
         "-f", "framemd5", "-"], stderr=subprocess.DEVNULL)
    hashes = b"".join(bytes.fromhex(line.rsplit(b",", 1)[-1].strip().decode())
                      for line in frames.splitlines() if line and not line.startswith(b"#"))
    if not hashes or len(hashes) % 16:
        raise ValueError("invalid decoded frame data")
    audio = []
    for track in (s for s in streams if s["codec_type"] == "audio"):
        packets = subprocess.check_output(
            ["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-select_streams",
             str(track["index"]), "-show_packets", "-show_entries", "packet=data_hash",
             "-show_data_hash", "sha256", "-of", "csv=p=0", path], stderr=subprocess.DEVNULL)
        if b"SHA256:" not in packets:
            raise ValueError("missing audio hashes")
        audio.append(hashlib.sha256(packets).digest())
    return {"file": digest(Path(path)), "bytes": Path(path).stat().st_size, "frames": hashes, "audio": audio,
            "format": tuple(video[k] for k in ("width", "height", "pix_fmt"))}


def compare(rows):
    evidence = []
    for i, j in itertools.combinations(range(len(rows)), 2):
        a, b = sorted((i, j), key=lambda k: len(rows[k]["frames"]))
        short, long = rows[a], rows[b]
        if short["format"] != long["format"]:
            continue
        pos = long["frames"].find(short["frames"])
        while pos >= 0 and pos % 16:
            pos = long["frames"].find(short["frames"], pos + 1)
        if pos < 0:
            continue
        kind = "copy" if short["file"] == long["file"] else (
            "same" if short["frames"] == long["frames"] else "part")
        evidence.append({"short": a, "long": b, "video": kind, "offset_frames": pos // 16,
                         "whole_audio_packets_equal": short["audio"] == long["audio"]
                         if short["audio"] or long["audio"] else None})
    unique = {row["file"]: row["bytes"] for row in rows}
    extra = sum(row["bytes"] for row in rows) - sum(unique.values())
    return {"files": len(rows), "duplicate_bytes": extra, "audio_tracks": [len(r["audio"]) for r in rows],
            "frame_counts": [len(r["frames"]) // 16 for r in rows], "pairs": evidence}
