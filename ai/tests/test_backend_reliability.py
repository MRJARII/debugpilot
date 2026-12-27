"""
Backend Reliability, Security, and Test Runner Verification Suite
"""

import os
import sys
import tempfile
import shutil
import unittest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

# Add ai/app and ai/tests to import path
APP_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app"))
TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)
if TESTS_DIR not in sys.path:
    sys.path.insert(0, TESTS_DIR)

from database import Base  # noqa: E402
from models import ProjectModel, IssueModel, DebugSessionModel, PatchModel  # noqa: E402
from tools.read_file import read_file  # noqa: E402
from tools.apply_patch import apply_patch, restore_backup  # noqa: E402
from tools.run_tests import run_tests  # noqa: E402
from services.agent_service import run_agent_workflow, execute_patch_and_verify  # noqa: E402
from main import app  # noqa: E402
from test_db_helper import IsolatedTestDB  # noqa: E402


class TestPathSecurity(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="dp_sec_")
        self.proj = os.path.join(self.tmpdir, "demo_project")
        self.sibling = os.path.join(self.tmpdir, "demo_project_evil")
        os.makedirs(self.proj, exist_ok=True)
        os.makedirs(self.sibling, exist_ok=True)
        with open(os.path.join(self.proj, "ok.py"), "w", encoding="utf-8") as f:
            f.write("x = 1\n")
        with open(os.path.join(self.sibling, "secret.py"), "w", encoding="utf-8") as f:
            f.write("SECRET = 'top'\n")

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_read_file_blocks_traversal_and_prefix_bypass(self):
        res_valid = read_file(self.proj, "ok.py")
        self.assertEqual(res_valid.get("content"), "x = 1\n")

        res_dotdot = read_file(self.proj, "../demo_project_evil/secret.py")
        self.assertIn("error", res_dotdot)

        # Prefix bypass: sibling folder starts with project path string
        res_prefix = read_file(self.proj, os.path.join(self.sibling, "secret.py"))
        self.assertIn("error", res_prefix)

        # Cross-drive path on Windows
        res_drive = read_file(self.proj, "C:\\Windows\\System32\\drivers\\etc\\hosts")
        self.assertIn("error", res_drive)

    def test_apply_patch_blocks_traversal_and_supports_backup_restore(self):
        res_escape = apply_patch(self.proj, "../demo_project_evil/secret.py", "hacked")
        self.assertIn("error", res_escape)

        res_ok = apply_patch(self.proj, "ok.py", "x = 2\n")
        self.assertEqual(res_ok["status"], "success")
        self.assertEqual(res_ok["backup_content"], "x = 1\n")
        self.assertTrue(res_ok["existed"])

        res_restore = restore_backup(self.proj, "ok.py", res_ok["backup_content"], res_ok["existed"])
        self.assertEqual(res_restore["status"], "restored")
        with open(os.path.join(self.proj, "ok.py"), "r", encoding="utf-8") as f:
            self.assertEqual(f.read(), "x = 1\n")


class TestRunTestsAccuracy(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="dp_tests_")

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_collection_error_distinguished_from_test_failure(self):
        tests_dir = os.path.join(self.tmpdir, "tests")
        os.makedirs(tests_dir, exist_ok=True)
        with open(os.path.join(tests_dir, "test_broken.py"), "w", encoding="utf-8") as f:
            f.write("def test_bad(:\n    pass\n")

        res = run_tests(self.tmpdir, "tests/test_broken.py")
        self.assertEqual(res["status"], "ERROR")
        self.assertTrue(res["execution_error"])
        self.assertEqual(res["error_count"], 1)
        self.assertEqual(res["passed_tests"], 0)
        self.assertEqual(res["failed_tests"], 0)
        self.assertIn("error", res)

    def test_skipped_and_passed_counts(self):
        tests_dir = os.path.join(self.tmpdir, "tests")
        os.makedirs(tests_dir, exist_ok=True)
        with open(os.path.join(tests_dir, "test_mix.py"), "w", encoding="utf-8") as f:
            f.write(
                "import pytest\n"
                "def test_ok():\n    assert 1 == 1\n"
                "@pytest.mark.skip(reason='demo')\n"
                "def test_skip():\n    assert False\n"
            )

        res = run_tests(self.tmpdir, "tests/test_mix.py")
        self.assertEqual(res["status"], "PASSED")
        self.assertFalse(res["execution_error"])
        self.assertEqual(res["passed_tests"], 1)
        self.assertEqual(res["skipped_tests"], 1)
        self.assertEqual(res["failed_tests"], 0)
        self.assertEqual(res["total_tests"], 2)


class TestAgentRollbackAndDuplicates(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        self.gemini_patcher = patch("services.agent_service.is_gemini_configured", return_value=True)
        self.hyp_patcher = patch("services.agent_service.generate_root_cause_hypothesis", return_value={
            "success": True, "model_used": "mock-gemini", "title": "Wrong op", "description": "subtracts", "confidence": 0.9, "evidence": "add"
        })
        self.code_patcher = patch("services.agent_service.generate_code_patch", return_value={
            "success": True, "model_used": "mock-gemini", "after_code": "def add(a, b):\n    return a * b\n", "fix_strategy": "flawed"
        })
        self.corr_patcher = patch("services.agent_service.generate_self_correction_patch", return_value={
            "success": True, "model_used": "mock-gemini", "diagnosis_of_previous_failure": "still wrong",
            "revised_hypothesis_title": "Still flawed", "revised_hypothesis_description": "wrong", "after_code": "def add(a, b):\n    return a * b\n"
        })
        self.gemini_patcher.start()
        self.hyp_patcher.start()
        self.code_patcher.start()
        self.corr_patcher.start()

        self.tmpdir = tempfile.mkdtemp(prefix="dp_agent_")
        self.proj_dir = os.path.join(self.tmpdir, "demo_project")
        os.makedirs(os.path.join(self.proj_dir, "tests"), exist_ok=True)

        self.orig_code = "def add(a, b):\n    return a - b\n"
        with open(os.path.join(self.proj_dir, "auth_service.py"), "w", encoding="utf-8") as f:
            f.write(self.orig_code)
        with open(os.path.join(self.proj_dir, "tests", "test_auth.py"), "w", encoding="utf-8") as f:
            f.write(
                "import sys, os\n"
                "sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))\n"
                "from auth_service import add\n"
                "def test_add():\n    assert add(2, 3) == 5\n"
            )

        self.db_path = os.path.join(self.tmpdir, "test.db")
        engine = create_engine(f"sqlite:///{self.db_path}", connect_args={"check_same_thread": False})
        Base.metadata.create_all(bind=engine)
        self.Session = sessionmaker(bind=engine)

    def tearDown(self):
        self.corr_patcher.stop()
        self.code_patcher.stop()
        self.hyp_patcher.stop()
        self.gemini_patcher.stop()
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_failed_patch_rolls_back_and_blocks_duplicates(self):
        db = self.Session()
        try:
            db.add(ProjectModel(
                id="PRJ-TEST", name="Test", language="Python", framework="Python", path=self.proj_dir
            ))
            db.add(IssueModel(
                id="ISS-TEST", project_id="PRJ-TEST", title="Bug", description="d",
                error_message="AssertionError", stack_trace="trace", status="OPEN"
            ))
            db.add(DebugSessionModel(id="SESS-TEST", issue_id="ISS-TEST", status="IDLE"))
            db.commit()

            # 1. Start workflow (autonomously runs attempts, fails on invalid test and rolls back)
            r1 = run_agent_workflow("SESS-TEST", db, auto_verify=True)
            self.assertEqual(r1["status"], "FAILED")
            self.assertEqual(r1["current_status"], "FAILED")

            # 2. Duplicate start must be rejected
            r_dup = run_agent_workflow("SESS-TEST", db)
            self.assertIn("error", r_dup)

            # 3. Verify original file was restored
            with open(os.path.join(self.proj_dir, "auth_service.py"), "r", encoding="utf-8") as f:
                self.assertEqual(f.read(), self.orig_code)

            # 4. Verify issue was NOT marked RESOLVED and patch is ROLLED_BACK
            patch = db.query(PatchModel).filter(PatchModel.session_id == "SESS-TEST").first()
            issue = db.query(IssueModel).filter(IssueModel.id == "ISS-TEST").first()
            self.assertEqual(issue.status, "OPEN")
            self.assertEqual(patch.status, "ROLLED_BACK")
        finally:
            db.close()


class TestApiRoutesAndE2E(unittest.TestCase):
    def setUp(self):
        self.test_db = IsolatedTestDB(seed_demo=True).start()

    def tearDown(self):
        self.test_db.stop()

    def test_unknown_api_route_returns_404(self):
        with TestClient(app) as client:
            res = client.get("/api/nonexistent-endpoint")
            self.assertEqual(res.status_code, 404)

    def test_spa_static_serving_and_traversal_protection(self):
        with TestClient(app) as client:
            # 1. Root serves index.html
            r_root = client.get("/")
            self.assertEqual(r_root.status_code, 200)
            self.assertIn("DebugPilot", r_root.text)

            # 2. Normal static asset inside dist serves 200
            r_font = client.get("/fonts/general-sans/GeneralSans-Regular.woff2")
            self.assertEqual(r_font.status_code, 200)
            self.assertGreater(len(r_font.content), 1000)

            # 3. Missing non-API path falls back to SPA index.html
            r_spa = client.get("/debug/SESS-DEMO-01")
            self.assertEqual(r_spa.status_code, 200)
            self.assertIn("DebugPilot", r_spa.text)

            # 4. Encoded path traversal attempts must return 404 from serve_spa
            for bad_path in ["/..%2F..%2F.env", "/..%2Fai%2Fdebugpilot.db"]:
                r_trav = client.get(bad_path)
                self.assertEqual(r_trav.status_code, 404)
                self.assertNotIn("GEMINI_API_KEY", r_trav.text)

            # 5. Direct serve_spa call with unnormalized traversal must raise 404
            import asyncio
            from fastapi import HTTPException
            from main import serve_spa
            with self.assertRaises(HTTPException) as ctx:
                asyncio.run(serve_spa("../../.env"))
            self.assertEqual(ctx.exception.status_code, 404)

    def test_create_session_uses_dynamic_ai_provider(self):
        from unittest.mock import patch
        with patch("routes.debug.get_ai_provider_name", return_value="Live Gemini (gemini-3.1-flash-lite)"):
            with TestClient(app) as client:
                res = client.post("/api/debug/sessions", json={"issue_id": "ISSUE-DEMO-01"})
                self.assertEqual(res.status_code, 200)
                self.assertEqual(res.json()["ai_provider"], "Live Gemini (gemini-3.1-flash-lite)")

    def test_isolated_db_does_not_modify_live_db(self):
        import database
        self.assertNotEqual(
            os.path.realpath(self.test_db.db_path),
            os.path.realpath(database.DB_PATH),
        )
        self.assertTrue(os.path.exists(self.test_db.db_path))

    def test_demo_01_full_cycle_and_reset(self):
        from unittest.mock import patch
        with patch("services.agent_service.is_gemini_configured", return_value=False):
            with TestClient(app) as client:
                # Ensure clean IDLE state
                client.post("/api/debug/sessions/SESS-DEMO-01/reset")

                # Start debugging
                r_start = client.post("/api/debug/sessions/SESS-DEMO-01/start")
                self.assertEqual(r_start.status_code, 200)
                self.assertIn(r_start.json()["current_status"], ["PATCH_GENERATED", "VERIFIED"])

                # Duplicate start must return 400
                r_dup_start = client.post("/api/debug/sessions/SESS-DEMO-01/start")
                self.assertEqual(r_dup_start.status_code, 400)

                # Apply patch & verify
                r_apply = client.post("/api/debug/sessions/SESS-DEMO-01/apply-patch")
                self.assertEqual(r_apply.status_code, 200)
                self.assertEqual(r_apply.json()["status"], "VERIFIED")
                self.assertEqual(r_apply.json()["passed_tests"], 2)
                self.assertEqual(r_apply.json()["failed_tests"], 0)

                # Duplicate apply-patch must return 400
                r_dup_apply = client.post("/api/debug/sessions/SESS-DEMO-01/apply-patch")
                self.assertEqual(r_dup_apply.status_code, 400)

                # Reset back to initial buggy state
                r_reset = client.post("/api/debug/sessions/SESS-DEMO-01/reset")
                self.assertEqual(r_reset.status_code, 200)


if __name__ == "__main__":
    unittest.main()
