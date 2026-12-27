"""
Main Entrypoint for Demo Authentication API
Simple application exposing auth endpoints.
"""

from auth_service import login, get_user_profile


def handle_login_request(payload: dict):
    """
    Simulates API handler for POST /api/v1/login
    """
    email = payload.get("email", "")
    password = payload.get("password", "")
    
    if not email or not password:
        return {"status": "error", "message": "Email and password required"}, 400
        
    result = login(email, password)
    if result is None:
        return {"status": "error", "message": "Invalid email or password"}, 401
        
    return {"status": "success", "data": result}, 200


if __name__ == "__main__":
    print("Demo Auth API initialized.")
