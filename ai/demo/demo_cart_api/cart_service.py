"""
Shopping Cart Service Module
Calculates order totals with deliberate NoneType addition bug.
"""

def calculate_total(items: list):
    """
    Calculates total price for items list.
    BUG: If item['price'] is None, 'total += price' raises TypeError.
    """
    total = 0.0
    for item in items:
        price = item.get("price")
        # Bug: Missing check if price is None
        total += price
    return total
