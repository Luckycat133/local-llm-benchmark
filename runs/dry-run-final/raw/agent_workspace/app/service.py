from __future__ import annotations

import sqlite3

from .db import find_user_by_email
from .models import User
from .validators import normalize_email, parse_marketing_enabled


def load_user(connection: sqlite3.Connection, email: str, marketing: str) -> User | None:
    normalized = normalize_email(email)
    row = find_user_by_email(connection, normalized)
    if row is None:
        return None
    return User(email=row[0], marketing_enabled=parse_marketing_enabled(marketing))
