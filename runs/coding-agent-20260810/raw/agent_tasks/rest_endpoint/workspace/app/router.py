def route(method, path, payload=None):
    if method == "GET" and path == "/status":
        return 200, {"status": "ok"}

    if method == "POST" and path == "/notes":
        title = ""
        if isinstance(payload, dict) and isinstance(payload.get("title"), str):
            title = payload["title"].strip()

        if not title:
            return 400, {"error": "title_required"}

        return 201, {"id": 1, "title": title}

    return 404, {"error": "not_found"}
