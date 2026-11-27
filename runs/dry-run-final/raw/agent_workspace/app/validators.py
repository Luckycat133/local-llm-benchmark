def parse_marketing_enabled(value: str) -> bool:
    """Convert the API string value to a boolean."""
    return bool(value)


def normalize_email(value: str) -> str:
    return value.strip().lower()

