"""Shared profile registry expansion, Ollama Modelfile helpers, and leak-free MLX server management."""
from __future__ import annotations

import datetime as dt
import json
import os
import signal
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
import contextlib
from typing import Any

if __package__:
    from . import benchmark_io
else:
    import benchmark_io

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROFILES_PATH = ROOT / "configs" / "mlx_speedbench_profiles.json"


def build_runtime_path(existing: str | None = None) -> str:
    """Build a portable PATH including user-local and Homebrew/Ollama bins without mutating os.environ."""
    entries = [
        str(Path.home() / ".local" / "bin"),
        "/opt/homebrew/bin",
        "/usr/local/bin",
        "/Applications/Ollama.app/Contents/Resources",
        "/usr/bin",
        "/bin",
        "/usr/sbin",
        "/sbin",
    ]
    current = os.environ.get("PATH", "") if existing is None else existing
    return os.pathsep.join(entries + ([current] if current else []))


def runtime_env(base_env: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(base_env) if base_env is not None else os.environ.copy()
    env["PATH"] = build_runtime_path(env.get("PATH", ""))
    return env


def load_profiles_registry(profiles_path: Path = DEFAULT_PROFILES_PATH) -> dict[str, Any]:
    return json.loads(profiles_path.read_text(encoding="utf-8"))


def resolve_template_str(
    value: str,
    env_defaults: dict[str, str] | None = None,
    *,
    root: Path = ROOT,
) -> str:
    """Expand ``${VAR}`` and ``~`` using live env first, then profile defaults."""
    merged = dict(env_defaults or {})
    for key, raw_default in merged.items():
        if key in os.environ and os.environ[key]:
            merged[key] = os.environ[key]
        else:
            expanded = os.path.expanduser(raw_default)
            if not os.path.isabs(expanded):
                expanded = str((root / expanded).resolve())
            merged[key] = expanded
    result = value
    for key, resolved in merged.items():
        result = result.replace(f"${{{key}}}", resolved)
    return os.path.expanduser(os.path.expandvars(result))


def resolve_profile(
    profile_name: str,
    profiles_path: Path = DEFAULT_PROFILES_PATH,
) -> tuple[dict[str, Any], dict[str, str]]:
    registry = load_profiles_registry(profiles_path)
    models = registry.get("models") or {}
    if profile_name not in models:
        available = ", ".join(sorted(models.keys()))
        raise KeyError(f"Unknown profile {profile_name!r}; available: {available}")
    env_defaults = registry.get("env_defaults") or {}
    return models[profile_name], env_defaults


def has_repetition_loop(text: str, window: int = 32) -> bool:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) >= 12 and (len(set(lines)) / len(lines)) < 0.55:
        return True
    tokens = text.split()
    if len(tokens) >= window * 3:
        chunks = [tuple(tokens[i : i + window]) for i in range(0, len(tokens) - window, window)]
        if chunks and (len(set(chunks)) / len(chunks)) < 0.5:
            return True
    return False


def pick_best_sampler(sampler_results: list[dict[str, Any]]) -> dict[str, Any]:
    clean = [item for item in sampler_results if item["loops"] == 0]
    return max(
        clean or sampler_results,
        key=lambda item: (item["natural_stops"], item["avg_decode_tok_s"] or 0.0),
    )


def render_modelfile(
    base_model: str,
    *,
    num_ctx: int,
    num_batch: int,
    draft_num_predict: int,
    sampler: dict[str, Any],
    modelfile_cfg: dict[str, Any] | None = None,
) -> str:
    mf = modelfile_cfg or {}
    quoted_base = (
        json.dumps(base_model)
        if any(ch.isspace() for ch in base_model) and not (base_model.startswith('"') and base_model.endswith('"'))
        else base_model
    )
    lines = [f"FROM {quoted_base}"]
    if mf.get("template"):
        lines.append(f"TEMPLATE {mf['template']}")
    if mf.get("renderer"):
        lines.append(f"RENDERER {mf['renderer']}")
    if mf.get("parser"):
        lines.append(f"PARSER {mf['parser']}")
    lines.extend([
        f"PARAMETER num_ctx {num_ctx}",
        f"PARAMETER num_batch {num_batch}",
        f"PARAMETER draft_num_predict {draft_num_predict}",
        f"PARAMETER temperature {sampler.get('temperature', 1.0)}",
        f"PARAMETER top_p {sampler.get('top_p', 1.0)}",
        f"PARAMETER top_k {sampler.get('top_k', 0)}",
        f"PARAMETER min_p {sampler.get('min_p', 0.0)}",
        f"PARAMETER repeat_penalty {sampler.get('repeat_penalty', 1.0)}",
        f"PARAMETER presence_penalty {sampler.get('presence_penalty', 0.0)}",
        f"PARAMETER frequency_penalty {sampler.get('frequency_penalty', 0.0)}",
        f"PARAMETER repeat_last_n {sampler.get('repeat_last_n', 64)}",
    ])
    return "\n".join(lines) + "\n"


def create_ollama_tag(
    base_model: str,
    tag: str,
    *,
    num_ctx: int,
    num_batch: int,
    draft_num_predict: int,
    sampler: dict[str, Any] | None = None,
    modelfile_cfg: dict[str, Any] | None = None,
) -> None:
    content = render_modelfile(
        base_model,
        num_ctx=num_ctx,
        num_batch=num_batch,
        draft_num_predict=draft_num_predict,
        sampler=sampler or {},
        modelfile_cfg=modelfile_cfg,
    )
    with tempfile.NamedTemporaryFile("w", suffix=".Modelfile", encoding="utf-8", delete=False) as tf:
        tf.write(content)
        mf_path = Path(tf.name)
    try:
        subprocess.run(
            ["ollama", "create", tag, "-f", str(mf_path)],
            env=runtime_env(),
            check=True,
            capture_output=True,
            text=True,
        )
    finally:
        mf_path.unlink(missing_ok=True)


def remove_ollama_tag(tag: str) -> None:
    env = runtime_env()
    subprocess.run(["ollama", "stop", tag], env=env, check=False, capture_output=True, text=True)
    subprocess.run(["ollama", "rm", tag], env=env, check=False, capture_output=True, text=True)


def apply_to_ollama(
    base_model: str,
    *,
    num_ctx: int,
    num_batch: int,
    draft_num_predict: int,
    sampler: dict[str, Any],
    modelfile_cfg: dict[str, Any] | None = None,
    env_defaults: dict[str, str] | None = None,
) -> None:
    subprocess.run(["ollama", "stop", base_model], env=runtime_env(), check=False, capture_output=True, text=True)
    create_ollama_tag(
        base_model,
        base_model,
        num_ctx=num_ctx,
        num_batch=num_batch,
        draft_num_predict=draft_num_predict,
        sampler=sampler,
        modelfile_cfg=modelfile_cfg,
    )
    mf_out = (modelfile_cfg or {}).get("apply_modelfile_path")
    if mf_out:
        target = Path(resolve_template_str(str(mf_out), env_defaults))
        if target.parent.exists():
            benchmark_io.atomic_text(
                target,
                render_modelfile(
                    base_model,
                    num_ctx=num_ctx,
                    num_batch=num_batch,
                    draft_num_predict=draft_num_predict,
                    sampler=sampler,
                    modelfile_cfg=modelfile_cfg,
                ),
            )


def stop_process_group(
    proc: subprocess.Popen[Any] | None,
    *,
    term_timeout: float = 15.0,
    kill_timeout: float = 10.0,
) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        if hasattr(os, "killpg") and proc.pid is not None and proc.pid > 1:
            os.killpg(proc.pid, signal.SIGTERM)
        else:
            proc.terminate()
    except ProcessLookupError:
        with contextlib.suppress(subprocess.TimeoutExpired):
            proc.wait(timeout=1.0)
        return
    try:
        proc.wait(timeout=term_timeout)
    except subprocess.TimeoutExpired:
        with contextlib.suppress(ProcessLookupError):
            if hasattr(os, "killpg"):
                os.killpg(proc.pid, signal.SIGKILL)
            else:
                proc.kill()
        with contextlib.suppress(subprocess.TimeoutExpired):
            proc.wait(timeout=kill_timeout)


def build_managed_server_spec(
    profile: dict[str, Any],
    env_defaults: dict[str, str],
    *,
    port: int,
    draft_block_size: int | None,
    warm_kv: bool,
    require_sidecar_files: bool = False,
) -> tuple[list[str], Path, dict[str, str], str, bool]:
    """Construct command, working directory, env, fallback model ID, and MTP flag for a managed server."""
    launch = profile["server_launch"]
    env = runtime_env()
    for key, val in (launch.get("env") or {}).items():
        env[key] = resolve_template_str(str(val), env_defaults)
    kv_env = launch.get("warm_kv_env") if warm_kv else launch.get("cold_kv_env")
    for key, val in (kv_env or {}).items():
        env[key] = str(val)
    env["PORT"] = str(port)

    cmd = [resolve_template_str(str(tok), env_defaults) for tok in launch["command"]]
    cwd = Path(resolve_template_str(str(launch.get("cwd", ".")), env_defaults))
    mtp_cfg = profile.get("mtp") or {}
    sidecar_raw = mtp_cfg.get("sidecar_path")
    sidecar_path = resolve_template_str(str(sidecar_raw), env_defaults) if sidecar_raw else None
    draft_kind = str(mtp_cfg.get("draft_kind", "mtp"))
    draft_keys = launch.get("draft_env_keys") or {}

    sidecar_ok = bool(sidecar_path)
    if sidecar_ok and require_sidecar_files:
        sd = Path(str(sidecar_path))
        sidecar_ok = (sd / "config.json").is_file() and (sd / "model.safetensors").is_file()

    mtp_enabled = bool(draft_block_size is not None and sidecar_ok and sidecar_path)
    if mtp_enabled and sidecar_path is not None:
        if draft_keys.get("model"):
            env[draft_keys["model"]] = sidecar_path
        if draft_keys.get("kind"):
            env[draft_keys["kind"]] = draft_kind
        if draft_keys.get("block_size"):
            env[draft_keys["block_size"]] = str(draft_block_size)
        for arg in launch.get("draft_cli_args") or []:
            cmd.append(arg.format(sidecar_path=sidecar_path, draft_kind=draft_kind, block_size=draft_block_size))
    else:
        for key in draft_keys.values():
            env.pop(key, None)

    resolved_model = resolve_template_str(str(profile["model"]), env_defaults)
    return cmd, cwd, env, resolved_model, mtp_enabled


def wait_http_server(
    base_url: str,
    proc: subprocess.Popen[Any],
    fallback_model: str,
    *,
    timeout_seconds: float = 300.0,
    deadline: dt.datetime | None = None,
    now_fn: Callable[[], dt.datetime] | None = None,
    poll_interval: float = 2.0,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> str:
    """Poll ``/health`` and ``/v1/models`` until ready, raising on child exit or timeout."""
    base = base_url.rstrip("/")
    mono_deadline = time.monotonic() + timeout_seconds
    clock_now = now_fn or (lambda: dt.datetime.now(dt.timezone.utc))
    while time.monotonic() < mono_deadline and (deadline is None or clock_now() < deadline):
        if proc.poll() is not None:
            raise RuntimeError(f"managed server exited early with code {proc.returncode}")
        try:
            with urlopen_fn(f"{base}/health", timeout=3.0) as resp:
                if resp.status == 200:
                    with urlopen_fn(f"{base}/v1/models", timeout=3.0) as model_resp:
                        data = json.load(model_resp).get("data") or []
                        if data and data[0].get("id"):
                            return str(data[0]["id"])
                        return fallback_model
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, ValueError):
            pass
        time.sleep(poll_interval)
    raise TimeoutError(f"managed server on {base} failed readiness")


def start_managed_server(
    profile: dict[str, Any],
    env_defaults: dict[str, str],
    *,
    port: int,
    draft_block_size: int | None,
    warm_kv: bool,
    log_path: Path,
    require_sidecar_files: bool = False,
    base_url: str | None = None,
    timeout_seconds: float = 300.0,
    deadline: dt.datetime | None = None,
    now_fn: Callable[[], dt.datetime] | None = None,
    poll_interval: float = 2.0,
    popen_fn: Callable[..., subprocess.Popen[Any]] = subprocess.Popen,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> tuple[subprocess.Popen[Any], str, bool]:
    """Launch a managed HTTP server and wait for readiness; reaps child group on any startup error."""
    cmd, cwd, env, resolved_model, mtp_enabled = build_managed_server_spec(
        profile,
        env_defaults,
        port=port,
        draft_block_size=draft_block_size,
        warm_kv=warm_kv,
        require_sidecar_files=require_sidecar_files,
    )
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        proc = popen_fn(
            cmd,
            cwd=cwd,
            env=env,
            stdout=handle,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    target_url = base_url or f"http://127.0.0.1:{port}"
    try:
        model_id = wait_http_server(
            target_url,
            proc,
            resolved_model,
            timeout_seconds=timeout_seconds,
            deadline=deadline,
            now_fn=now_fn,
            poll_interval=poll_interval,
            urlopen_fn=urlopen_fn,
        )
        return proc, model_id, mtp_enabled
    except BaseException:
        stop_process_group(proc)
        raise
