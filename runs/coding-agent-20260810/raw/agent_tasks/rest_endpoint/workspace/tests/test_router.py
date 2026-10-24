import unittest

from app.router import route


class RouterTests(unittest.TestCase):
    def test_existing_status_route(self):
        self.assertEqual(route("GET", "/status"), (200, {"status": "ok"}))

    def test_create_note(self):
        self.assertEqual(
            route("POST", "/notes", {"title": "  launch  "}),
            (201, {"id": 1, "title": "launch"}),
        )

    def test_rejects_missing_title(self):
        self.assertEqual(
            route("POST", "/notes", {}),
            (400, {"error": "title_required"}),
        )


if __name__ == "__main__":
    unittest.main()
