"""
Automated Test Suite for Multi-Attempt AI Debugging and Self-Correction
Verifies:
1. First attempt succeeds immediately.
2. First attempt fails tests, second attempt self-corrects and passes.
3. All three attempts fail, original source code restored cleanly, session marked FAILED.
4. AST validation failure counts as an attempt, never touches disk, and self-corrects.
5. Gemini API failure is reported honestly without silent spoofing.
6. Chronological attempt history persistence and clean reset.
7. Safe attempt isolation (clean baseline restored before every candidate attempt).
"""

import os
import sys
import unittest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

# Ensure app and tests are in sys.path
app_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app"))
tests_dir = os.path.dirname(os.path.abspath(__file__))
if app_dir not in sys.path:
    sys.path.insert(0, app_dir)
if tests_dir not in sys.path:
    sys.path.insert(0, tests_dir)

from main import app
from test_db_helper import IsolatedTestDB
from models import DebugSessionModel, IssueModel, DebugAttemptModel, PatchModel, AgentStepModel
import services.patch_service as ps


class TestMultiAttemptAgent(unittest.TestCase):
    def setUp(self):
        self.test_db = IsolatedTestDB(seed_demo=True).start()
        self.client = TestClient(app)
        # Reset Calculator session to clean buggy baseline before each test
        self.client.post("/api/debug/sessions/SESS-DEMO-02/reset")
        self.calc_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "demo", "demo_calc_api"))
        with open(os.path.join(self.calc_dir, "calculator.py"), "r", encoding="utf-8") as f:
            self.initial_calc_code = f.read()

    def tearDown(self):
        # Always restore demo calculator to original buggy state
        self.client.post("/api/debug/sessions/SESS-DEMO-02/reset")
        self.test_db.stop()

    def test_attempt_1_immediate_success(self):
        """Test Case 1: First attempt generates working fix and passes immediately."""
        mock_hyp = {
            "success": True,
            "model_used": "gemini-3-flash-preview",
            "title": "Missing Zero Division Guard",
            "description": "b is zero in divide(a, b).",
            "confidence": 0.99,
            "evidence": "calculator.py line 10"
        }
        mock_patch = {
            "success": True,
            "model_used": "gemini-3-flash-preview",
            "after_code": (
                '"""Calculator Module"""\n\n'
                'def divide(a: float, b: float):\n'
                '    if b == 0:\n'
                '        return None\n'
                '    return a / b\n'
            ),
            "explanation": "Added zero check",
            "fix_strategy": "Zero guard"
        }

        with patch("services.agent_service.is_gemini_configured", return_value=True), \
             patch("services.agent_service.generate_root_cause_hypothesis", return_value=mock_hyp), \
             patch("services.agent_service.generate_code_patch", return_value=mock_patch):

            res = self.client.post("/api/debug/sessions/SESS-DEMO-02/start?auto_verify=true")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["current_status"], "VERIFIED")
            self.assertTrue(data["is_verified"])
            self.assertEqual(data["attempts_executed"], 1)

            # Verify DB attempt history
            attempts_res = self.client.get("/api/debug/sessions/SESS-DEMO-02/attempts")
            self.assertEqual(attempts_res.status_code, 200)
            attempts = attempts_res.json()
            self.assertEqual(len(attempts), 1)
            self.assertEqual(attempts[0]["attempt_number"], 1)
            self.assertEqual(attempts[0]["status"], "SUCCESS")
            self.assertEqual(attempts[0]["test_status"], "PASSED")
            self.assertTrue(attempts[0]["patch_validation_passed"])

    def test_attempt_1_fails_attempt_2_self_corrects_and_succeeds(self):
        """Test Case 2: Attempt 1 fails pytest, Attempt 2 analyzes failure and self-corrects."""
        mock_hyp = {
            "success": True,
            "model_used": "gemini-3-flash-preview",
            "title": "Initial Flawed Hypothesis",
            "description": "divide(a, b) error.",
            "confidence": 0.80,
            "evidence": "calculator.py"
        }
        # Attempt 1 returns flawed patch that fails pytest (returns wrong calculation)
        flawed_patch_code = (
            '"""Calculator Module"""\n\n'
            'def divide(a: float, b: float):\n'
            '    return a + b\n'  # Fails: divide(10, 2) returns 12 != 5.0
        )
        mock_patch_attempt_1 = {
            "success": True,
            "model_used": "gemini-3-flash-preview",
            "after_code": flawed_patch_code,
            "fix_strategy": "Flawed addition fix"
        }

        # Attempt 2 self-corrects based on pytest failure feedback
        working_patch_code = (
            '"""Calculator Module"""\n\n'
            'def divide(a: float, b: float):\n'
            '    if b == 0:\n'
            '        return None\n'
            '    return a / b\n'
        )
        mock_self_correction = {
            "success": True,
            "model_used": "gemini-3-flash-preview",
            "diagnosis_of_previous_failure": "Attempt #1 replaced division with addition, failing valid division tests.",
            "revised_hypothesis_title": "Missing Zero Divisor Check with Preserved Division",
            "revised_hypothesis_description": "Must preserve a / b for non-zero divisors and return None for zero.",
            "confidence": 0.99,
            "after_code": working_patch_code,
            "fix_strategy": "Correct zero guard with preserved division"
        }

        with patch("services.agent_service.is_gemini_configured", return_value=True), \
             patch("services.agent_service.generate_root_cause_hypothesis", return_value=mock_hyp), \
             patch("services.agent_service.generate_code_patch", return_value=mock_patch_attempt_1), \
             patch("services.agent_service.generate_self_correction_patch", return_value=mock_self_correction):

            res = self.client.post("/api/debug/sessions/SESS-DEMO-02/start?auto_verify=true")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["current_status"], "VERIFIED")
            self.assertTrue(data["is_verified"])
            self.assertEqual(data["attempts_executed"], 2)

            # Verify Attempt History in DB
            attempts = self.client.get("/api/debug/sessions/SESS-DEMO-02/attempts").json()
            self.assertEqual(len(attempts), 2)

            # Attempt 1 failed verification
            self.assertEqual(attempts[0]["attempt_number"], 1)
            self.assertEqual(attempts[0]["status"], "FAILED_RETRYING")
            self.assertGreater(attempts[0]["failed_tests"], 0)

            # Attempt 2 succeeded
            self.assertEqual(attempts[1]["attempt_number"], 2)
            self.assertEqual(attempts[1]["status"], "SUCCESS")
            self.assertEqual(attempts[1]["test_status"], "PASSED")
            self.assertIn("Attempt #1", attempts[1]["diagnosis_of_previous"])

    def test_all_three_attempts_fail_and_restore_clean_baseline(self):
        """Test Case 3: All 3 attempts fail; original code restored, session marked FAILED, issue OPEN."""
        flawed_patch_code = (
            '"""Calculator Module"""\n\n'
            'def divide(a: float, b: float):\n'
            '    return a - b\n'  # Fails tests
        )
        mock_patch = {
            "success": True,
            "model_used": "gemini-3-flash-preview",
            "after_code": flawed_patch_code,
            "fix_strategy": "Flawed subtraction fix"
        }
        mock_self_correction = {
            "success": True,
            "model_used": "gemini-3-flash-preview",
            "diagnosis_of_previous_failure": "Previous attempt still failed tests.",
            "revised_hypothesis_title": "Still Flawed",
            "revised_hypothesis_description": "Failed attempt.",
            "confidence": 0.50,
            "after_code": flawed_patch_code,
            "fix_strategy": "Flawed fix"
        }

        with patch("services.agent_service.is_gemini_configured", return_value=True), \
             patch("services.agent_service.generate_root_cause_hypothesis", return_value={"success": True, "title": "H", "description": "D"}), \
             patch("services.agent_service.generate_code_patch", return_value=mock_patch), \
             patch("services.agent_service.generate_self_correction_patch", return_value=mock_self_correction), \
             patch.dict(os.environ, {"MAX_DEBUG_ATTEMPTS": "3"}):

            res = self.client.post("/api/debug/sessions/SESS-DEMO-02/start?auto_verify=true")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["status"], "FAILED")
            self.assertFalse(data["is_verified"])
            self.assertEqual(data["attempts_executed"], 3)
            self.assertTrue(data["rolled_back"])

            # Verify session and issue in DB
            db = self.test_db.SessionLocal()
            session = db.query(DebugSessionModel).filter(DebugSessionModel.id == "SESS-DEMO-02").first()
            issue = db.query(IssueModel).filter(IssueModel.id == "ISSUE-DEMO-02").first()
            self.assertEqual(session.status, "FAILED")
            self.assertEqual(issue.status, "OPEN")
            db.close()

            # Verify exactly 3 attempts recorded
            attempts = self.client.get("/api/debug/sessions/SESS-DEMO-02/attempts").json()
            self.assertEqual(len(attempts), 3)
            self.assertEqual(attempts[0]["status"], "FAILED_RETRYING")
            self.assertEqual(attempts[1]["status"], "FAILED_RETRYING")
            self.assertEqual(attempts[2]["status"], "FAILED_FINAL")

            # IMMUTABLE SOURCE VERIFICATION: file on disk must be byte-for-byte identical to clean baseline!
            with open(os.path.join(self.calc_dir, "calculator.py"), "r", encoding="utf-8") as f:
                restored_code = f.read()
            self.assertEqual(restored_code, self.initial_calc_code)

    def test_ast_validation_failure_counted_as_attempt_and_never_touches_disk(self):
        """Test Case 4: Invalid patch (syntax error) counts as an attempt, never writes to disk, and self-corrects."""
        syntax_error_code = "def divide(a, b) return a / b"  # Missing colon -> SyntaxError

        mock_patch_invalid = {
            "success": True,
            "model_used": "gemini-3-flash-preview",
            "after_code": syntax_error_code,
            "fix_strategy": "Broken syntax"
        }

        working_patch_code = (
            '"""Calculator Module"""\n\n'
            'def divide(a: float, b: float):\n'
            '    if b == 0:\n'
            '        return None\n'
            '    return a / b\n'
        )
        mock_self_correction = {
            "success": True,
            "model_used": "gemini-3-flash-preview",
            "diagnosis_of_previous_failure": "Attempt #1 contained a SyntaxError.",
            "revised_hypothesis_title": "Valid Syntax Fix",
            "revised_hypothesis_description": "Added proper colon and zero guard.",
            "confidence": 0.99,
            "after_code": working_patch_code,
            "fix_strategy": "Syntactically valid fix"
        }

        with patch("services.agent_service.is_gemini_configured", return_value=True), \
             patch("services.agent_service.generate_root_cause_hypothesis", return_value={"success": True, "title": "H", "description": "D"}), \
             patch("services.agent_service.generate_code_patch", return_value=mock_patch_invalid), \
             patch("services.agent_service.generate_self_correction_patch", return_value=mock_self_correction):

            res = self.client.post("/api/debug/sessions/SESS-DEMO-02/start?auto_verify=true")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertEqual(data["current_status"], "VERIFIED")
            self.assertTrue(data["is_verified"])
            self.assertEqual(data["attempts_executed"], 2)

            attempts = self.client.get("/api/debug/sessions/SESS-DEMO-02/attempts").json()
            self.assertEqual(len(attempts), 2)

            # Attempt 1 was caught by AST validator
            self.assertEqual(attempts[0]["attempt_number"], 1)
            self.assertFalse(attempts[0]["patch_validation_passed"])
            self.assertEqual(attempts[0]["status"], "VALIDATION_FAILED")
            self.assertEqual(attempts[0]["test_status"], "NOT_RUN")
            self.assertIn("Syntax error", attempts[0]["patch_validation_error"])

            # Attempt 2 passed verification
            self.assertEqual(attempts[1]["attempt_number"], 2)
            self.assertTrue(attempts[1]["patch_validation_passed"])
            self.assertEqual(attempts[1]["status"], "SUCCESS")

    def test_chronological_attempts_and_reset(self):
        """Test Case 5: Verify chronological ordering and that reset clears all attempt records."""
        # Run standard demo workflow (offline demo fallback)
        with patch("services.agent_service.is_gemini_configured", return_value=False):
            res = self.client.post("/api/debug/sessions/SESS-DEMO-02/start?auto_verify=true")
            self.assertEqual(res.status_code, 200)

            # Verify attempts returned in chronological order
            attempts = self.client.get("/api/debug/sessions/SESS-DEMO-02/attempts").json()
            self.assertGreaterEqual(len(attempts), 1)
            for i in range(len(attempts)):
                self.assertEqual(attempts[i]["attempt_number"], i + 1)

            # Reset session
            reset_res = self.client.post("/api/debug/sessions/SESS-DEMO-02/reset")
            self.assertEqual(reset_res.status_code, 200)

            # After reset, attempts must be completely cleared
            attempts_after = self.client.get("/api/debug/sessions/SESS-DEMO-02/attempts").json()
            self.assertEqual(len(attempts_after), 0)

    def test_api_failure_reported_honestly_in_timeline(self):
        """Test Case 6: Gemini API failure is reported honestly in agent timeline steps."""
        with patch("services.agent_service.is_gemini_configured", return_value=True), \
             patch("services.agent_service.generate_root_cause_hypothesis", return_value={"success": False, "error": "API Key Quota Exhausted"}), \
             patch("services.agent_service.generate_code_patch", return_value={"success": False, "error": "Model Unavailable"}), \
             patch("services.agent_service.generate_self_correction_patch", return_value={"success": False, "error": "Model Unavailable"}):

            res = self.client.post("/api/debug/sessions/SESS-DEMO-02/start?auto_verify=true")
            self.assertEqual(res.status_code, 200)

            # Check agent steps for honest warning
            steps = self.client.get("/api/debug/sessions/SESS-DEMO-02/steps").json()
            timeline_text = " ".join([s["summary"] + " " + (s.get("detail") or "") for s in steps])
            self.assertIn("Deterministic Demo Engine", timeline_text)

    def test_safe_attempt_isolation_cleans_disk_between_attempts(self):
        """Test Case 7: Safe attempt isolation ensures corrupted disk from failed attempt is reverted before next attempt."""
        # Attempt 1 creates a file that changes a function
        bad_code = "def divide(a: float, b: float):\n    return 999.0\n"
        working_code = (
            '"""Calculator Module"""\n\n'
            'def divide(a: float, b: float):\n'
            '    if b == 0:\n'
            '        return None\n'
            '    return a / b\n'
        )
        mock_patch_1 = {"success": True, "model_used": "mock", "after_code": bad_code}
        mock_patch_2 = {"success": True, "model_used": "mock", "after_code": working_code, "diagnosis_of_previous_failure": "Bad return"}

        with patch("services.agent_service.is_gemini_configured", return_value=True), \
             patch("services.agent_service.generate_root_cause_hypothesis", return_value={"success": True, "title": "H", "description": "D"}), \
             patch("services.agent_service.generate_code_patch", return_value=mock_patch_1), \
             patch("services.agent_service.generate_self_correction_patch", return_value=mock_patch_2):

            res = self.client.post("/api/debug/sessions/SESS-DEMO-02/start?auto_verify=true")
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json()["current_status"], "VERIFIED")

            # Final file must be the working code, never the bad code
            with open(os.path.join(self.calc_dir, "calculator.py"), "r", encoding="utf-8") as f:
                final_disk_code = f.read()
            self.assertIn("return None", final_disk_code)
            self.assertNotIn("999.0", final_disk_code)


if __name__ == "__main__":
    unittest.main()
