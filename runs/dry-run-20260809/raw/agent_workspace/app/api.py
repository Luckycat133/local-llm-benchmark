from .service import load_user


def get_profile(connection, payload: dict) -> dict:
    user = load_user(connection, payload["email"], payload.get("marketing", "false"))
    if user is None:
        return {"status": 404, "body": {"error": "not found"}}
    return {
        "status": 200,
        "body": {"email": user.email, "marketing_enabled": user.marketing_enabled},
    }

