"""Make deterministic offline review archives. No uploads, model access or Git writes."""

from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REPORT = ROOT / "artifacts/Qwen4本机评测"
INDEX = REPORT / "数据与复现/体验室清单.json"
PRIVATE = re.compile(
    rb"/(?:Users|Volumes)/[^/\s]+/|file:/{3}|-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:sk-|hf_|AIza)[a-zA-Z0-9_-]{30,}|[\w.+-]+@(?:icloud|qq|gmail|outlook)\.com\b|Bearer [A-Za-z0-9._-]{24,}",
    re.I,
)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def checked(root, rel, digest=None):
    p = Path(rel)
    if (
        p.is_absolute()
        or not p.parts
        or any(
            x.startswith(".") or x in {"runs", "node_modules", "__pycache__"}
            for x in p.parts
        )
    ):
        raise ValueError(f"Unsafe member: {p}")
    f = root / p
    if f.resolve() != f or not f.is_file():
        raise ValueError(f"Not a regular local file: {p}")
    b = f.read_bytes()
    if digest and sha(b) != digest:
        raise ValueError(f"Hash mismatch: {p}")
    if PRIVATE.search(b):
        raise ValueError(f"Review private marker: {p}")
    return b


def gallery(web):
    files = {
        n: checked(HERE / "studio", n)
        for n in ("index.html", "studio.js", "studio-extra.js", "studio.css")
    }
    files["作品清单.json"] = checked(INDEX.parent, INDEX.name)
    demos = json.loads(files["作品清单.json"])
    if len(demos) != 21:
        raise ValueError("Expected 21 demos")
    for key, row in demos.items():
        if not re.fullmatch(r"[a-z0-9-]+", key) or row["path"] != f"demos/{key}.html":
            raise ValueError(key)
        files[row["path"]] = checked(web, row["path"], row["sha256"])
    for name, digest in json.loads((HERE / "studio/images.json").read_bytes()).items():
        if not re.fullmatch(r"assets/(shots/)?[A-Za-z0-9_-]+\.(png|jpg)", name):
            raise ValueError(name)
        files[name] = checked(web, name, digest)
    files[
        "打开说明.txt"
    ] = """解压后用支持 WebGL 的桌面浏览器打开 index.html。原题、视口和版本都在作品顶部。
七题首轮、两份续改、四种量化各两题、Inco 两题和后室两版，共 21 份。部分外部字体改为离线回退，具体见作品清单。
普通 4bit 火车停在 100% 是交付时的缺陷。后室建议用键鼠操作，Esc 释放鼠标。两个版本可能共享本地存档。
本包含模型生成的网页脚本，建议在独立的浏览器配置中离线体验。无需登录、上传或授予系统权限。
""".encode()
    return files


def reproduction():
    files = {}

    def add(p, digest=None):
        rel = p.relative_to(ROOT).as_posix()
        files[rel] = checked(ROOT, rel, digest)

    add(REPORT / "manifest.json")
    for row in json.loads((REPORT / "manifest.json").read_bytes())["files"]:
        if Path(row["path"]).suffix.lower() not in {
            ".md",
            ".csv",
            ".json",
            ".html",
            ".css",
            ".js",
            ".py",
            ".png",
            ".jpg",
            ".txt",
            ".svg",
            ".ts",
            ".mjs",
            ".webp",
            ".jsx",
            ".tsx",
        }:
            raise ValueError(row["path"])
        add(REPORT / row["path"], row["sha256"])
    add(HERE.parent / "build_qwen4_report.py")
    add(ROOT / "skills/local-model-acquisition/scripts/inspect_gguf_shards.py")
    for name in [
        "requirements.txt",
        "requirements-security.txt",
        "configs/mlx_speedbench_profiles.json",
        "docs/qwen4-reproduction.md",
        "docs/serial-handoff.md",
        "docs/native-campaign.md",
        "docs/office-review.md",
        "docs/verified-shards.md",
    ]:
        add(ROOT / name)
    for n in "benchmark_io benchmark_memory benchmark_telemetry bonsai_speed context_speed_sweep dflash_common export_native_frontend_eval mlx_profile_runner native_frontend_eval serial_handoff speculative_compare speedbench_backends verified_shards warm_multineedle_probe".split():
        add(ROOT / "scripts/benchmark" / f"{n}.py")
    for sub, names in {
        "native_campaign": "__init__ __main__ audit paper export_requests",
        "office_review": "__init__ __main__ classic cleanup_cases guest mailbox media metrics workspace",
    }.items():
        for name in names.split():
            add(ROOT / "scripts/benchmark" / sub / (name + ".py"))
    for n in "native_campaign native_frontend_eval office_review serial_handoff verified_shards qwen4_release".split():
        add(ROOT / "tests" / f"test_{n}.py")
    for name in ("package", "check_deck", "check_gallery", "check_game_route", "check_game_variants", "preview_pdf", "public_summary"):
        p = HERE / (name + ".py")
        add(p)
    for name in (
        "index.html",
        "studio.js",
        "studio-extra.js",
        "studio.css",
        "images.json",
    ):
        add(HERE / "studio" / name)
    frontend = ROOT / "frontend-comparison"
    tasks = sorted(frontend.glob("0[1245678]-*"))
    if len(tasks) != 7:
        raise ValueError("Missing frontend starters")
    for p in tasks:
        for n in [
            "prompt.txt",
            "starter/package.json",
            "starter/package-lock.json",
            "starter/index.html",
            "starter/src/main.js",
            "starter/src/style.css",
        ]:
            add(p / n)
    for name in ("evaluate_submission.py", "validate_agent_run.py"):
        add(frontend / "scripts/tools" / name)
    files[
        "从这里开始.txt"
    ] = """先看 artifacts/Qwen4本机评测/评测报告.html，再看 docs/qwen4-reproduction.md。
原始任务提示词和起始工程位于 frontend-comparison。体验室另包下载。
""".encode()
    return files


def archive(dest, files):
    files["SHA256SUMS.txt"] = "".join(
        f"{sha(b)}  {name}\n" for name, b in sorted(files.items())
    ).encode()
    with zipfile.ZipFile(dest, "x") as z:
        for name, b in sorted(files.items()):
            item = zipfile.ZipInfo(name)
            item.external_attr = 0o100644 << 16
            z.writestr(item, b, compress_type=zipfile.ZIP_DEFLATED, compresslevel=8)
    with zipfile.ZipFile(dest) as z:
        if (
            z.testzip()
            or sorted(z.namelist()) != sorted(files)
            or any(z.read(n) != b for n, b in files.items())
        ):
            raise ValueError("ZIP verification failed")
    print(sha(dest.read_bytes()), dest.name, len(files))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("kind", choices=["gallery", "reproduction"])
    ap.add_argument("output", type=Path)
    ap.add_argument("--web", type=Path, help="Directory containing demos/ and assets/")
    a = ap.parse_args()
    if a.kind == "gallery" and not a.web:
        ap.error("gallery requires --web")
    archive(
        a.output, gallery(a.web.resolve()) if a.kind == "gallery" else reproduction()
    )
