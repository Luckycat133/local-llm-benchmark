def parse_enabled(value):
    """Interpret a raw feature-flag value as a boolean.

    Strings are matched against the boolean literals
    case-insensitively, so ``"false"`` (in any casing) disables the
    feature while ``"true"`` (in any casing) enables it. Strings that
    are not boolean literals keep standard truthiness, and non-string
    values fall through to :func:`bool`.
    """
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized == "false":
            return False
        if normalized == "true":
            return True
    return bool(value)
