"""
User Repository Module
Simulates user database access for the Demo Authentication API.
"""

USERS_DB = [
    {
        "id": 1,
        "email": "alex.dev@example.com",
        "name": "Alex Developer",
        "role": "Software Engineer",
        "active": True
    },
    {
        "id": 2,
        "email": "sarah.tech@example.com",
        "name": "Sarah Architect",
        "role": "Lead Architect",
        "active": True
    }
]


def find_user_by_email(email: str):
    """
    Looks up a user by email address.
    Returns the user dict if found, or None if no matching user exists.
    """
    for user in USERS_DB:
        if user["email"].lower() == email.lower():
            return user
    return None
