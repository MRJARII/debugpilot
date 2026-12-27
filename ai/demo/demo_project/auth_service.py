"""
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
