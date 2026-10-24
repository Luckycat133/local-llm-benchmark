import unittest

from app.ranges import inclusive_total


class RangeTests(unittest.TestCase):
    def test_includes_last_value(self):
        self.assertEqual(inclusive_total([4, 5, 6]), 15)

    def test_single_value(self):
        self.assertEqual(inclusive_total([9]), 9)


if __name__ == "__main__":
    unittest.main()
