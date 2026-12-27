"""
Project Service Module
Handles dynamic Python project registration, deep inspection,
automatic test discovery/execution, and deduplicated issue creation.
"""

import os
import uuid
from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session

from models import ProjectModel, IssueModel
from tools.inspect_project import inspect_project, is_test_file
from tools.run_tests import run_project_test_suite, parse_test_failures, parse_test_case_outcomes
from tools.stack_trace_parser import parse_stack_trace
from tools.code_analyzer import resolve_implementation_target_from_test


def register_local_project(
    path: str,
    db: Session,
    name: Optional[str] = None,
    description: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Validates, inspects, and persists an arbitrary local Python project in SQLite.
    """
    if not path or not path.strip():
        return {"error": "Project directory path is required.", "status_code": 400}

    abs_path = os.path.realpath(os.path.abspath(path.strip()))
    if not os.path.exists(abs_path) or not os.path.isdir(abs_path):
        return {
            "error": f"Directory '{path}' does not exist or is not accessible.",
            "status_code": 400,
        }

    # Prevent duplicate registration for the same canonical directory
    existing_projects = db.query(ProjectModel).all()
    for existing in existing_projects:
        if os.path.realpath(os.path.abspath(existing.path)) == abs_path:
            return {
                "error": f"Project directory '{abs_path}' is already registered as '{existing.name}' ({existing.id}).",
                "status_code": 409,
            }

    inspection = inspect_project(abs_path)
    if "error" in inspection:
        return {"error": inspection["error"], "status_code": 400}

    if not inspection["source_files"] and not inspection["test_files"] and not inspection["dependencies_file"]:
        return {
            "error": "No Python source files, tests, or Python configuration files found in the selected directory.",
            "status_code": 400,
        }

    project_id = f"PRJ-{str(uuid.uuid4())[:8].upper()}"
    proj_name = (name or "").strip() or inspection["project_name"]
    proj_desc = (description or "").strip() or (
        f"Local {inspection['framework']} repository with "
        f"{len(inspection['source_files'])} source file(s) and "
        f"{len(inspection['test_files'])} test file(s)."
    )

    entry_point = inspection["entry_points"][0] if inspection["entry_points"] else None

    new_project = ProjectModel(
        id=project_id,
        name=proj_name,
        description=proj_desc,
        language=inspection["language"],
        framework=inspection["framework"],
        test_framework=inspection["test_framework"],
        entry_point=entry_point,
        dependencies_file=inspection["dependencies_file"],
        path=abs_path,
        status="Active",
    )

    db.add(new_project)
    db.commit()
    db.refresh(new_project)

    return {
        "project": new_project,
        "inspection": inspection,
    }


def scan_project_for_errors(project_id: str, db: Session) -> Dict[str, Any]:
    """
    Discovers and executes the project's test suite, parses failures,
    and creates deduplicated OPEN issues in SQLite.
    """
    project = db.query(ProjectModel).filter(ProjectModel.id == project_id).first()
    if not project:
        return {"error": "Project not found", "status_code": 404}

    abs_path = os.path.realpath(os.path.abspath(project.path))
    inspection = inspect_project(abs_path)
    if "error" in inspection:
        return {"error": inspection["error"], "status_code": 400}

    test_files = inspection.get("test_files", [])
    test_framework = inspection.get("test_framework", "None")

    # Sync detected metadata if needed
    project.framework = inspection.get("framework", project.framework or "Unknown")
    project.test_framework = test_framework
    project.dependencies_file = inspection.get("dependencies_file")
    if inspection.get("entry_points"):
        project.entry_point = inspection["entry_points"][0]
    db.commit()

    if not test_files or test_framework == "None":
        return {
            "status": "no_tests",
            "project_id": project_id,
            "test_framework": "None",
            "total_tests": 0,
            "passed_tests": 0,
            "failed_tests": 0,
            "issues_created": 0,
            "issues_skipped_duplicates": 0,
            "created_issues": [],
            "message": (
                "No test files (test_*.py, *_test.py, or tests/) were found in this project. "
                "Automatic test-based error discovery is unavailable."
            ),
        }

    test_res = run_project_test_suite(abs_path, test_framework=test_framework, timeout=20)
    combined_output = ((test_res.get("stdout") or "") + "\n" + (test_res.get("stderr") or "")).strip()

    if test_res.get("status") == "PASSED":
        return {
            "status": "passed",
            "project_id": project_id,
            "test_framework": test_framework,
            "total_tests": test_res.get("total_tests", 0),
            "passed_tests": test_res.get("passed_tests", 0),
            "failed_tests": 0,
            "issues_created": 0,
            "issues_skipped_duplicates": 0,
            "created_issues": [],
            "message": f"All {test_res.get('passed_tests', 0)} discovered {test_framework} test(s) passed. No errors found.",
            "output": combined_output,
        }

    parsed_failures = parse_test_failures(combined_output, test_framework=test_framework)

    # Handle execution/collection error when no per-test failure blocks were parsed
    if not parsed_failures and test_res.get("execution_error"):
        parsed_failures = [{
            "test_name": test_files[0] if test_files else "test_collection",
            "test_file": test_files[0] if test_files else "",
            "error_message": test_res.get("error") or "Test execution/collection error",
            "stack_trace": combined_output[-3000:] or test_res.get("error", ""),
        }]

    existing_open_issues = (
        db.query(IssueModel)
        .filter(IssueModel.project_id == project_id, IssueModel.status == "OPEN")
        .all()
    )

    created_issues: List[IssueModel] = []
    skipped_duplicates = 0

    for failure in parsed_failures:
        test_name = failure.get("test_name") or "unknown_test"
        test_file = failure.get("test_file") or (test_files[0] if len(test_files) == 1 else "")
        error_msg = failure.get("error_message") or "Test failure"
        stack_trace = failure.get("stack_trace") or combined_output[-2500:]

        # Enrich with culpable file & function from stack trace parser
        trace_info = parse_stack_trace(stack_trace, abs_path)
        culpable_file = trace_info.get("culpable_file")
        culpable_func = trace_info.get("culpable_function")
        exc_type = trace_info.get("exception_type")

        # If traceback stopped in a test file (e.g. AssertionError), trace imported implementation file/function
        if (not culpable_file or is_test_file(culpable_file)) and inspection.get("source_files"):
            impl_file, impl_func = resolve_implementation_target_from_test(
                abs_path,
                culpable_file or test_file,
                culpable_func or test_name,
                inspection["source_files"],
            )
            if impl_file:
                culpable_file = impl_file
                if impl_func:
                    culpable_func = impl_func

        if culpable_file and culpable_func and exc_type and exc_type != "UnknownError":
            title = f"{exc_type} in {culpable_file}::{culpable_func}() ({test_name})"
        else:
            title = f"Failing test {test_name}: {error_msg[:90]}"

        description = (
            f"Discovered automatically via {test_framework} scan in '{project.name}'. "
            f"Failing test: {test_name}"
            + (f" ({test_file})" if test_file else "")
            + (f". Culpable target: {culpable_file}" if culpable_file else "")
            + (f" -> {culpable_func}()." if culpable_func else ".")
        )

        # Deduplicate active OPEN issues for the same failing test or error
        is_dup = any(
            (ex.test_name and ex.test_name == test_name)
            or (ex.title == title)
            or (ex.error_message == error_msg and ex.test_file == test_file)
            for ex in existing_open_issues
        )
        if is_dup:
            skipped_duplicates += 1
            continue

        new_issue = IssueModel(
            id=f"ISSUE-{str(uuid.uuid4())[:8].upper()}",
            project_id=project_id,
            title=title[:200],
            description=description,
            error_message=error_msg,
            stack_trace=stack_trace,
            test_file=test_file or None,
            test_name=test_name,
            status="OPEN",
        )
        db.add(new_issue)
        existing_open_issues.append(new_issue)
        created_issues.append(new_issue)

    db.commit()
    for iss in created_issues:
        db.refresh(iss)

    return {
        "status": "failures_found" if (created_issues or skipped_duplicates) else test_res.get("status", "ERROR").lower(),
        "project_id": project_id,
        "test_framework": test_framework,
        "total_tests": test_res.get("total_tests", 0),
        "passed_tests": test_res.get("passed_tests", 0),
        "failed_tests": test_res.get("failed_tests", 0),
        "issues_created": len(created_issues),
        "issues_skipped_duplicates": skipped_duplicates,
        "created_issues": [
            {
                "id": i.id,
                "title": i.title,
                "error_message": i.error_message,
                "test_file": i.test_file,
                "test_name": i.test_name,
            }
            for i in created_issues
        ],
        "message": (
            f"Scan complete ({test_framework}): {len(created_issues)} new issue(s) created"
            + (f", {skipped_duplicates} duplicate active issue(s) skipped." if skipped_duplicates else ".")
        ),
        "output": combined_output,
    }


def verify_and_resolve_project_issues(
    project_id: str,
    session_id: str,
    patch_id: str,
    current_issue_id: str,
    test_res: Dict[str, Any],
    test_framework: str,
    db: Session,
) -> Dict[str, Any]:
    """
    Matches every existing OPEN issue in the project against actual post-patch
    per-test execution results and marks confirmed passing issues as RESOLVED.
    Never resolves an issue if its test failed, errored, or has no verifiable outcome.
    """
    open_issues = (
        db.query(IssueModel)
        .filter(IssueModel.project_id == project_id, IssueModel.status == "OPEN")
        .all()
    )

    if test_res.get("execution_error"):
        return {
            "issues_checked": len(open_issues),
            "issues_resolved_count": 0,
            "auto_resolved_count": 0,
            "issues_remaining_count": len(open_issues),
            "partial_resolution": False,
            "resolved_issues": [],
            "unresolved_issues": [
                {"id": i.id, "title": i.title, "test_name": i.test_name, "reason": "Test execution error"}
                for i in open_issues
            ],
        }

    combined_output = ((test_res.get("stdout") or "") + "\n" + (test_res.get("stderr") or "")).strip()
    test_results = test_res.get("test_results")
    if not test_results:
        test_results = parse_test_case_outcomes(combined_output, test_framework=test_framework)

    resolved_issues: List[Dict[str, Any]] = []
    unresolved_issues: List[Dict[str, Any]] = []

    for iss in open_issues:
        outcome = None
        if iss.test_file and iss.test_name:
            norm_node = f"{iss.test_file.replace(chr(92), '/')}::{iss.test_name}"
            outcome = test_results.get(norm_node)
        if outcome is None and iss.test_name:
            outcome = test_results.get(iss.test_name)

        # Fallback for file-level / collection-level issues (e.g. test_name == test_file or 'test_collection')
        if outcome is None and iss.test_file:
            norm_file = iss.test_file.replace(chr(92), "/")
            if not iss.test_name or iss.test_name.replace(chr(92), "/") == norm_file or iss.test_name == "test_collection" or iss.test_name.endswith(".py"):
                file_outcomes = [
                    v for k, v in test_results.items()
                    if "::" in k and k.startswith(f"{norm_file}::")
                ]
                if file_outcomes and all(v == "PASSED" for v in file_outcomes):
                    outcome = "PASSED"
                elif any(v in ("FAILED", "ERROR") for v in file_outcomes):
                    outcome = "FAILED"

        # Fallback for seeded demo issues or collection issues on the current verified session
        if outcome is None and iss.id == current_issue_id and (not iss.test_name or iss.test_name == "test_collection" or iss.test_name.endswith(".py")):
            if test_res.get("status") == "PASSED" and test_res.get("failed_tests", 0) == 0 and test_res.get("total_tests", 0) > 0:
                outcome = "PASSED"

        if outcome == "PASSED":
            iss.status = "RESOLVED"
            iss.resolved_by_session_id = session_id
            iss.resolved_by_patch_id = patch_id
            resolved_issues.append({
                "id": iss.id,
                "title": iss.title,
                "test_name": iss.test_name,
                "test_file": iss.test_file,
                "auto_resolved": iss.id != current_issue_id,
            })
        else:
            reason = (
                f"Test {outcome.lower()}" if outcome in ("FAILED", "ERROR", "SKIPPED")
                else "Test result unavailable or unmapped"
            )
            unresolved_issues.append({
                "id": iss.id,
                "title": iss.title,
                "test_name": iss.test_name,
                "test_file": iss.test_file,
                "reason": reason,
            })

    return {
        "issues_checked": len(open_issues),
        "issues_resolved_count": len(resolved_issues),
        "auto_resolved_count": sum(1 for r in resolved_issues if r["auto_resolved"]),
        "issues_remaining_count": len(unresolved_issues),
        "partial_resolution": len(resolved_issues) > 0 and len(unresolved_issues) > 0,
        "resolved_issues": resolved_issues,
        "unresolved_issues": unresolved_issues,
    }
