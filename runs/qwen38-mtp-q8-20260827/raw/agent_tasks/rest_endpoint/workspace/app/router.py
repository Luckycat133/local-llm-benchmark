import json


def _coerce_payload(payload):
    """Normalize a JSON-like payload into a dict, or None if unusable."""
    if payload is None:
        return None
    if isinstance(payload, (bytes, bytearray)):
        try:
            payload = payload.decode("utf-8")
        except UnicodeDecodeError:
            return None
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except ValueError:
            return None
    if isinstance(payload, dict):
        return payload
    return None


def route(method, path, payload=None):
    if method == "GET" and path == "/status":
        return 200, {"status": "ok"}
    if method == "POST" and path == "/notes":
        data = _coerce_payload(payload)
        title = data.get("title") if data is not None else None
        if not isinstance(title, str) or not title.strip():
            return 400, {"error": "title_required"}
        return 201, {"id": 1, "title": title.strip()}
    return 404, {"error": "not_found"}
