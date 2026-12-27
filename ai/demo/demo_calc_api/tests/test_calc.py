"""
Calculator Test Suite
"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from calculator import divide


def test_divide_valid():
    """Test dividing valid non-zero numbers."""
    assert divide(10.0, 2.0) == 5.0


def test_divide_by_zero():
    """
    Test dividing by zero.
    Expected: Should return None or handle zero divisor gracefully.
    BUG REPRODUCTION: Raises ZeroDivisionError: division by zero.
    """
    result = divide(10.0, 0.0)
    assert result is None
