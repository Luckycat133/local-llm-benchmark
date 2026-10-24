from app.config import parse_enabled
from app.models import Feature


def load_feature(row):
    return Feature(name=row["name"], enabled=parse_enabled(row["enabled"]))
