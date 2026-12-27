"""
Shopping Cart Test Suite
"""

import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from cart_service import calculate_total


def test_valid_cart():
    """Test cart calculation with valid prices."""
    items = [
        {"name": "Laptop", "price": 800.0},
        {"name": "Mouse", "price": 50.0}
    ]
    assert calculate_total(items) == 850.0


def test_cart_with_missing_price():
    """
    Test cart calculation when an item price is None.
    Expected: Should ignore item with None price or treat as 0.0.
    BUG REPRODUCTION: Raises TypeError: unsupported operand type(s) for +: 'float' and 'NoneType'.
    """
    items = [
        {"name": "Laptop", "price": 800.0},
        {"name": "Discount Coupon", "price": None}
    ]
    assert calculate_total(items) == 800.0
