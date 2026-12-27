"""
FastAPI Main Entrypoint
DebugPilot API Server & SPA Static File Server
"""

import os
import sys
from dotenv import load_dotenv

# Ensure app modules are importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Load environment variables from .env in PROJECT root or ai/ dir
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env"))
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
load_dotenv()

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from database import init_db, SessionLocal
from models import ProjectModel, IssueModel, DebugSessionModel
from routes import projects, issues, debug
from services.gemini_service import get_ai_provider_name, is_gemini_configured, check_gemini_availability
from tools.path_utils import resolve_safe_path

app = FastAPI(
    title="DebugPilot API",
    description="AI-Powered Autonomous Software Debugging & Repair Agent Backend",
    version="1.0.0"
)

# Enable CORS for local React frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers
app.include_router(projects.router)
app.include_router(issues.router)
app.include_router(debug.router)


def seed_demo_projects():
    """Seeds the 3 static demo projects into the database (used only when explicitly enabled or in tests)."""
    db = SessionLocal()
    try:
        ai_provider = get_ai_provider_name()
        base_demo_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "demo"))

        # PROJECT 1: Auth API
        p1 = db.query(ProjectModel).filter(ProjectModel.id == "PRJ-DEMO-01").first()
        p1_path = os.path.join(base_demo_dir, "demo_project")
        if not p1:
            p1 = ProjectModel(
                id="PRJ-DEMO-01",
                name="Demo Authentication API",
                description="Python FastAPI authentication microservice with user lookup repository.",
                language="Python",
                framework="FastAPI",
                path=p1_path,
                status="Active"
            )
            db.add(p1)
        else:
            p1.path = p1_path
        db.commit()

        if not db.query(IssueModel).filter(IssueModel.id == "ISSUE-DEMO-01").first():
            db.add(IssueModel(
                id="ISSUE-DEMO-01",
                project_id="PRJ-DEMO-01",
                title="Login API returns 500 for unknown user",
                description="When a user tries to log in with an email that does not exist in the repository, the login operation crashes with a TypeError.",
                error_message="TypeError: 'NoneType' object is not subscriptable",
                stack_trace="Traceback (most recent call last):\n  File \"ai/demo/demo_project/main.py\", line 18, in handle_login_request\n    result = login(email, password)\n  File \"ai/demo/demo_project/auth_service.py\", line 21, in login\n    \"email\": user[\"email\"],\n             ~~~~^^^^^^^^^\nTypeError: 'NoneType' object is not subscriptable",
                status="OPEN"
            ))
            db.commit()

        if not db.query(DebugSessionModel).filter(DebugSessionModel.id == "SESS-DEMO-01").first():
            db.add(DebugSessionModel(
                id="SESS-DEMO-01",
                issue_id="ISSUE-DEMO-01",
                status="IDLE",
                ai_provider=ai_provider
            ))
            db.commit()

        # PROJECT 2: Calculator Service
        p2 = db.query(ProjectModel).filter(ProjectModel.id == "PRJ-DEMO-02").first()
        p2_path = os.path.join(base_demo_dir, "demo_calc_api")
        if not p2:
            p2 = ProjectModel(
                id="PRJ-DEMO-02",
                name="Demo Calculator Service",
                description="Simple Python math service with zero division calculation error.",
                language="Python",
                framework="Python",
                path=p2_path,
                status="Active"
            )
            db.add(p2)
        else:
            p2.path = p2_path
        db.commit()

        if not db.query(IssueModel).filter(IssueModel.id == "ISSUE-DEMO-02").first():
            db.add(IssueModel(
                id="ISSUE-DEMO-02",
                project_id="PRJ-DEMO-02",
                title="Division by Zero crashes calculator",
                description="When dividing numbers with b = 0, the divide function crashes with ZeroDivisionError.",
                error_message="ZeroDivisionError: division by zero",
                stack_trace="Traceback (most recent call last):\n  File \"ai/demo/demo_calc_api/tests/test_calc.py\", line 18, in test_divide_by_zero\n    result = divide(10.0, 0.0)\n  File \"ai/demo/demo_calc_api/calculator.py\", line 10, in divide\n    return a / b\nZeroDivisionError: division by zero",
                status="OPEN"
            ))
            db.commit()

        if not db.query(DebugSessionModel).filter(DebugSessionModel.id == "SESS-DEMO-02").first():
            db.add(DebugSessionModel(
                id="SESS-DEMO-02",
                issue_id="ISSUE-DEMO-02",
                status="IDLE",
                ai_provider=ai_provider
            ))
            db.commit()

        # PROJECT 3: Shopping Cart Service
        p3 = db.query(ProjectModel).filter(ProjectModel.id == "PRJ-DEMO-03").first()
        p3_path = os.path.join(base_demo_dir, "demo_cart_api")
        if not p3:
            p3 = ProjectModel(
                id="PRJ-DEMO-03",
                name="Demo Shopping Cart API",
                description="E-commerce cart calculation service with missing item price sum error.",
                language="Python",
                framework="Python",
                path=p3_path,
                status="Active"
            )
            db.add(p3)
        else:
            p3.path = p3_path
        db.commit()

        if not db.query(IssueModel).filter(IssueModel.id == "ISSUE-DEMO-03").first():
            db.add(IssueModel(
                id="ISSUE-DEMO-03",
                project_id="PRJ-DEMO-03",
                title="Cart calculation crashes on null price items",
                description="Calculating order total fails when an item price is None.",
                error_message="TypeError: unsupported operand type(s) for +: 'float' and 'NoneType'",
                stack_trace="Traceback (most recent call last):\n  File \"ai/demo/demo_cart_api/tests/test_cart.py\", line 22, in test_cart_with_missing_price\n    assert calculate_total(items) == 800.0\n  File \"ai/demo/demo_cart_api/cart_service.py\", line 12, in calculate_total\n    total += price\nTypeError: unsupported operand type(s) for +: 'float' and 'NoneType'",
                status="OPEN"
            ))
            db.commit()

        if not db.query(DebugSessionModel).filter(DebugSessionModel.id == "SESS-DEMO-03").first():
            db.add(DebugSessionModel(
                id="SESS-DEMO-03",
                issue_id="ISSUE-DEMO-03",
                status="IDLE",
                ai_provider=ai_provider
            ))
            db.commit()

    finally:
        db.close()


@app.on_event("startup")
def startup_event():
    """Initializes database tables. Static demo projects are no longer auto-seeded by default."""
    init_db()
    if os.getenv("DEBUGPILOT_SEED_DEMO", "").lower() in ("1", "true", "yes"):
        seed_demo_projects()


@app.get("/api/health")
def health_check():
    """Health check endpoint with live Gemini availability probe."""
    ai_status = check_gemini_availability()
    return {
        "status": "healthy",
        "service": "DebugPilot Backend Agent Engine",
        "ai_mode": ai_status["provider"],
        "gemini_available": ai_status["available"],
        "gemini_model": ai_status.get("model"),
        "status_details": ai_status.get("reason"),
        "fallback_active": not ai_status["available"],
        "gemini_configured": is_gemini_configured()
    }


# Static Frontend Mount for Unified Single-Server Serving
FRONTEND_DIST = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist"))

if os.path.exists(FRONTEND_DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(FRONTEND_DIST, "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        if full_path:
            safe_path, err = resolve_safe_path(FRONTEND_DIST, full_path)
            if err or not safe_path:
                raise HTTPException(status_code=404, detail="Resource not found")
            if os.path.exists(safe_path) and os.path.isfile(safe_path):
                return FileResponse(safe_path)
        return FileResponse(os.path.join(FRONTEND_DIST, "index.html"))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
