def route(method, path, payload=None):
    if method == "GET" and path == "/status":
        return 200, {"status": "ok"}
    if method == "POST" and path == "/notes":
        if not isinstance(payload, dict):
            return 400, {"error": "title_required"}
        title = payload.get("title")
        if not isinstance(title, str):
            return 400, {"error": "title_required"}
        trimmed = title.strip()
        if not trimmed:
            return 400, {"error": "title_required"}
        return 201, {"id": 1, "title": trimmed}
    return 404, {"error": "not_found"}
