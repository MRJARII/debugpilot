"""
Automated End-to-End Test Suite for Dynamic Python Project Registration,
Inspection, Test Discovery, Issue Creation, Debugging, Persistence, and Security.
Uses a brand-new temporary Python project (not any of the 3 demo repositories).
"""

import os
import sys
import shutil
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient

app_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app"))
tests_dir = os.path.dirname(os.path.abspath(__file__))
if app_dir not in sys.path:
    sys.path.insert(0, app_dir)
if tests_dir not in sys.path:
    sys.path.insert(0, tests_dir)

from main import app
from test_db_helper import IsolatedTestDB


BUGGY_DISCOUNT_CODE = '''"""Discount Engine Module."""


def calculate_average_discount(discounts):
    """Computes average discount across orders."""
    total = sum(discounts)
    return total / len(discounts)
'''

FIXED_DISCOUNT_CODE = '''"""Discount Engine Module."""


def calculate_average_discount(discounts):
    """Computes average discount across orders."""
    if not discounts:
        return 0.0
    total = sum(discounts)
    return total / len(discounts)
'''

TEST_DISCOUNT_CODE = '''import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.discount_engine import calculate_average_discount


def test_average_discount_non_empty():
    assert calculate_average_discount([10.0, 20.0]) == 15.0


def test_average_discount_empty_list():
    assert calculate_average_discount([]) == 0.0
'''


class TestDynamicProjectPlatform(unittest.TestCase):
    def setUp(self):
        self.test_db = IsolatedTestDB(seed_demo=True).start()
        self.proj_dir = tempfile.mkdtemp(prefix="dp_custom_proj_")
        os.makedirs(os.path.join(self.proj_dir, "src"), exist_ok=True)
        os.makedirs(os.path.join(self.proj_dir, "tests"), exist_ok=True)

        with open(os.path.join(self.proj_dir, "requirements.txt"), "w", encoding="utf-8") as f:
            f.write("pytest>=8.0.0\n")
        with open(os.path.join(self.proj_dir, "src", "__init__.py"), "w", encoding="utf-8") as f:
            f.write("")
        with open(os.path.join(self.proj_dir, "src", "discount_engine.py"), "w", encoding="utf-8") as f:
            f.write(BUGGY_DISCOUNT_CODE)
        with open(os.path.join(self.proj_dir, "tests", "test_discount.py"), "w", encoding="utf-8") as f:
            f.write(TEST_DISCOUNT_CODE)

        # Second project with NO tests
        self.notest_dir = tempfile.mkdtemp(prefix="dp_notest_proj_")
        with open(os.path.join(self.notest_dir, "app.py"), "w", encoding="utf-8") as f:
            f.write("def hello():\n    return 'world'\n")

    def tearDown(self):
        self.test_db.stop()
        shutil.rmtree(self.proj_dir, ignore_errors=True)
        shutil.rmtree(self.notest_dir, ignore_errors=True)

    def test_full_dynamic_project_workflow_and_persistence(self):
        mock_hyp = {
            "success": True,
            "model_used": "gemini-3.1-flash-lite",
            "title": "ZeroDivisionError on empty discounts list",
            "description": "len(discounts) is 0 when discounts is empty, raising ZeroDivisionError.",
            "confidence": 0.97,
            "affected_file": "src/discount_engine.py",
            "affected_function": "calculate_average_discount",
            "evidence": "src/discount_engine.py divides by len(discounts) without empty guard.",
        }
        mock_patch = {
            "success": True,
            "model_used": "gemini-3.1-flash-lite",
            "after_code": FIXED_DISCOUNT_CODE,
            "fix_strategy": "Guard empty discounts sequence and return 0.0",
        }

        with TestClient(app) as client:
            # 1. Register new dynamic project
            r_reg = client.post("/api/projects", json={
                "path": self.proj_dir,
                "name": "Custom Discount Service",
            })
            self.assertEqual(r_reg.status_code, 200)
            proj = r_reg.json()
            proj_id = proj["id"]
            self.assertNotIn(proj_id, ["PRJ-DEMO-01", "PRJ-DEMO-02", "PRJ-DEMO-03"])
            self.assertEqual(proj["test_framework"], "pytest")
            self.assertEqual(proj["dependencies_file"], "requirements.txt")

            # Duplicate registration of same path blocked with 409
            r_dup = client.post("/api/projects", json={"path": self.proj_dir})
            self.assertEqual(r_dup.status_code, 409)

            # 2. Inspect tree & safe file reading
            r_tree = client.get(f"/api/projects/{proj_id}/tree")
            self.assertEqual(r_tree.status_code, 200)
            self.assertIn("src/discount_engine.py", r_tree.json()["source_files"])
            self.assertIn("tests/test_discount.py", r_tree.json()["test_files"])

            r_file = client.get(f"/api/projects/{proj_id}/file", params={"path": "src/discount_engine.py"})
            self.assertEqual(r_file.status_code, 200)
            self.assertIn("calculate_average_discount", r_file.json()["content"])

            # Path traversal must be blocked with 403
            r_trav = client.get(f"/api/projects/{proj_id}/file", params={"path": "../../.env"})
            self.assertEqual(r_trav.status_code, 403)

            # 3. Scan for errors -> detects failing test and creates real issue in SQLite
            r_scan = client.post(f"/api/projects/{proj_id}/scan")
            self.assertEqual(r_scan.status_code, 200)
            scan_data = r_scan.json()
            self.assertEqual(scan_data["status"], "failures_found")
            self.assertEqual(scan_data["total_tests"], 2)
            self.assertEqual(scan_data["passed_tests"], 1)
            self.assertEqual(scan_data["failed_tests"], 1)
            self.assertEqual(scan_data["issues_created"], 1)
            issue_id = scan_data["created_issues"][0]["id"]

            # 4. Repeat scan must NOT create duplicate active issues
            r_scan2 = client.post(f"/api/projects/{proj_id}/scan")
            self.assertEqual(r_scan2.status_code, 200)
            self.assertEqual(r_scan2.json()["issues_created"], 0)
            self.assertEqual(r_scan2.json()["issues_skipped_duplicates"], 1)

            # 5. Create debug session and run agent against custom project
            r_sess = client.post("/api/debug/sessions", json={"issue_id": issue_id})
            self.assertEqual(r_sess.status_code, 200)
            sess_id = r_sess.json()["id"]

            with patch("services.agent_service.is_gemini_configured", return_value=True), \
                 patch("services.agent_service.generate_root_cause_hypothesis", return_value=mock_hyp), \
                 patch("services.agent_service.generate_code_patch", return_value=mock_patch):

                r_start = client.post(f"/api/debug/sessions/{sess_id}/start")
                self.assertEqual(r_start.status_code, 200)

                sess_detail = client.get(f"/api/debug/sessions/{sess_id}").json()
                self.assertEqual(sess_detail["patches"][0]["affected_file"], "src/discount_engine.py")
                self.assertEqual(sess_detail["patches"][0]["affected_function"], "calculate_average_discount")

                # 6. Apply patch & verify pytest passes
                r_apply = client.post(f"/api/debug/sessions/{sess_id}/apply-patch")
                self.assertEqual(r_apply.status_code, 200)
                apply_data = r_apply.json()
                self.assertEqual(apply_data["status"], "VERIFIED")
                self.assertEqual(apply_data["passed_tests"], 2)
                self.assertEqual(apply_data["failed_tests"], 0)

        # 7. Simulate app restart (new TestClient) and confirm SQLite persistence
        with TestClient(app) as client2:
            projects_after = client2.get("/api/projects").json()
            self.assertTrue(any(p["id"] == proj_id for p in projects_after))

            issue_after = client2.get(f"/api/issues/{issue_id}").json()
            self.assertEqual(issue_after["status"], "RESOLVED")

            sess_after = client2.get(f"/api/debug/sessions/{sess_id}").json()
            self.assertEqual(sess_after["status"], "VERIFIED")
            self.assertEqual(len(sess_after["attempts"]), 1)
            self.assertEqual(len(sess_after["test_runs"]), 2)

            # Reset custom project session restores original buggy baseline
            r_reset = client2.post(f"/api/debug/sessions/{sess_id}/reset")
            self.assertEqual(r_reset.status_code, 200)
            with open(os.path.join(self.proj_dir, "src", "discount_engine.py"), "r", encoding="utf-8") as f:
                self.assertEqual(f.read(), BUGGY_DISCOUNT_CODE)

    def test_project_with_no_tests_and_no_demo_fallback(self):
        with TestClient(app) as client:
            r_reg = client.post("/api/projects", json={"path": self.notest_dir})
            self.assertEqual(r_reg.status_code, 200)
            proj_id = r_reg.json()["id"]
            self.assertEqual(r_reg.json()["test_framework"], "None")

            r_scan = client.post(f"/api/projects/{proj_id}/scan")
            self.assertEqual(r_scan.status_code, 200)
            self.assertEqual(r_scan.json()["status"], "no_tests")
            self.assertEqual(r_scan.json()["issues_created"], 0)

            # Custom project must NOT silently fall back to PRJ-DEMO-01 patches when Gemini is unavailable
            r_reg2 = client.post("/api/projects", json={"path": self.proj_dir})
            proj2_id = r_reg2.json()["id"]
            r_scan2 = client.post(f"/api/projects/{proj2_id}/scan")
            issue2_id = r_scan2.json()["created_issues"][0]["id"]
            sess2_id = client.post("/api/debug/sessions", json={"issue_id": issue2_id}).json()["id"]

            with patch("services.agent_service.is_gemini_configured", return_value=False):
                r_start = client.post(f"/api/debug/sessions/{sess2_id}/start")
                self.assertEqual(r_start.status_code, 400)
                self.assertIn("Live Gemini API is required", r_start.json()["detail"])

    def test_assertion_error_in_test_resolves_imported_source_file(self):
        """When a test fails on assert (AssertionError in test file), agent must target the imported source file, not the test file."""
        assert_dir = tempfile.mkdtemp(prefix="dp_assert_proj_")
        try:
            os.makedirs(os.path.join(assert_dir, "src"), exist_ok=True)
            os.makedirs(os.path.join(assert_dir, "tests"), exist_ok=True)
            with open(os.path.join(assert_dir, "src", "discount.py"), "w", encoding="utf-8") as f:
                f.write("def calculate_discount(price, discount_percent):\n    return price + (price * discount_percent / 100)\n")
            with open(os.path.join(assert_dir, "tests", "test_discount.py"), "w", encoding="utf-8") as f:
                f.write(
                    "import os, sys\n"
                    "sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))\n"
                    "from src.discount import calculate_discount\n\n"
                    "def test_normal_discount():\n"
                    "    assert calculate_discount(1000, 10) == 900\n"
                )

            with TestClient(app) as client:
                proj_id = client.post("/api/projects", json={"path": assert_dir}).json()["id"]
                scan = client.post(f"/api/projects/{proj_id}/scan").json()
                self.assertEqual(scan["issues_created"], 1)
                issue = scan["created_issues"][0]
                issue_full = client.get(f"/api/issues/{issue['id']}").json()
                self.assertIn("src/discount.py", issue_full["description"])

                sess_id = client.post("/api/debug/sessions", json={"issue_id": issue["id"]}).json()["id"]
                mock_hyp = {
                    "success": True, "model_used": "gemini-3.1-flash-lite",
                    "title": "Wrong arithmetic sign in calculate_discount",
                    "description": "Adds discount instead of subtracting.",
                    "confidence": 0.99, "evidence": "src/discount.py line 2",
                }
                mock_patch = {
                    "success": True, "model_used": "gemini-3.1-flash-lite",
                    "after_code": "def calculate_discount(price, discount_percent):\n    return price - (price * discount_percent / 100)\n",
                    "fix_strategy": "Subtract discount instead of adding",
                }
                with patch("services.agent_service.is_gemini_configured", return_value=True), \
                     patch("services.agent_service.generate_root_cause_hypothesis", return_value=mock_hyp), \
                     patch("services.agent_service.generate_code_patch", return_value=mock_patch):
                    r_start = client.post(f"/api/debug/sessions/{sess_id}/start")
                    self.assertEqual(r_start.status_code, 200)
                    sess = client.get(f"/api/debug/sessions/{sess_id}").json()
                    self.assertEqual(sess["patches"][0]["affected_file"], "src/discount.py")
                    self.assertEqual(sess["patches"][0]["affected_function"], "calculate_discount")

                    r_apply = client.post(f"/api/debug/sessions/{sess_id}/apply-patch")
                    self.assertEqual(r_apply.status_code, 200)
                    self.assertEqual(r_apply.json()["status"], "VERIFIED")

                # Delete project registration without touching files on disk
                r_del = client.delete(f"/api/projects/{proj_id}")
                self.assertEqual(r_del.status_code, 200)
                self.assertEqual(r_del.json()["deleted_project_id"], proj_id)
                self.assertEqual(client.get(f"/api/projects/{proj_id}").status_code, 404)
                self.assertTrue(os.path.isfile(os.path.join(assert_dir, "src", "discount.py")))
        finally:
            shutil.rmtree(assert_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
