"""
Calculator Module
Contains deliberate ZeroDivisionError bug when divisor is zero.
"""

def divide(a: float, b: float):
    """
    Divides number a by b.
    BUG: Missing check for b == 0, causing ZeroDivisionError.
    """
    if b == 0:
        return None
    return a / b