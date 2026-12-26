"""Streaming HTTP backend adapters and speculative log parsers for SPEED-Bench."""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

DEFAULT_OLLAMA_LOG = Path.home() / ".ollama" / "logs" / "server.log"

SPEC_LOG_RE = re.compile(
    r'msg="speculative decode stats"\s+'
    r"iterations=(\d+)\s+drafted=(\d+)\s+accepted=(\d+)\s+"
    r"acceptance=([0-9.]+)\s+avg_draft=([0-9.]+)\s+max_draft=(\d+)\s+avg_accepted=([0-9.]+)"
)


def parse_ollama_spec_stats(log_text: str) -> dict[str, Any] | None:
    """Aggregate speculative decode stats from an Ollama server.log slice."""
    matches = SPEC_LOG_RE.findall(log_text)
    if not matches:
        return None
    iterations = sum(int(m[0]) for m in matches)
    drafted = sum(int(m[1]) for m in matches)
    accepted = sum(int(m[2]) for m in matches)
    max_draft = max(int(m[5]) for m in matches)
    acceptance_rate = (accepted / drafted) if drafted > 0 else 0.0
    avg_accepted = (accepted / iterations) if iterations > 0 else 0.0
    avg_draft = (drafted / iterations) if iterations > 0 else 0.0
    # Each verification iteration emits 1 target token + avg_accepted draft tokens.
    acceptance_length = 1.0 + avg_accepted
    return {
        "iterations": iterations,
        "drafted": drafted,
        "accepted": accepted,
        "draft_acceptance_rate": acceptance_rate,
        "acceptance_length": acceptance_length,
        "avg_draft": avg_draft,
        "max_draft": max_draft,
        "avg_accepted": avg_accepted,
    }


def http_get_json(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: float = 10.0,
    *,
    urlopen_fn: Callable[..., Any] | None = None,
) -> Any:
    req = urllib.request.Request(url, headers=headers or {})
    active_urlopen = urlopen_fn or urllib.request.urlopen
    with active_urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def check_backend_ready(
    backend: str,
    base_url: str,
    model: str | None = None,
    api_key: str | None = None,
    *,
    get_json_fn: Callable[..., Any] = http_get_json,
) -> dict[str, Any]:
    """Read-only health/model preflight without mutating server state or loading weights."""
    base = base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    if backend == "ollama":
        tags = get_json_fn(f"{base}/api/tags", headers=headers)
        ps = get_json_fn(f"{base}/api/ps", headers=headers)
        available = [m.get("name") for m in tags.get("models", [])]
        if model and model not in available:
            raise RuntimeError(f"Ollama model '{model}' not found in /api/tags: {available}")
        return {
            "backend": "ollama",
            "base_url": base,
            "available_models": available,
            "loaded_models": [m.get("name") for m in ps.get("models", [])],
        }
    if backend == "llama-server":
        try:
            props = get_json_fn(f"{base}/props", headers=headers)
            slots = get_json_fn(f"{base}/slots", headers=headers)
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise
            health = get_json_fn(f"{base}/health", headers=headers)
            models_doc = get_json_fn(f"{base}/v1/models", headers=headers)
            model_ids = [m.get("id") for m in (models_doc.get("data") or []) if m.get("id")]
            return {
                "backend": "llama-server",
                "server_flavor": "openai-compatible",
                "base_url": base,
                "health": health,
                "available_models": model_ids,
                "idle": True,
            }
        busy = any(s.get("is_processing") is True for s in slots)
        if busy:
            raise RuntimeError(f"llama-server at {base} has an active slot; wait until idle")
        return {
            "backend": "llama-server",
            "server_flavor": "llama-server",
            "base_url": base,
            "default_generation_settings": props.get("default_generation_settings"),
            "total_slots": len(slots),
            "idle": True,
        }
    raise ValueError(f"Unsupported backend: {backend}")


def stream_ollama_chat_turn(
    base_url: str,
    model: str,
    messages: list[dict[str, str]],
    *,
    max_tokens: int,
    temperature: float | None = None,
    top_p: float | None = None,
    top_k: int | None = None,
    min_p: float | None = None,
    repeat_penalty: float | None = None,
    seed: int = 380027,
    presence_penalty: float | None = None,
    num_ctx: int | None = None,
    num_batch: int | None = None,
    keep_alive: str | int = "5m",
    ollama_log: Path = DEFAULT_OLLAMA_LOG,
    log_wait_seconds: float = 0.25,
    clock: Any = time.monotonic,
    urlopen_fn: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Execute one streaming ``/api/chat`` turn and parse Ollama timings + spec stats."""
    options: dict[str, Any] = {
        "num_predict": max_tokens,
        "seed": seed,
    }
    optional_options = {
        "temperature": temperature,
        "top_p": top_p,
        "top_k": top_k,
        "min_p": min_p,
        "repeat_penalty": repeat_penalty,
        "presence_penalty": presence_penalty,
        "num_ctx": num_ctx,
        "num_batch": num_batch,
    }
    for key, value in optional_options.items():
        if value is not None:
            options[key] = value
    payload = {
        "model": model,
        "messages": messages,
        "stream": True,
        "keep_alive": keep_alive,
        "options": options,
    }
    log_offset = ollama_log.stat().st_size if ollama_log.exists() else 0

    req = urllib.request.Request(
        base_url.rstrip("/") + "/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    started = clock()
    ttft: float | None = None
    content_parts: list[str] = []
    thinking_parts: list[str] = []
    token_times: list[float] = [started]
    terminal: dict[str, Any] | None = None

    active_urlopen = urlopen_fn or urllib.request.urlopen
    with active_urlopen(req, timeout=None) as resp:
        for raw_line in resp:
            text = raw_line.decode("utf-8", errors="replace").strip()
            if not text:
                continue
            chunk = json.loads(text)
            if "error" in chunk:
                raise RuntimeError(f"Ollama error: {chunk['error']}")
            msg = chunk.get("message") or {}
            if msg.get("tool_calls"):
                raise RuntimeError("Ollama /api/chat returned tool calls in a text benchmark")
            piece = msg.get("content") or ""
            think_piece = msg.get("thinking") or ""
            now = clock()
            if piece or think_piece:
                if ttft is None:
                    ttft = now - started
                token_times.append(now)
                if piece:
                    content_parts.append(piece)
                if think_piece:
                    thinking_parts.append(think_piece)
            if chunk.get("done") is True:
                terminal = chunk

    ended = clock()
    if terminal is None:
        raise RuntimeError("Ollama /api/chat stream ended without done=true")

    # Only visible text is replayed in subsequent turns. A completed load,
    # tool call, or thinking-only generation is not a scored text answer.
    reason = terminal.get("done_reason")
    if reason is not None and reason not in ("stop", "length"):
        raise RuntimeError(f"Ollama /api/chat returned unsupported done_reason: {reason!r}")
    output_tokens = terminal.get("eval_count")
    if type(output_tokens) is not int or output_tokens <= 0:
        raise RuntimeError("Ollama /api/chat returned missing or invalid positive eval_count")
    content = "".join(content_parts)
    if not content.strip():
        raise RuntimeError("Ollama /api/chat completed without visible generated text")

    prompt_tokens = int(terminal.get("prompt_eval_count") or 0)
    prompt_ns = int(terminal.get("prompt_eval_duration") or 0)
    eval_ns = int(terminal.get("eval_duration") or 0)
    load_ns = int(terminal.get("load_duration") or 0)
    prefill_s = prompt_ns / 1e9 if prompt_ns > 0 else 0.0
    decode_s = eval_ns / 1e9 if eval_ns > 0 else 0.0

    spec_stats = None
    if ollama_log.exists():
        deadline = time.monotonic() + max(0.0, log_wait_seconds)
        while True:
            size_now = ollama_log.stat().st_size
            read_from = 0 if size_now < log_offset else log_offset
            if size_now > read_from:
                with ollama_log.open("r", encoding="utf-8", errors="replace") as handle:
                    handle.seek(read_from)
                    spec_stats = parse_ollama_spec_stats(handle.read())
            if spec_stats is not None or time.monotonic() >= deadline:
                break
            time.sleep(0.05)

    acceptance_length = spec_stats["acceptance_length"] if spec_stats else 1.0
    draft_acceptance = spec_stats["draft_acceptance_rate"] if spec_stats else 0.0

    return {
        "content": content,
        "thinking": "".join(thinking_parts),
        "finish_reason": reason or "stop",
        "prompt_tokens": prompt_tokens,
        "output_tokens": output_tokens,
        "cached_tokens": 0,
        "load_seconds": load_ns / 1e9,
        "prefill_seconds": prefill_s,
        "decode_seconds": decode_s,
        "prefill_tok_s": (prompt_tokens / prefill_s) if prefill_s > 0 else None,
        "decode_tok_s": (output_tokens / decode_s) if decode_s > 0 else None,
        "ttft_seconds": ttft if ttft is not None else (ended - started),
        "wall_seconds": ended - started,
        "token_times": token_times,
        "acceptance_length": acceptance_length,
        "draft_acceptance_rate": draft_acceptance,
        "spec_stats": spec_stats,
    }


def stream_llama_server_chat_turn(
    base_url: str,
    model: str,
    messages: list[dict[str, str]],
    *,
    max_tokens: int,
    temperature: float | None = None,
    top_p: float | None = None,
    top_k: int | None = None,
    min_p: float | None = None,
    repeat_penalty: float | None = None,
    seed: int = 380027,
    presence_penalty: float | None = None,
    reasoning_effort: str | None = None,
    cache_prompt: bool = False,
    api_key: str | None = None,
    clock: Any = time.monotonic,
    urlopen_fn: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Execute one streaming OpenAI ``/v1/chat/completions`` turn on llama-server / MLX-VLM."""
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": True,
        "stream_options": {"include_usage": True},
        "max_tokens": max_tokens,
        "seed": seed,
        "cache_prompt": cache_prompt,
        "timings_per_token": True,
    }
    if temperature is not None:
        payload["temperature"] = temperature
    if top_p is not None:
        payload["top_p"] = top_p
    if top_k is not None:
        payload["top_k"] = top_k
    if min_p is not None:
        payload["min_p"] = min_p
    if repeat_penalty is not None:
        payload["repeat_penalty"] = repeat_penalty
        payload["repetition_penalty"] = repeat_penalty
    if presence_penalty is not None:
        payload["presence_penalty"] = presence_penalty
    if reasoning_effort is not None:
        payload["reasoning_effort"] = reasoning_effort
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(
        base_url.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
    )
    started = clock()
    ttft: float | None = None
    content_parts: list[str] = []
    thinking_parts: list[str] = []
    token_times: list[float] = [started]
    finish_reason: str | None = None
    saw_done = False
    timings: dict[str, Any] = {}
    usage: dict[str, Any] = {}

    active_urlopen = urlopen_fn or urllib.request.urlopen
    with active_urlopen(req, timeout=None) as resp:
        for raw_line in resp:
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line or line.startswith(":") or line.startswith("event:"):
                continue
            if line.startswith("data:"):
                line = line[5:].strip()
            if line == "[DONE]":
                saw_done = True
                break
            obj = json.loads(line)
            if "error" in obj:
                raise RuntimeError(f"llama-server error: {obj['error']}")
            if isinstance(obj.get("timings"), dict):
                count = obj["timings"].get("predicted_n")
                if count is not None and (type(count) is not int or count < 0):
                    raise RuntimeError("llama-server SSE returned an invalid predicted_n token count")
                for key, value in obj["timings"].items():
                    if value is not None:
                        timings[key] = value
            if obj.get("usage"):
                usage = obj["usage"]
                count = usage.get("completion_tokens") if isinstance(usage, dict) else None
                if not isinstance(usage, dict) or (count is not None and (type(count) is not int or count < 0)):
                    raise RuntimeError("llama-server SSE returned an invalid completion_tokens token count")
            choices = obj.get("choices") or []
            if choices:
                choice = choices[0]
                reason = choice.get("finish_reason")
                if reason is not None:
                    if reason not in ("stop", "length"):
                        raise RuntimeError(f"llama-server SSE returned an unsupported finish_reason: {reason!r}")
                    finish_reason = reason
                delta = choice.get("delta") or {}
                if delta.get("tool_calls") or delta.get("function_call"):
                    raise RuntimeError("llama-server SSE returned tool calls in a text benchmark")
                piece = delta.get("content") or ""
                think_piece = delta.get("reasoning_content") or delta.get("reasoning") or ""
                now = clock()
                if piece or think_piece:
                    if ttft is None:
                        ttft = now - started
                    token_times.append(now)
                    if piece:
                        content_parts.append(piece)
                    if think_piece:
                        thinking_parts.append(think_piece)

    ended = clock()
    # Per-token timings and usage can arrive before a truncated EOF. Preserve
    # compatibility with servers that send metrics and [DONE] but no reason.
    if finish_reason is None and (not saw_done or not (timings or usage)):
        raise RuntimeError("llama-server SSE closed without terminal finish_reason or [DONE] with metrics")

    # Timing prompt_n counts processed input; usage.prompt_tokens is the total.
    # An explicit zero processed tokens is evidence of a fully cached input.
    prompt_n = timings.get("prompt_n")
    cache_n = timings.get("cache_n")
    usage_total = usage.get("prompt_tokens")
    # OpenAI-compatible servers may report the cached subset only in usage.
    # It describes the same input as native cache_n, not additional tokens.
    details = usage.get("prompt_tokens_details")
    if details is not None and not isinstance(details, dict):
        raise RuntimeError("llama-server SSE returned invalid prompt_tokens_details")
    usage_cache = details.get("cached_tokens") if details is not None else None
    for name, count in (("prompt_n", prompt_n), ("cache_n", cache_n),
                        ("prompt_tokens", usage_total), ("cached_tokens", usage_cache)):
        if count is not None and (type(count) is not int or count < 0):
            raise RuntimeError(f"llama-server SSE returned an invalid {name} token count")
    if usage_cache is not None:
        if cache_n is not None and cache_n != usage_cache:
            raise RuntimeError("llama-server SSE cache_n contradicts usage cached_tokens")
        cache_n = usage_cache
    if prompt_n is None:
        cache_n = 0 if cache_n is None else cache_n
        if cache_n > (usage_total or 0):
            raise RuntimeError("llama-server SSE cannot determine processed prompt tokens from usage and cache")
        prompt_n = (usage_total or 0) - cache_n
    elif cache_n is None:
        cache_n = 0 if usage_total is None else usage_total - prompt_n
        if cache_n < 0:
            raise RuntimeError("llama-server SSE processed prompt tokens exceed usage total")
    elif usage_total is not None and prompt_n + cache_n != usage_total:
        raise RuntimeError("llama-server SSE prompt token counts contradict usage total")
    output_n = timings.get("predicted_n") or usage.get("completion_tokens") or 0
    # The next turn replays only the assistant's visible text.
    if output_n <= 0 or not "".join(content_parts).strip():
        raise RuntimeError("llama-server SSE completed without generated text with token evidence")
    prompt_ms = float(timings.get("prompt_ms") or 0.0)
    predicted_ms = float(timings.get("predicted_ms") or 0.0)
    prefill_s = prompt_ms / 1000.0
    decode_s = predicted_ms / 1000.0
    timing_source = "timings"
    if decode_s <= 0.0 and output_n > 0:
        pred_tps = float(timings.get("predicted_per_second") or 0.0)
        if pred_tps > 0.0:
            decode_s = output_n / pred_tps
            timing_source = "predicted_per_second"
        elif len(token_times) >= 3 and token_times[-1] > token_times[1]:
            decode_s = token_times[-1] - token_times[1]
            timing_source = "stream_fallback"
    draft_n = int(timings.get("draft_n") or 0)
    draft_accepted = int(timings.get("draft_n_accepted") or 0)

    if draft_n > 0 and output_n > 0:
        est_iters = max(1, output_n - draft_accepted)
        acceptance_length = output_n / est_iters
        draft_acceptance = draft_accepted / draft_n
    else:
        acceptance_length = 1.0
        draft_acceptance = 0.0

    return {
        "content": "".join(content_parts),
        "thinking": "".join(thinking_parts),
        "finish_reason": finish_reason or "stop",
        "timing_source": timing_source,
        "prompt_tokens": prompt_n + cache_n,
        "processed_prompt_tokens": prompt_n,
        "output_tokens": output_n,
        "cached_tokens": cache_n,
        "load_seconds": 0.0,
        "prefill_seconds": prefill_s,
        "decode_seconds": decode_s,
        "prefill_tok_s": (prompt_n / prefill_s) if prefill_s > 0 else None,
        "decode_tok_s": (output_n / decode_s) if decode_s > 0 else None,
        "ttft_seconds": ttft if ttft is not None else (ended - started),
        "wall_seconds": ended - started,
        "token_times": token_times,
        "acceptance_length": acceptance_length,
        "draft_acceptance_rate": draft_acceptance,
        "spec_stats": {
            "drafted": draft_n,
            "accepted": draft_accepted,
            "draft_acceptance_rate": draft_acceptance,
            "acceptance_length": acceptance_length,
        }
        if draft_n > 0
        else None,
    }
