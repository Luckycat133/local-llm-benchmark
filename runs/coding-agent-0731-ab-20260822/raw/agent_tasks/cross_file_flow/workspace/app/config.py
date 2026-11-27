def parse_enabled(value):
    if isinstance(value, str):
        return value.strip().lower() == "true"
    return bool(value)
