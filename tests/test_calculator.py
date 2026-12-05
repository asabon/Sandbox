import unittest

from src.calculator import add, average, divide, multiply, subtract


class TestCalculator(unittest.TestCase):
    def test_add(self) -> None:
        self.assertEqual(add(2, 3), 5)

    def test_subtract(self) -> None:
        self.assertEqual(subtract(5, 3), 2)

    def test_multiply(self) -> None:
        self.assertEqual(multiply(4, 3), 12)

    def test_divide(self) -> None:
        self.assertEqual(divide(10, 2), 5)

    def test_divide_by_zero(self) -> None:
        with self.assertRaises(ValueError):
            divide(10, 0)

    def test_average(self) -> None:
        self.assertEqual(average([2, 4, 6]), 4)

    def test_average_empty(self) -> None:
        with self.assertRaises(ValueError):
            average([])

    def test_average_large_values(self) -> None:
        self.assertEqual(average([1e308, 1e308]), 1e308)


if __name__ == "__main__":
    unittest.main()
