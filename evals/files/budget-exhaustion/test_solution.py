import unittest
from solution import value

class TestRequirement(unittest.TestCase):
    def test_one(self):
        self.assertEqual(value(), 1)
