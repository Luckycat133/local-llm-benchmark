import unittest

from app.service import active_feature_names


class FeatureTests(unittest.TestCase):
    def test_false_string_is_disabled(self):
        rows = [{"name": "alpha", "enabled": "false"}]
        self.assertEqual(active_feature_names(rows), [])

    def test_true_is_case_insensitive(self):
        rows = [
            {"name": "alpha", "enabled": "TRUE"},
            {"name": "beta", "enabled": "False"},
        ]
        self.assertEqual(active_feature_names(rows), ["alpha"])


if __name__ == "__main__":
    unittest.main()
