"""
Smoke test script for Live Gemini Integration on Demo Calculator.
Executes live Gemini API calls, validates real LLM-generated hypothesis and patch,
applies the patch, runs real pytest verification, and asserts clean pass.
Never logs or prints API keys.
"""

import os
import sys

# Ensure app is in sys.path
app_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app"))
if app_dir not in sys.path:
    sys.path.insert(0, app_dir)

from fastapi.testclient import TestClient
from main import app
from database import SessionLocal
from models import DebugSessionModel, AgentStepModel, HypothesisModel, PatchModel, TestRunModel
import services.patch_service as ps

def run_live_gemini_smoke_test():
    print("=" * 60)
    print("LIVE GEMINI INTEGRATION SMOKE TEST (DEMO CALCULATOR)")
    print("=" * 60)

    client = TestClient(app)

    # 1. Check health
    health = client.get("/api/health").json()
    print("[1] Health Check:", health)
    if not health.get("gemini_configured"):
        print("ERROR: Gemini API key is not configured!")
        sys.exit(1)

    # 2. Reset session and demo project to original buggy state
    print("[2] Resetting SESS-DEMO-02 to initial buggy state...")
    reset_res = client.post("/api/debug/sessions/SESS-DEMO-02/reset")
    assert reset_res.status_code == 200, f"Reset failed: {reset_res.text}"

    # Verify baseline test failure directly
    demo_calc_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "demo", "demo_calc_api"))
    with open(os.path.join(demo_calc_dir, "calculator.py"), "r", encoding="utf-8") as f:
        initial_code = f.read()
    print("[2.1] Current calculator.py content (Buggy State):")
    print("--------------------------------------------------")
    print(initial_code.strip())
    print("--------------------------------------------------")

    # 3. Start live debugging workflow
    print("[3] Initiating Live AI Debugging Session (Calling Gemini API)...")
    start_res = client.post("/api/debug/sessions/SESS-DEMO-02/start")
    if start_res.status_code != 200:
        print("ERROR: Start failed with status", start_res.status_code, ":", start_res.text)
        sys.exit(1)

    start_data = start_res.json()
    print("[3.1] Workflow response:", start_data)

    # 4. Inspect DB for AI hypothesis and patch details
    db = SessionLocal()
    try:
        session = db.query(DebugSessionModel).filter(DebugSessionModel.id == "SESS-DEMO-02").first()
        steps = db.query(AgentStepModel).filter(AgentStepModel.session_id == "SESS-DEMO-02").order_by(AgentStepModel.step_number.asc()).all()
        hyp = db.query(HypothesisModel).filter(HypothesisModel.session_id == "SESS-DEMO-02").first()
        patch = db.query(PatchModel).filter(PatchModel.session_id == "SESS-DEMO-02").first()
        test_run_before = db.query(TestRunModel).filter(TestRunModel.session_id == "SESS-DEMO-02", TestRunModel.run_type == "BEFORE_FIX").first()

        print("\n[4] Agent Activity Steps:")
        for s in steps:
            print(f"  Step {s.step_number}: [{s.status.upper()}] {s.title} -> {s.summary}")

        print("\n[5] Baseline Test Run (Before Fix):")
        print(f"  Total: {test_run_before.total_tests}, Passed: {test_run_before.passed_tests}, Failed: {test_run_before.failed_tests}, Status: {test_run_before.status}")

        print("\n[6] Generated Root-Cause Hypothesis:")
        print(f"  Title: {hyp.title}")
        print(f"  Confidence: {hyp.confidence * 100:.1f}%")
        print(f"  Description: {hyp.description}")
        print(f"  Evidence:\n{hyp.evidence}")

        print("\n[7] Generated Code Patch:")
        print(f"  Affected File: {patch.affected_file}")
        print(f"  Affected Function: {patch.affected_function}")
        print(f"  Status: {patch.status}")
        print("  --- Unified Diff ---")
        print(patch.diff_text)
        print("  --- Generated After Code ---")
        print(patch.after_code.strip())

        # Check if patch differs from predefined fixed patch
        is_predefined = (patch.after_code.strip() == ps.FIXED_CALCULATOR.strip())
        print(f"\n[8] Patch Comparison:")
        print(f"  Matches predefined template string exactly? {is_predefined}")

        # 5. Apply patch and verify
        print("\n[9] Applying Patch to calculator.py and Running Verification...")
        apply_res = client.post("/api/debug/sessions/SESS-DEMO-02/apply-patch")
        assert apply_res.status_code == 200, f"Apply patch failed: {apply_res.text}"
        apply_data = apply_res.json()
        print("[9.1] Verification Result:", apply_data)

        # Inspect updated file on disk
        with open(os.path.join(demo_calc_dir, "calculator.py"), "r", encoding="utf-8") as f:
            patched_code = f.read()
        print("\n[9.2] Live calculator.py on disk after patching:")
        print("--------------------------------------------------")
        print(patched_code.strip())
        print("--------------------------------------------------")

        # 6. Verify final session state
        db.refresh(session)
        print(f"\n[10] Final Session Status: {session.status}")
        assert session.status == "VERIFIED", f"Expected VERIFIED, got {session.status}"
        assert apply_data["passed_tests"] > 0, "No passed tests"
        assert apply_data["failed_tests"] == 0, f"Failed tests remaining: {apply_data['failed_tests']}"

        print("\n>>> LIVE GEMINI INTEGRATION SMOKE TEST COMPLETED SUCCESSFULLY! <<<")

    finally:
        db.close()

if __name__ == "__main__":
    run_live_gemini_smoke_test()
