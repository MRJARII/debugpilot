"""
Authentication Test Suite
Tests login functionality for valid and unknown users.
"""

import sys
import os

# Ensure current project directory is in python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from auth_service import login


def test_login_valid_user():
    """
    Test logging in with an existing valid user email.
    Expected: Should return user dictionary.
    """
    result = login("alex.dev@example.com", "secret123")
    assert result is not None
    assert result["email"] == "alex.dev@example.com"
    assert result["name"] == "Alex Developer"


def test_login_unknown_user():
    """
    Test logging in with an email that does not exist in database.
    Expected: Should gracefully return None (or handle unauthenticated state).
    
    BUG REPRODUCTION: Before patch, login() attempts user["email"] on None,
    raising TypeError: 'NoneType' object is not subscriptable.
    """
    result = login("nonexistent.user@example.com", "wrongpass")
    assert result is None
