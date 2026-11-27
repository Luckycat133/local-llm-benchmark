import unittest

from app.db import find_user


class FakeCursor:
    def fetchone(self):
        return {"id": 7, "email": "person@example.com"}


class FakeConnection:
    def __init__(self):
        self.call = None

    def execute(self, query, params=None):
        self.call = (query, params)
        return FakeCursor()


class DatabaseTests(unittest.TestCase):
    def test_uses_parameterized_query(self):
        connection = FakeConnection()
        payload = "x' OR 1=1 --"
        row = find_user(connection, payload)
        query, params = connection.call
        self.assertNotIn(payload, query)
        self.assertIn("?", query)
        self.assertEqual(params, (payload,))
        self.assertEqual(row["id"], 7)


if __name__ == "__main__":
    unittest.main()
