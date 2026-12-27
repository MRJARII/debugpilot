"""
Unit and Integration Tests for Genuine AI Debugging Agent
Tests:
- Stack trace parsing (frames, culpable location, exception types)
- AST code analysis and context extraction
- AST patch validation and security guards
- Gemini service JSON parsing and offline safety
- End-to-end agent workflow execution and verification
"""

import os
import sys
import unittest
from fastapi.testclient import TestClient

# Ensure app and tests modules are importable
app_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app"))
tests_dir = os.path.dirname(os.path.abspath(__file__))
if app_dir not in sys.path:
    sys.path.insert(0, app_dir)
if tests_dir not in sys.path:
    sys.path.insert(0, tests_dir)

from tools.stack_trace_parser import parse_stack_trace
from tools.code_analyzer import analyze_source_code
from tools.patch_validator import validate_patch
from services.gemini_service import extract_json_from_response, is_gemini_configured
from main import app
from test_db_helper import IsolatedTestDB


class TestStackTraceParser(unittest.TestCase):
    def test_parse_auth_api_stack_trace(self):
        trace = (
            'Traceback (most recent call last):\n'
            '  File "ai/demo/demo_project/main.py", line 18, in handle_login_request\n'
            '    result = login(email, password)\n'
            '  File "ai/demo/demo_project/auth_service.py", line 21, in login\n'
            '    "email": user["email"],\n'
            '             ~~~~^^^^^^^^^\n'
            'TypeError: \'NoneType\' object is not subscriptable'
        )
        res = parse_stack_trace(trace)
        self.assertEqual(res["exception_type"], "TypeError")
        self.assertIn("not subscriptable", res["exception_message"])
        self.assertEqual(res["culpable_file"], "auth_service.py")
        self.assertEqual(res["culpable_line"], 21)
        self.assertEqual(res["culpable_function"], "login")
        self.assertEqual(len(res["frames"]), 2)

    def test_parse_calculator_stack_trace(self):
        trace = (
            'Traceback (most recent call last):\n'
            '  File "ai/demo/demo_calc_api/tests/test_calc.py", line 18, in test_divide_by_zero\n'
            '    result = divide(10.0, 0.0)\n'
            '  File "ai/demo/demo_calc_api/calculator.py", line 10, in divide\n'
            '    return a / b\n'
            'ZeroDivisionError: division by zero'
        )
        res = parse_stack_trace(trace)
        self.assertEqual(res["exception_type"], "ZeroDivisionError")
        self.assertEqual(res["exception_message"], "division by zero")
        self.assertEqual(res["culpable_file"], "calculator.py")
        self.assertEqual(res["culpable_line"], 10)
        self.assertEqual(res["culpable_function"], "divide")

    def test_parse_cart_stack_trace(self):
        trace = (
            'Traceback (most recent call last):\n'
            '  File "ai/demo/demo_cart_api/tests/test_cart.py", line 22, in test_cart_with_missing_price\n'
            '    assert calculate_total(items) == 800.0\n'
            '  File "ai/demo/demo_cart_api/cart_service.py", line 12, in calculate_total\n'
            '    total += price\n'
            'TypeError: unsupported operand type(s) for +: \'float\' and \'NoneType\''
        )
        res = parse_stack_trace(trace)
        self.assertEqual(res["exception_type"], "TypeError")
        self.assertEqual(res["culpable_file"], "cart_service.py")
        self.assertEqual(res["culpable_line"], 12)
        self.assertEqual(res["culpable_function"], "calculate_total")


class TestCodeAnalyzer(unittest.TestCase):
    def setUp(self):
        self.demo_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "demo", "demo_calc_api"))

    def test_analyze_calculator_function(self):
        res = analyze_source_code(self.demo_dir, "calculator.py", target_line=10)
        self.assertNotIn("error", res)
        self.assertEqual(res["enclosing_function"], "divide")
        self.assertIsNotNone(res["function_code"])
        self.assertIn("def divide", res["function_code"])
        self.assertIn("return a / b", res["function_code"])
        self.assertIn(">>>", res["context_snippet"])


class TestPatchValidator(unittest.TestCase):
    def test_valid_patch_passes(self):
        code = (
            "def divide(a: float, b: float):\n"
            "    if b == 0:\n"
            "        return None\n"
            "    return a / b\n"
        )
        val = validate_patch(code, expected_function="divide")
        self.assertTrue(val["valid"])
        self.assertIsNone(val["error_type"])

    def test_syntax_error_rejected(self):
        bad_code = "def divide(a, b):\n    if b == 0 return None\n"
        val = validate_patch(bad_code)
        self.assertFalse(val["valid"])
        self.assertEqual(val["error_type"], "SyntaxError")

    def test_prohibited_subprocess_rejected(self):
        malicious = (
            "import subprocess\n"
            "def divide(a, b):\n"
            "    subprocess.run(['dir'])\n"
            "    return a / b\n"
        )
        val = validate_patch(malicious)
        self.assertFalse(val["valid"])
        self.assertEqual(val["error_type"], "SecurityViolation")

    def test_prohibited_os_system_rejected(self):
        malicious = (
            "import os\n"
            "def divide(a, b):\n"
            "    os.system('calc.exe')\n"
            "    return a / b\n"
        )
        val = validate_patch(malicious)
        self.assertFalse(val["valid"])
        self.assertEqual(val["error_type"], "SecurityViolation")

    def test_expected_function_removal_rejected(self):
        code = "def multiply(a, b):\n    return a * b\n"
        val = validate_patch(code, expected_function="divide")
        self.assertFalse(val["valid"])
        self.assertEqual(val["error_type"], "StructuralIntegrityError")


class TestGeminiServiceParsing(unittest.TestCase):
    def test_extract_json_direct(self):
        data = extract_json_from_response('{"title": "Bug Title", "confidence": 0.95}')
        self.assertEqual(data["title"], "Bug Title")
        self.assertEqual(data["confidence"], 0.95)

    def test_extract_json_from_markdown_fence(self):
        fenced = (
            "Here is the analysis:\n"
            "```json\n"
            "{\n"
            '  "title": "Division by Zero Defect",\n'
            '  "confidence": 0.99\n'
            "}\n"
            "```\n"
            "Hope this helps!"
        )
        data = extract_json_from_response(fenced)
        self.assertEqual(data["title"], "Division by Zero Defect")
        self.assertEqual(data["confidence"], 0.99)


class TestFullAgentWorkflowGenuinePipeline(unittest.TestCase):
    def setUp(self):
        self.test_db = IsolatedTestDB(seed_demo=True).start()
        self.client = TestClient(app)

    def tearDown(self):
        self.client.post("/api/debug/sessions/SESS-DEMO-02/reset")
        self.test_db.stop()

    def test_demo_02_calculator_genuine_workflow_cycle(self):
        # 1. Reset Calc session to initial buggy state
        reset_res = self.client.post("/api/debug/sessions/SESS-DEMO-02/reset")
        self.assertEqual(reset_res.status_code, 200)

        # 2. Start debugging workflow
        start_res = self.client.post("/api/debug/sessions/SESS-DEMO-02/start")
        self.assertEqual(start_res.status_code, 200)
        body = start_res.json()
        self.assertEqual(body["status"], "success")
        self.assertIn(body["current_status"], ["PATCH_GENERATED", "VERIFIED"])

        # 3. Verify session state & agent steps
        detail_res = self.client.get("/api/debug/sessions/SESS-DEMO-02")
        self.assertEqual(detail_res.status_code, 200)
        session_data = detail_res.json()
        self.assertIn(session_data["status"], ["PATCH_GENERATED", "VERIFIED"])

        steps = session_data.get("steps", [])
        self.assertEqual(len(steps), 6)
        step_titles = [s["title"] for s in steps]
        self.assertIn("Parse Stack Trace", step_titles)
        self.assertIn("Inspect Project Layout", step_titles)
        self.assertIn("Analyze Source Code", step_titles)
        self.assertIn("Execute Baseline Test Suite", step_titles)
        self.assertIn("Formulate Root-Cause Hypothesis", step_titles)
        self.assertIn("Generate & Validate Code Patch", step_titles)

        # Check patch generated
        patches = session_data.get("patches", [])
        self.assertEqual(len(patches), 1)
        patch = patches[0]
        self.assertEqual(patch["affected_file"], "calculator.py")
        self.assertIn("--- a/", patch["diff_text"])

        # 4. Apply patch and verify
        apply_res = self.client.post("/api/debug/sessions/SESS-DEMO-02/apply-patch")
        self.assertEqual(apply_res.status_code, 200)
        apply_data = apply_res.json()
        self.assertEqual(apply_data["status"], "VERIFIED")
        self.assertFalse(apply_data["rolled_back"])
        self.assertEqual(apply_data["failed_tests"], 0)
        self.assertGreater(apply_data["passed_tests"], 0)

        # Check final session status
        final_detail = self.client.get("/api/debug/sessions/SESS-DEMO-02").json()
        self.assertEqual(final_detail["status"], "VERIFIED")
        self.assertEqual(len(final_detail.get("steps", [])), 8)

        # 5. Cleanly reset back to initial buggy state
        final_reset = self.client.post("/api/debug/sessions/SESS-DEMO-02/reset")
        self.assertEqual(final_reset.status_code, 200)
        reset_detail = self.client.get("/api/debug/sessions/SESS-DEMO-02").json()
        self.assertEqual(reset_detail["status"], "IDLE")

    def test_full_workflow_with_gemini_llm_mode(self):
        from unittest.mock import patch

        mock_hypothesis = {
            "success": True,
            "model_used": "gemini-2.5-flash",
            "title": "LLM Identified Division By Zero Bug",
            "description": "The divide function divides by b without guarding against zero denominator.",
            "confidence": 0.98,
            "affected_file": "calculator.py",
            "affected_function": "divide",
            "evidence": "• calculator.py: line 10 has return a / b without check."
        }

        mock_patch = {
            "success": True,
            "model_used": "gemini-2.5-flash",
            "after_code": (
                '"""\nCalculator Module\n"""\n\n'
                'def divide(a: float, b: float):\n'
                '    """Divides number a by b."""\n'
                '    if b == 0:\n'
                '        return None\n'
                '    return a / b\n'
            ),
            "explanation": "Added zero denominator check",
            "fix_strategy": "Zero check guard"
        }

        with patch("services.agent_service.is_gemini_configured", return_value=True), \
             patch("services.agent_service.generate_root_cause_hypothesis", return_value=mock_hypothesis), \
             patch("services.agent_service.generate_code_patch", return_value=mock_patch):

            self.client.post("/api/debug/sessions/SESS-DEMO-02/reset")
            start_res = self.client.post("/api/debug/sessions/SESS-DEMO-02/start")
            self.assertEqual(start_res.status_code, 200)

            # Inspect session
            session_data = self.client.get("/api/debug/sessions/SESS-DEMO-02").json()
            self.assertIn(session_data["status"], ["PATCH_GENERATED", "VERIFIED"])

            # Check hypothesis was taken from Gemini
            hypotheses = session_data["hypotheses"]
            self.assertEqual(len(hypotheses), 1)
            self.assertEqual(hypotheses[0]["title"], "LLM Identified Division By Zero Bug")
            self.assertEqual(hypotheses[0]["confidence"], 0.98)

            # Check step 5 mentions Gemini model
            steps = session_data["steps"]
            step5 = next(s for s in steps if s["step_number"] == 5)
            self.assertIn("gemini-2.5-flash", step5["summary"])

            # Verify and apply
            apply_res = self.client.post("/api/debug/sessions/SESS-DEMO-02/apply-patch")
            self.assertEqual(apply_res.status_code, 200)
            self.assertEqual(apply_res.json()["status"], "VERIFIED")

            # Reset
            self.client.post("/api/debug/sessions/SESS-DEMO-02/reset")


if __name__ == "__main__":
    unittest.main()
