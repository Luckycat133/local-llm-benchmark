from app.repository import load_feature


def active_feature_names(rows):
    return [feature.name for feature in map(load_feature, rows) if feature.enabled]
