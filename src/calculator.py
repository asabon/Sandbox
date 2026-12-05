"""Simple calculator module used as a sample target for AI code review."""

import statistics


def add(a: float, b: float) -> float:
    """Return the sum of two numbers."""
    return a + b


def subtract(a: float, b: float) -> float:
    """Return the difference between two numbers."""
    return a - b


def multiply(a: float, b: float) -> float:
    """Return the product of two numbers."""
    return a * b


def divide(a: float, b: float) -> float:
    """Return the quotient of two numbers.

    Raises:
        ValueError: If ``b`` is zero.
    """
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b


def average(numbers: list[float]) -> float:
    """Return the arithmetic mean of numbers.

    Raises:
        ValueError: If ``numbers`` is empty.
    """
    if not numbers:
        raise ValueError("Cannot compute average of an empty list")
    return statistics.mean(numbers)
