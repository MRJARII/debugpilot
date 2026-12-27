import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

app_dir = str(Path(__file__).resolve().parents[1] / "app")
tests_dir = str(Path(__file__).resolve().parent)
if app_dir not in sys.path:
    sys.path.insert(0, app_dir)
if tests_dir not in sys.path:
    sys.path.insert(0, tests_dir)

from test_db_helper import IsolatedTestDB


SINGLE_BUG_SOURCE = '''def add_numbers(a, b):
    # Bug: subtracts instead of adding
    return a - b
'''

SINGLE_BUG_FIXED = '''def add_numbers(a, b):
    return a + b
'''

SINGLE_BUG_TESTS = '''from src.calc_helper import add_numbers


def test_add_numbers():
    assert add_numbers(2, 3) == 5
'''

MULTI_BUG_SOURCE = '''def calc_margin(price, rate):
    # Bug 1: adds instead of subtracting
    return price + (price * rate / 100)


def apply_voucher(total, code):
    # Bug 2: wrong comparison operator
    if code == "SAVE20" and total < 200:
        return total - 20
    return total


def share_cost(total, count):
    # Bug 3: zero division
    return total / count
'''

MULTI_BUG_ALL_FIXED = '''def calc_margin(price, rate):
    return price - (price * rate / 100)


def apply_voucher(total, code):
    if code == "SAVE20" and total > 200:
        return total - 20
    return total


def share_cost(total, count):
    if count <= 0:
        return 0
    return total / count
'''

MULTI_BUG_PARTIAL_FIXED = '''def calc_margin(price, rate):
    return price - (price * rate / 100)


def apply_voucher(total, code):
    if code == "SAVE20" and total > 200:
        return total - 20
    return total


def share_cost(total, count):
    # Bug 3 intentionally left unfixed for partial resolution test
    return total / count
'''

MULTI_BUG_TESTS = '''from src.billing import calc_margin, apply_voucher, share_cost


def test_margin_standard():
    assert calc_margin(1000, 10) == 900


def test_margin_full():
    assert calc_margin(1000, 100) == 0


def test_voucher_eligible():
    assert apply_voucher(300, "SAVE20") == 280


def test_share_cost_zero_people():
    assert share_cost(500, 0) == 0
'''


class TestCrossIssueResolution(unittest.TestCase):
    def setUp(self):
        self.db_iso = IsolatedTestDB(seed_demo=True)
        self.db_iso.start()
        from main import app
        self.app = app
        self.client = TestClient(app)
        self.temp_dirs = []

    def tearDown(self):
        for d in self.temp_dirs:
            shutil.rmtree(d, ignore_errors=True)
        self.db_iso.stop()

    def _create_project_fixture(self, source_file_rel: str, source_code: str, test_file_rel: str, test_code: str) -> Path:
        root = Path(tempfile.mkdtemp(prefix="dp_cross_issue_"))
        self.temp_dirs.append(root)
        src_path = root / source_file_rel
        test_path = root / test_file_rel
        src_path.parent.mkdir(parents=True, exist_ok=True)
        test_path.parent.mkdir(parents=True, exist_ok=True)
        (src_path.parent / "__init__.py").write_text("", encoding="utf-8")
        (test_path.parent / "__init__.py").write_text("", encoding="utf-8")
        src_path.write_text(source_code, encoding="utf-8")
        test_path.write_text(test_code, encoding="utf-8")
        (root / "requirements.txt").write_text("pytest\n", encoding="utf-8")
        return root

    def _run_debug_and_apply(self, issue_id: str, fixed_code: str, hypothesis_text: str = "Fix logic bug"):
        sess_resp = self.client.post("/api/debug/sessions", json={"issue_id": issue_id})
        self.assertEqual(sess_resp.status_code, 200, sess_resp.text)
        session_id = sess_resp.json()["id"]

        with (
            patch("services.agent_service.is_gemini_configured", return_value=True),
            patch(
                "services.agent_service.generate_root_cause_hypothesis",
                return_value={
                    "root_cause": hypothesis_text,
                    "confidence_score": 0.95,
                    "reasoning_steps": ["Inspected failing test and target source file."],
                    "affected_component": "target_function",
                    "ai_provider": "Gemini (mocked-test)",
                },
            ),
            patch(
                "services.agent_service.generate_code_patch",
                return_value={
                    "success": True,
                    "model_used": "gemini-3.1-flash-lite",
                    "after_code": fixed_code,
                    "fix_strategy": hypothesis_text,
                },
            ),
            patch(
                "services.agent_service.generate_self_correction_patch",
                return_value={
                    "success": True,
                    "model_used": "gemini-3.1-flash-lite",
                    "after_code": fixed_code,
                    "fix_strategy": hypothesis_text,
                    "diagnosis_of_previous": "Simulated retry with same candidate patch",
                },
            ),
        ):
            start_resp = self.client.post(f"/api/debug/sessions/{session_id}/start")
            self.assertEqual(start_resp.status_code, 200, start_resp.text)

            apply_resp = self.client.post(f"/api/debug/sessions/{session_id}/apply-patch")
            self.assertEqual(apply_resp.status_code, 200, apply_resp.text)
            return session_id, apply_resp.json()

    def test_single_issue_resolution(self):
        project_root = self._create_project_fixture(
            "src/calc_helper.py",
            SINGLE_BUG_SOURCE,
            "tests/test_calc_helper.py",
            SINGLE_BUG_TESTS,
        )
        reg = self.client.post("/api/projects", json={"path": str(project_root), "name": "Single Bug Project"})
        self.assertEqual(reg.status_code, 200, reg.text)
        project_id = reg.json()["id"]

        scan = self.client.post(f"/api/projects/{project_id}/scan")
        self.assertEqual(scan.status_code, 200, scan.text)
        scan_data = scan.json()
        self.assertEqual(scan_data["issues_created"], 1)
        issue_id = scan_data["created_issues"][0]["id"]

        session_id, apply_data = self._run_debug_and_apply(issue_id, SINGLE_BUG_FIXED)
        self.assertEqual(apply_data["status"], "VERIFIED")
        self.assertFalse(apply_data["partial_resolution"])

        cross = apply_data["cross_issue_resolution"]
        self.assertEqual(cross["issues_checked"], 1)
        self.assertEqual(cross["issues_resolved_count"], 1)
        self.assertEqual(cross["auto_resolved_count"], 0)
        self.assertEqual(cross["issues_remaining_count"], 0)

        issue_detail = self.client.get(f"/api/issues/{issue_id}").json()
        self.assertEqual(issue_detail["status"], "RESOLVED")
        self.assertEqual(issue_detail["resolved_by_session_id"], session_id)
        self.assertIsNotNone(issue_detail["resolved_by_patch_id"])

    def test_multi_bug_single_patch_resolves_all_four_issues_and_persists(self):
        project_root = self._create_project_fixture(
            "src/billing.py",
            MULTI_BUG_SOURCE,
            "tests/test_billing.py",
            MULTI_BUG_TESTS,
        )
        reg = self.client.post("/api/projects", json={"path": str(project_root), "name": "Multi Bug Billing"})
        self.assertEqual(reg.status_code, 200, reg.text)
        project_id = reg.json()["id"]

        scan = self.client.post(f"/api/projects/{project_id}/scan")
        self.assertEqual(scan.status_code, 200, scan.text)
        scan_data = scan.json()
        self.assertEqual(scan_data["status"], "failures_found")
        self.assertEqual(scan_data["issues_created"], 4)

        created_ids = [item["id"] for item in scan_data["created_issues"]]
        primary_issue_id = created_ids[0]

        session_id, apply_data = self._run_debug_and_apply(
            primary_issue_id,
            MULTI_BUG_ALL_FIXED,
            hypothesis_text="Fixed calc_margin operator, apply_voucher threshold, and share_cost zero guard.",
        )

        self.assertEqual(apply_data["status"], "VERIFIED")
        self.assertFalse(apply_data["partial_resolution"])

        cross = apply_data["cross_issue_resolution"]
        self.assertEqual(cross["issues_checked"], 4)
        self.assertEqual(cross["issues_resolved_count"], 4)
        self.assertEqual(cross["auto_resolved_count"], 3)
        self.assertEqual(cross["issues_remaining_count"], 0)
        self.assertEqual(len(cross["resolved_issues"]), 4)
        self.assertEqual(len(cross["unresolved_issues"]), 0)

        # Verify no duplicate sessions were created for the 3 auto-resolved issues
        all_sessions = self.client.get("/api/debug/sessions").json()
        project_sessions = [s for s in all_sessions if s["issue_id"] in created_ids]
        self.assertEqual(len(project_sessions), 1)
        self.assertEqual(project_sessions[0]["id"], session_id)

        # Verify persistence across a fresh TestClient instance
        fresh_client = TestClient(self.app)
        project_issues = [
            i for i in fresh_client.get(f"/api/issues?project_id={project_id}").json()
            if i["project_id"] == project_id
        ]
        self.assertEqual(len(project_issues), 4)
        for iss in project_issues:
            self.assertEqual(iss["status"], "RESOLVED")
            self.assertEqual(iss["resolved_by_session_id"], session_id)
            self.assertIsNotNone(iss["resolved_by_patch_id"])

        # Re-scanning should pass all tests and create 0 duplicate issues
        rescan = fresh_client.post(f"/api/projects/{project_id}/scan")
        self.assertEqual(rescan.status_code, 200, rescan.text)
        self.assertEqual(rescan.json()["status"], "passed")
        self.assertEqual(rescan.json()["issues_created"], 0)

    def test_partial_resolution_marks_resolved_and_keeps_failing_open(self):
        project_root = self._create_project_fixture(
            "src/billing.py",
            MULTI_BUG_SOURCE,
            "tests/test_billing.py",
            MULTI_BUG_TESTS,
        )
        reg = self.client.post("/api/projects", json={"path": str(project_root), "name": "Partial Fix Billing"})
        self.assertEqual(reg.status_code, 200, reg.text)
        project_id = reg.json()["id"]

        scan = self.client.post(f"/api/projects/{project_id}/scan")
        self.assertEqual(scan.status_code, 200, scan.text)
        created_issues = scan.json()["created_issues"]
        self.assertEqual(len(created_issues), 4)

        # Pick an issue whose test WILL pass after MULTI_BUG_PARTIAL_FIXED (e.g. test_margin_standard)
        margin_issue = next(i for i in created_issues if i["test_name"] == "test_margin_standard")
        zero_issue = next(i for i in created_issues if i["test_name"] == "test_share_cost_zero_people")

        session_id, apply_data = self._run_debug_and_apply(
            margin_issue["id"],
            MULTI_BUG_PARTIAL_FIXED,
            hypothesis_text="Fixed margin and voucher, missed zero-people check.",
        )

        self.assertEqual(apply_data["status"], "PARTIAL", f"apply_data={apply_data}")
        self.assertTrue(apply_data["partial_resolution"])

        cross = apply_data["cross_issue_resolution"]
        self.assertEqual(cross["issues_checked"], 4)
        self.assertEqual(cross["issues_resolved_count"], 3)
        self.assertEqual(cross["auto_resolved_count"], 2)
        self.assertEqual(cross["issues_remaining_count"], 1)

        # Verify 3 RESOLVED, 1 still OPEN
        issues_after = [
            i for i in self.client.get(f"/api/issues?project_id={project_id}").json()
            if i["project_id"] == project_id
        ]
        resolved = [i for i in issues_after if i["status"] == "RESOLVED"]
        still_open = [i for i in issues_after if i["status"] == "OPEN"]
        self.assertEqual(len(resolved), 3)
        self.assertEqual(len(still_open), 1)
        self.assertEqual(still_open[0]["id"], zero_issue["id"])
        self.assertIsNone(still_open[0]["resolved_by_session_id"])

    def test_unmapped_issue_and_test_error_do_not_auto_resolve(self):
        from database import SessionLocal
        from models import IssueModel
        from services.project_service import verify_and_resolve_project_issues

        project_root = self._create_project_fixture(
            "src/calc_helper.py",
            SINGLE_BUG_SOURCE,
            "tests/test_calc_helper.py",
            SINGLE_BUG_TESTS,
        )
        reg = self.client.post("/api/projects", json={"path": str(project_root), "name": "Unmapped Edge Case"})
        project_id = reg.json()["id"]
        scan = self.client.post(f"/api/projects/{project_id}/scan")
        mapped_issue_id = scan.json()["created_issues"][0]["id"]

        # Insert an unmapped OPEN issue (test_name=None, test_file=None)
        db = SessionLocal()
        try:
            unmapped = IssueModel(
                id="ISSUE-UNMAPPED-01",
                project_id=project_id,
                title="Manual unmapped issue",
                description="No test mapping",
                error_message="Unmapped error",
                stack_trace="",
                status="OPEN",
                test_file=None,
                test_name=None,
            )
            db.add(unmapped)
            db.commit()

            # 1. If test execution had an error/timeout (all_passed=False and test_results empty), nothing resolves
            err_summary = verify_and_resolve_project_issues(
                project_id=project_id,
                session_id="SESS-FAKE",
                patch_id=1,
                current_issue_id=mapped_issue_id,
                test_res={
                    "all_passed": False,
                    "execution_status": "TIMEOUT",
                    "test_results": {},
                },
                test_framework="pytest",
                db=db,
            )
            self.assertEqual(err_summary["issues_resolved_count"], 0)
            self.assertEqual(err_summary["issues_remaining_count"], 2)

            # 2. If test_calc_helper passes, mapped_issue resolves, unmapped stays OPEN
            ok_summary = verify_and_resolve_project_issues(
                project_id=project_id,
                session_id="SESS-FAKE",
                patch_id=1,
                current_issue_id=mapped_issue_id,
                test_res={
                    "all_passed": True,
                    "execution_status": "PASSED",
                    "test_results": {"tests/test_calc_helper.py::test_add_numbers": "PASSED"},
                },
                test_framework="pytest",
                db=db,
            )
            self.assertEqual(ok_summary["issues_resolved_count"], 1)
            self.assertEqual(ok_summary["issues_remaining_count"], 1)
            self.assertEqual(ok_summary["unresolved_issues"][0]["id"], "ISSUE-UNMAPPED-01")
        finally:
            db.close()

    def test_reset_restores_source_and_reopens_auto_resolved_issues(self):
        project_root = self._create_project_fixture(
            "src/billing.py",
            MULTI_BUG_SOURCE,
            "tests/test_billing.py",
            MULTI_BUG_TESTS,
        )
        reg = self.client.post("/api/projects", json={"path": str(project_root), "name": "Reset Billing"})
        project_id = reg.json()["id"]
        scan = self.client.post(f"/api/projects/{project_id}/scan")
        primary_issue_id = scan.json()["created_issues"][0]["id"]

        session_id, apply_data = self._run_debug_and_apply(primary_issue_id, MULTI_BUG_ALL_FIXED)
        self.assertEqual(apply_data["status"], "VERIFIED")
        self.assertEqual((project_root / "src/billing.py").read_text(encoding="utf-8"), MULTI_BUG_ALL_FIXED)

        reset_resp = self.client.post(f"/api/debug/sessions/{session_id}/reset")
        self.assertEqual(reset_resp.status_code, 200, reset_resp.text)

        # Original buggy source must be restored
        self.assertEqual((project_root / "src/billing.py").read_text(encoding="utf-8"), MULTI_BUG_SOURCE)

        # All 4 issues must be re-opened and unlinked
        issues_after_reset = [
            i for i in self.client.get(f"/api/issues?project_id={project_id}").json()
            if i["project_id"] == project_id
        ]
        self.assertEqual(len(issues_after_reset), 4)
        for iss in issues_after_reset:
            self.assertEqual(iss["status"], "OPEN")
            self.assertIsNone(iss["resolved_by_session_id"])
            self.assertIsNone(iss["resolved_by_patch_id"])


if __name__ == "__main__":
    unittest.main()
