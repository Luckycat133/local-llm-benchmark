def parse_enabled(value):
    if isinstance(value, str):
        return value.lower() == "true"
    return bool(value)
