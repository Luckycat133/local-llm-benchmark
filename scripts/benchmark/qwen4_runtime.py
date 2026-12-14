#!/usr/bin/env python3
"""Shared runtime helpers, preflight checks, and command builders for Qwen4 Splash suites."""

from __future__ import annotations

import copy
import json
import os
import shutil
import socket
import subprocess
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

try:
    import psutil  # type: ignore
except ImportError:  # pragma: no cover
    psutil = None

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = REPO_ROOT / "configs" / "mlx_speedbench_profiles.json"
DEFAULT_PROFILE = "qwen4-splash-unsloth-radix"
USER_MODEL_LIBRARY_ROOT_FILE = Path("~/.config/local-llm-benchmark/model_library_root")
FALLBACK_MODEL_LIBRARY_CANDIDATE = Path("~/.cache/local-llm-models")
LONG_CONTEXT_384K_TOKENS = 393216
AUTO_LONG_CONTEXT_MAX_MEMORY = "36G"

BOOLEAN_SPLASH_FLAGS = {
    "--offline",
    "--language-only",
    "--help",
    "-h",
}

VALUE_SPLASH_FLAGS = {
    "--model",
    "--model-dir",
    "--draft-model",
    "--port",
    "--host",
    "--max-context",
    "--max-concurrent-requests",
    "--weights",
    "--kv-format",
    "--state-format",
    "--cached-states",
    "--verify-rows",
    "--idle-release",
    "--max-cache-disk",
    "--max-memory",
    "--activations",
    "--burst-edit",
}


def resolve_model_library_root(
    env: Mapping[str, str] | None = None,
    *,
    user_config_file: Path | None = None,
) -> Path:
    """Resolve model library root: $MODEL_LIBRARY_ROOT -> ~/.config/local-llm-benchmark/model_library_root -> ~/.cache/local-llm-models."""
    environ = os.environ if env is None else env
    raw_env = environ.get("MODEL_LIBRARY_ROOT", "").strip()
    if raw_env:
        return Path(os.path.expanduser(raw_env))
    cfg_file = (
        user_config_file
        if user_config_file is not None
        else Path(os.path.expanduser(str(USER_MODEL_LIBRARY_ROOT_FILE)))
    )
    if cfg_file.is_file():
        configured = cfg_file.read_text(encoding="utf-8").strip()
        if configured:
            return Path(os.path.expanduser(configured))
    return Path(os.path.expanduser(str(FALLBACK_MODEL_LIBRARY_CANDIDATE)))


def _expand_template_value(value: Any, model_library_root: str) -> Any:
    if isinstance(value, str):
        return value.replace("${MODEL_LIBRARY_ROOT}", model_library_root)
    if isinstance(value, list):
        return [_expand_template_value(item, model_library_root) for item in value]
    if isinstance(value, dict):
        return {
            k: _expand_template_value(v, model_library_root)
            for k, v in value.items()
        }
    return value


def load_qwen4_profile(
    profile_name: str = DEFAULT_PROFILE,
    config_path: str | Path = DEFAULT_CONFIG_PATH,
    *,
    model_library_root: str | Path | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Load a profile from mlx_speedbench_profiles.json and expand ${MODEL_LIBRARY_ROOT}."""
    cfg_path = Path(config_path)
    with cfg_path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    models = data.get("models", {})
    if profile_name not in models:
        available = sorted(models.keys())
        raise KeyError(f"Profile {profile_name!r} not found in {cfg_path}; available: {available}")

    root = (
        Path(os.path.expanduser(str(model_library_root)))
        if model_library_root is not None
        else resolve_model_library_root(env=env)
    )
    expanded = _expand_template_value(copy.deepcopy(models[profile_name]), str(root))
    expanded["profile_name"] = profile_name
    expanded["model_library_root"] = str(root)
    return expanded


def _parse_flag_tokens(tokens: Sequence[str]) -> tuple[list[str], list[tuple[str, str | None]]]:
    """Split command prefix (e.g. ['splash', 'serve']) and ordered (flag, value_or_None) items."""
    prefix: list[str] = []
    flags: list[tuple[str, str | None]] = []
    i = 0
    n = len(tokens)
    while i < n and not tokens[i].startswith("-"):
        prefix.append(tokens[i])
        i += 1
    while i < n:
        tok = tokens[i]
        if tok.startswith("-"):
            if "=" in tok:
                flag, val = tok.split("=", 1)
                flags.append((flag, val))
                i += 1
            elif tok in BOOLEAN_SPLASH_FLAGS:
                flags.append((tok, None))
                i += 1
            elif tok in VALUE_SPLASH_FLAGS:
                val = tokens[i + 1] if i + 1 < n else ""
                flags.append((tok, val))
                i += 2
            elif i + 1 < n and not tokens[i + 1].startswith("-"):
                flags.append((tok, tokens[i + 1]))
                i += 2
            else:
                flags.append((tok, None))
                i += 1
        else:
            prefix.append(tok)
            i += 1
    return prefix, flags


def _upsert_flag(flags: list[tuple[str, str | None]], flag: str, value: str | None) -> None:
    """Replace existing occurrences of flag in place (deduplicating) or append at end."""
    first_idx: int | None = None
    new_flags: list[tuple[str, str | None]] = []
    for f, v in flags:
        if f == flag:
            if first_idx is None:
                first_idx = len(new_flags)
                new_flags.append((flag, value))
        else:
            new_flags.append((f, v))
    if first_idx is None:
        new_flags.append((flag, value))
    flags[:] = new_flags


def _dedupe_flags(flags: Sequence[tuple[str, str | None]]) -> list[tuple[str, str | None]]:
    """Deduplicate flags keeping the first position and latest value."""
    result: list[tuple[str, str | None]] = []
    for flag, val in flags:
        _upsert_flag(result, flag, val)
    return result


def _has_flag(flags: Sequence[tuple[str, str | None]], flag: str) -> bool:
    return any(f == flag for f, _ in flags)


def _get_flag_value(flags: Sequence[tuple[str, str | None]], flag: str) -> str | None:
    for f, v in flags:
        if f == flag:
            return v
    return None


def build_splash_serve_cmd(
    profile: Mapping[str, Any] | str,
    *,
    port: int | str | None = None,
    max_memory: str | None = None,
    max_cache_disk: str | None = None,
    burst_edit: bool | str = False,
    offline: bool = False,
    context_tokens: int | None = None,
    extra_args: Sequence[str] | None = None,
) -> list[str]:
    """Build a deduplicated `splash serve` argv list from a profile dict or name."""
    prof = load_qwen4_profile(profile) if isinstance(profile, str) else profile
    base_cmd = list(prof.get("server_launch", {}).get("command", []))
    if not base_cmd:
        raise ValueError("Profile is missing server_launch.command")

    prefix, raw_flags = _parse_flag_tokens(base_cmd)
    flags = _dedupe_flags(raw_flags)

    if extra_args:
        extra_prefix, extra_parsed = _parse_flag_tokens(list(extra_args))
        prefix.extend(extra_prefix)
        for ef, ev in extra_parsed:
            _upsert_flag(flags, ef, ev)

    if port is not None:
        _upsert_flag(flags, "--port", str(port))

    if max_cache_disk is not None:
        _upsert_flag(flags, "--max-cache-disk", str(max_cache_disk))

    effective_max_memory = max_memory
    if (
        context_tokens is not None
        and int(context_tokens) >= LONG_CONTEXT_384K_TOKENS
        and effective_max_memory is None
        and not _has_flag(flags, "--max-memory")
    ):
        effective_max_memory = AUTO_LONG_CONTEXT_MAX_MEMORY

    if effective_max_memory is not None:
        _upsert_flag(flags, "--max-memory", str(effective_max_memory))

    if burst_edit is True or burst_edit == "on":
        _upsert_flag(flags, "--burst-edit", "on")
    elif burst_edit == "off":
        _upsert_flag(flags, "--burst-edit", "off")

    if offline:
        _upsert_flag(flags, "--offline", None)

    argv: list[str] = list(prefix)
    for f, v in flags:
        argv.append(f)
        if v is not None:
            argv.append(v)
    return argv


def _find_binary(name: str, fallback: str) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    fb = Path(os.path.expanduser(fallback))
    if fb.exists() and os.access(fb, os.X_OK):
        return str(fb)
    return None


def _check_splash_burst_edit_support(splash_bin: str | None) -> bool:
    if not splash_bin:
        return False
    try:
        proc = subprocess.run(
            [splash_bin, "serve", "--help"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
        return "--burst-edit" in combined
    except (OSError, subprocess.SubprocessError):
        return False


def _inspect_model_dir(path_str: str | None) -> dict[str, Any]:
    if not path_str:
        return {
            "path": None,
            "exists": False,
            "config_json": False,
            "safetensors_count": 0,
            "tokenizer_files": [],
            "has_tokenizer_json": False,
        }
    p = Path(path_str)
    exists = p.is_dir()
    config_json = (p / "config.json").is_file() if exists else False
    safetensors_count = len(list(p.glob("*.safetensors"))) if exists else 0
    tok_candidates = [
        "tokenizer.json",
        "tiktoken.model",
        "tokenizer_config.json",
        "chat_template.jinja",
    ]
    tokenizer_files = [name for name in tok_candidates if exists and (p / name).is_file()]
    return {
        "path": str(p),
        "exists": exists,
        "config_json": config_json,
        "safetensors_count": safetensors_count,
        "tokenizer_files": tokenizer_files,
        "has_tokenizer_json": "tokenizer.json" in tokenizer_files,
    }


def preflight_check(
    profile_name: str = DEFAULT_PROFILE,
    *,
    check_port: bool = False,
    config_path: str | Path = DEFAULT_CONFIG_PATH,
    model_library_root: str | Path | None = None,
) -> dict[str, Any]:
    """Non-invasive, read-only preflight verification for a Qwen4 Splash profile."""
    profile = load_qwen4_profile(
        profile_name=profile_name,
        config_path=config_path,
        model_library_root=model_library_root,
    )
    cmd = build_splash_serve_cmd(profile)
    _, flags = _parse_flag_tokens(cmd)
    model_dir_path = _get_flag_value(flags, "--model-dir")
    draft_dir_path = _get_flag_value(flags, "--draft-model")
    port_str = _get_flag_value(flags, "--port") or str(
        profile.get("server_launch", {}).get("port", 11571)
    )
    port = int(port_str)
    offline_enabled = _has_flag(flags, "--offline")

    model_info = _inspect_model_dir(model_dir_path)
    draft_info = _inspect_model_dir(draft_dir_path)
    splash_bin = _find_binary("splash", "/opt/homebrew/bin/splash")
    burst_edit_supported = _check_splash_burst_edit_support(splash_bin)
    songe_bin = _find_binary("songe", "~/.local/bin/songe")

    errors: list[str] = []
    warnings: list[str] = []

    if not model_info["exists"]:
        errors.append(f"Model directory not found: {model_dir_path}")
    else:
        if not model_info["config_json"]:
            errors.append(f"Missing config.json in {model_dir_path}")
        if model_info["safetensors_count"] == 0:
            errors.append(f"No *.safetensors files found in {model_dir_path}")
        if not model_info["tokenizer_files"]:
            errors.append(f"No tokenizer files found in {model_dir_path}")
        if offline_enabled and not model_info["has_tokenizer_json"]:
            errors.append(
                f"Profile passes --offline but {model_dir_path} lacks tokenizer.json"
            )
        elif not offline_enabled and not model_info["has_tokenizer_json"]:
            warnings.append(
                "Target checkpoint lacks tokenizer.json (tiktoken.model only); --offline intentionally omitted."
            )

    if draft_dir_path:
        if not draft_info["exists"]:
            errors.append(f"Draft model directory not found: {draft_dir_path}")
        elif not draft_info["config_json"]:
            errors.append(f"Missing config.json in draft dir {draft_dir_path}")

    if not splash_bin:
        errors.append("splash binary not found in PATH or /opt/homebrew/bin/splash")
    elif not burst_edit_supported:
        warnings.append("splash binary did not advertise --burst-edit in `splash serve --help`")

    if not songe_bin:
        warnings.append("songe binary not found; SongeGuard will be a no-op if unavailable")

    if psutil is None:
        warnings.append("psutil is not installed; process identity guards unavailable")

    port_result: dict[str, Any] | None = None
    if check_port:
        in_use = False
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                in_use = True
        except OSError:
            in_use = False
        port_result = {"port": port, "listening": in_use}

    return {
        "ok": len(errors) == 0,
        "profile": profile_name,
        "model": profile.get("model"),
        "cohort": profile.get("cohort", ""),
        "model_library_root": profile.get("model_library_root"),
        "offline_flag": offline_enabled,
        "model_dir": model_info,
        "draft_model_dir": draft_info,
        "splash": {
            "path": splash_bin,
            "available": splash_bin is not None,
            "burst_edit_supported": burst_edit_supported,
        },
        "songe": {
            "path": songe_bin,
            "available": songe_bin is not None,
        },
        "psutil_available": psutil is not None,
        "port_check": port_result,
        "warnings": warnings,
        "errors": errors,
    }


class SongeGuard:
    """Context manager that pauses `songe` on enter and resumes on exit only if this guard paused it."""

    def __init__(
        self,
        enabled: bool = True,
        dry_run: bool = False,
        runner: Callable[..., Any] = subprocess.run,
        songe_bin: str | None = None,
    ) -> None:
        self.enabled = enabled
        self.dry_run = dry_run
        self.runner = runner
        self.songe_bin = songe_bin
        self.paused = False
        self.resumed = False

    def _resolve_bin(self) -> str | None:
        if self.songe_bin:
            return self.songe_bin
        if self.runner is not subprocess.run:
            return "songe"
        return _find_binary("songe", "~/.local/bin/songe")

    def __enter__(self) -> "SongeGuard":
        if not self.enabled or self.dry_run:
            return self
        bin_path = self._resolve_bin()
        if not bin_path:
            return self
        try:
            res = self.runner(
                [bin_path, "pause"],
                check=False,
                capture_output=True,
                text=True,
            )
            if getattr(res, "returncode", 1) == 0:
                self.paused = True
        except OSError:
            self.paused = False
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> bool:
        if self.paused and not self.resumed:
            bin_path = self._resolve_bin()
            if bin_path:
                try:
                    self.runner(
                        [bin_path, "resume"],
                        check=False,
                        capture_output=True,
                        text=True,
                    )
                except OSError:
                    pass
            self.resumed = True
            self.paused = False
        return False


def is_run_paused(out_dir: str | Path) -> bool:
    """Check pause flag strictly inside out_dir/pause without scanning parent or sibling runs."""
    return (Path(out_dir) / "pause").exists()
