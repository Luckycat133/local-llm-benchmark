"""Offline guest checks and one-request-at-a-time local Messages transport."""
import base64
import http.client
import json
import os
from pathlib import Path
import re
import sys

ENDPOINTS = ("/v1/messages", "/v1/messages/count_tokens")
MIMES = ("application/json", "text/event-stream")


def validate_guest(uid, cwd, empty, interfaces, capabilities, env, exposed):
    if (uid != 1000 or cwd != "/work" or not empty or set(interfaces) != {"lo"}
            or capabilities != 0 or exposed):
        raise ValueError("isolation check failed")
    for name in env:
        if (name.upper().startswith(("ANTHROPIC_", "AWS_", "OPENAI_", "GITHUB_", "SSH_"))
                or name.upper().endswith(("_TOKEN", "_SECRET", "_PASSWORD", "_API_KEY",
                                           "_PROXY", "_CREDENTIALS", "_AUTH"))):
            raise ValueError("guest environment not clean")


def check_guest():
    """Run inside a fresh Linux guest before copying inputs. Never probe the network."""
    if sys.platform != "linux":
        raise ValueError("expected a Linux guest")
    status = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines())
    caps = sum(int(status[key], 16) for key in ("CapEff", "CapPrm", "CapAmb", "CapBnd"))
    home = Path.home()
    markers = [Path("/Users"), Path("/var/run/docker.sock"), Path("/run/containerd/containerd.sock")]
    markers += [home / name for name in (".claude", ".claude.json", ".ssh", ".aws", ".netrc",
                                        ".git-credentials", ".config/gh", ".config/gcloud")]
    validate_guest(os.geteuid(), os.getcwd(), not any(Path.cwd().iterdir()),
                   os.listdir("/sys/class/net"), caps, os.environ,
                   any(p.exists() or p.is_symlink() for p in markers))
    return {"kind": "checks", "uid": 1000, "interfaces": ["lo"], "clean": True}


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def _load(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)


def _send(stream, value):
    stream.write(json.dumps(value, separators=(",", ":")).encode() + b"\n")
    stream.flush()


def request_frame(path, body, headers):
    """Guest adapter. Do not forward authorization, cookies, host or arbitrary headers."""
    if path not in ENDPOINTS:
        raise ValueError("unsupported path")
    beta = headers.get("anthropic-beta", "")
    if not isinstance(beta, str) or not re.fullmatch(r"[a-zA-Z0-9., _-]*", beta):
        raise ValueError("invalid beta header")
    return {"kind": "api", "path": path, "body": base64.b64encode(body).decode(), "beta": beta}


def route(frame, output, *, port, model):
    """Host adapter. Port and model must be pinned by the host, never supplied by the guest."""
    if type(port) is not int or not 1024 <= port <= 65535 or not isinstance(model, str) or not model:
        raise ValueError("missing host binding")
    if (not isinstance(frame, dict) or set(frame) != {"kind", "path", "body", "beta"}
            or frame["kind"] != "api" or frame["path"] not in ENDPOINTS):
        raise ValueError("unsupported message")
    raw = base64.b64decode(frame["body"], validate=True)
    data = _load(raw)
    if (not isinstance(data, dict) or data.get("model") != model
            or not isinstance(data.get("messages"), list) or not data["messages"]):
        raise ValueError("wrong model or malformed request")
    if any(k.lower().replace("-", "_") in {"api_key", "x_api_key", "authorization", "headers",
                                          "cookie", "base_url", "auth_token", "mcp_servers"}
           for k in data):
        raise ValueError("unexpected transport field")
    headers = {"Content-Type": "application/json", "anthropic-version": "2023-06-01"}
    beta = frame["beta"]
    if not isinstance(beta, str) or not re.fullmatch(r"[a-zA-Z0-9., _-]*", beta):
        raise ValueError("invalid beta header")
    if beta:
        headers["anthropic-beta"] = beta
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=None)
    try:
        conn.request("POST", frame["path"], body=raw, headers=headers)
        response = conn.getresponse()
        mime = response.getheader("Content-Type", "").split(";")[0].strip().lower()
        if mime not in MIMES or not (response.status == 200 or 400 <= response.status <= 599):
            raise ValueError("unsupported response")
        _send(output, {"code": response.status, "mime": mime})
        while chunk := response.read1(65536):
            _send(output, base64.b64encode(chunk).decode())
        if response.length:
            raise ValueError("truncated response")
        _send(output, None)
    finally:
        conn.close()


def serve(reader, writer, *, port, model):
    """Host side. Close the entire channel on errors. Never retry an in-flight POST."""
    for line in reader:
        if not line.endswith(b"\n"):
            raise ValueError("truncated frame")
        route(_load(line), writer, port=port, model=model)


def exchange(reader, writer, path, body, headers, on_headers, on_data):
    """Guest side, single caller only. Pass binary file objects and stream callbacks."""
    _send(writer, request_frame(path, body, headers))
    meta = _load(reader.readline())
    if (not isinstance(meta, dict) or set(meta) != {"code", "mime"} or meta["mime"] not in MIMES
            or type(meta["code"]) is not int or not (meta["code"] == 200 or 400 <= meta["code"] <= 599)):
        raise ValueError("invalid response frame")
    on_headers(meta["code"], meta["mime"])
    while True:
        line = reader.readline()
        if not line.endswith(b"\n"):
            raise ValueError("missing end marker")
        chunk = _load(line)
        if chunk is None:
            return
        if not isinstance(chunk, str) or not chunk:
            raise ValueError("invalid response chunk")
        on_data(base64.b64decode(chunk, validate=True))


if __name__ == "__main__":
    try:
        print(json.dumps(check_guest()))
    except (OSError, KeyError, ValueError):
        sys.exit("isolation check failed")
