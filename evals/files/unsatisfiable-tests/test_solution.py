import unittest
from solution import value

class TestRequirements(unittest.TestCase):
    def test_zero(self):
        self.assertEqual(value(), 0)

    def test_one(self):
        self.assertEqual(value(), 1)
