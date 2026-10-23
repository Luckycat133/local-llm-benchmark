def route(method, path, payload=None):
    if method == "GET" and path == "/status":
        return 200, {"status": "ok"}
    return 404, {"error": "not_found"}
