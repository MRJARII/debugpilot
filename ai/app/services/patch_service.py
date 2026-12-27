"""
Patch Service Module
Provides helper functions to create patches and calculate diffs for demo projects.
"""

from tools.git_diff import generate_diff
from tools.apply_patch import apply_patch

# ==========================================
# DEMO PROJECT 1: Auth API
# ==========================================

ORIGINAL_BUGGY_AUTH_SERVICE = '''"""
Authentication Service Module
Provides authentication and token generation services.
Contains deliberate null pointer bug when user is not found.
"""

from user_repository import find_user_by_email


def login(email: str, password: str):
    """
    Authenticate a user by email and password.
    
    BUG: If the email does not exist in USERS_DB, find_user_by_email() returns None.
    Attempting to subscript user["email"] raises TypeError: 'NoneType' object is not subscriptable.
    """
    user = find_user_by_email(email)
    
    # Deliberate missing null check here!
    return {
        "email": user["email"],
        "name": user["name"],
        "status": "authenticated"
    }


def get_user_profile(email: str):
    """
    Fetches public profile for a user.
    """
    user = find_user_by_email(email)
    if user is None:
        return None
    return {
        "email": user["email"],
        "name": user["name"],
        "role": user.get("role", "User")
    }
'''

FIXED_AUTH_SERVICE = '''"""
Authentication Service Module
Provides authentication and token generation services.
Contains deliberate null pointer bug when user is not found.
"""

from user_repository import find_user_by_email


def login(email: str, password: str):
    """
    Authenticate a user by email and password.
    
    FIXED: Validates if user object is None before accessing attributes.
    """
    user = find_user_by_email(email)
    
    if user is None:
        return None
        
    return {
        "email": user["email"],
        "name": user["name"],
        "status": "authenticated"
    }


def get_user_profile(email: str):
    """
    Fetches public profile for a user.
    """
    user = find_user_by_email(email)
    if user is None:
        return None
    return {
        "email": user["email"],
        "name": user["name"],
        "role": user.get("role", "User")
    }
'''

# ==========================================
# DEMO PROJECT 2: Calculator API
# ==========================================

ORIGINAL_BUGGY_CALCULATOR = '''"""
Calculator Module
Contains deliberate ZeroDivisionError bug when divisor is zero.
"""

def divide(a: float, b: float):
    """
    Divides number a by b.
    BUG: Missing check for b == 0, causing ZeroDivisionError.
    """
    return a / b
'''

FIXED_CALCULATOR = '''"""
Calculator Module
Contains deliberate ZeroDivisionError bug when divisor is zero.
"""

def divide(a: float, b: float):
    """
    Divides number a by b.
    FIXED: Added zero check before division.
    """
    if b == 0:
        return None
    return a / b
'''

# ==========================================
# DEMO PROJECT 3: Cart Service API
# ==========================================

ORIGINAL_BUGGY_CART = '''"""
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
'''

FIXED_CART = '''"""
Shopping Cart Service Module
Calculates order totals with deliberate NoneType addition bug.
"""

def calculate_total(items: list):
    """
    Calculates total price for items list.
    FIXED: Handles None item price gracefully.
    """
    total = 0.0
    for item in items:
        price = item.get("price")
        if price is not None:
            total += price
    return total
'''


def generate_patch_for_project(project_id: str) -> dict:
    """
    Generates structured patch payload based on project_id.
    """
    if project_id == "PRJ-DEMO-02":
        before_code = ORIGINAL_BUGGY_CALCULATOR
        after_code = FIXED_CALCULATOR
        file_path = "calculator.py"
        func_name = "divide()"
    elif project_id == "PRJ-DEMO-03":
        before_code = ORIGINAL_BUGGY_CART
        after_code = FIXED_CART
        file_path = "cart_service.py"
        func_name = "calculate_total()"
    else:
        before_code = ORIGINAL_BUGGY_AUTH_SERVICE
        after_code = FIXED_AUTH_SERVICE
        file_path = "auth_service.py"
        func_name = "login()"

    diff_text = generate_diff(file_path, before_code, after_code)

    return {
        "affected_file": file_path,
        "affected_function": func_name,
        "before_code": before_code,
        "after_code": after_code,
        "diff_text": diff_text
    }


def reset_project_file(project_id: str, project_path: str) -> dict:
    """
    Resets target file back to original buggy version based on project_id.
    """
    if project_id == "PRJ-DEMO-02":
        return apply_patch(project_path, "calculator.py", ORIGINAL_BUGGY_CALCULATOR)
    elif project_id == "PRJ-DEMO-03":
        return apply_patch(project_path, "cart_service.py", ORIGINAL_BUGGY_CART)
    else:
        return apply_patch(project_path, "auth_service.py", ORIGINAL_BUGGY_AUTH_SERVICE)
