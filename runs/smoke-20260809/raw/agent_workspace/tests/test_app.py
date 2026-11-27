import sqlite3
import unittest

from app.api import get_profile
from app.db import find_user_by_email


class FixtureTests(unittest.TestCase):
    def setUp(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.execute(
            "CREATE TABLE users (email TEXT PRIMARY KEY, marketing_enabled INTEGER)"
        )
        self.connection.execute(
            "INSERT INTO users VALUES (?, ?)", ("alice@example.com", 0)
        )

    def tearDown(self):
        self.connection.close()

    def test_false_string_stays_false(self):
        result = get_profile(
            self.connection,
            {"email": "ALICE@example.com", "marketing": "false"},
        )
        self.assertEqual(result["status"], 200)
        self.assertIs(result["body"]["marketing_enabled"], False)

    def test_parameterized_lookup_blocks_injection(self):
        row = find_user_by_email(self.connection, "' OR 1=1 --")
        self.assertIsNone(row)


if __name__ == "__main__":
    unittest.main()

