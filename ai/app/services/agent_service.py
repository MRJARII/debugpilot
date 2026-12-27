"""
Agent Service Module
Orchestrates the autonomous multi-attempt AI debugging and self-correction engine.
Features immutable baseline source preservation, AST patch validation, iterative LLM self-correction,
safe attempt isolation, persistent chronological attempt history, accurate test failure categorization,
and automatic clean rollback upon failure.
"""

import os
import json
import uuid
import logging
from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session
from models import (
    DebugSessionModel, AgentStepModel, HypothesisModel,
    PatchModel, TestRunModel, DebugAttemptModel, IssueModel, ProjectModel
)
from tools.inspect_project import inspect_project, is_test_file
from tools.read_file import read_file
from tools.run_tests import run_tests, run_project_test_suite
from tools.apply_patch import apply_patch, restore_backup
from tools.git_diff import generate_diff
from tools.stack_trace_parser import parse_stack_trace
from tools.code_analyzer import analyze_source_code, resolve_implementation_target_from_test
from tools.patch_validator import validate_patch
from services.patch_service import generate_patch_for_project
from services.project_service import verify_and_resolve_project_issues
from services.gemini_service import (
    is_gemini_configured, get_ai_provider_name,
    generate_root_cause_hypothesis, generate_code_patch,
    generate_self_correction_patch
)

logger = logging.getLogger("debugpilot.agent")

PROJECT_METADATA = {
    "PRJ-DEMO-02": {
        "test_file": "tests/test_calc.py",
        "source_file": "calculator.py",
        "affected_func": "divide()",
        "hyp_title": "Missing Zero Division Guard Check",
        "hyp_desc": "divide(a, b) performs 'a / b' without checking if divisor b == 0, causing ZeroDivisionError.",
        "hyp_ev": "• calculator.py line 10 divides directly by b.\n• test_divide_by_zero fails with ZeroDivisionError: division by zero.",
    },
    "PRJ-DEMO-03": {
        "test_file": "tests/test_cart.py",
        "source_file": "cart_service.py",
        "affected_func": "calculate_total()",
        "hyp_title": "Missing None Validation on Item Price",
        "hyp_desc": "calculate_total(items) attempts 'total += price' when item price is None, raising TypeError.",
        "hyp_ev": "• cart_service.py line 12 adds price without null check.\n• test_cart_with_missing_price fails with TypeError: unsupported operand type(s) for +=.",
    },
    "PRJ-DEMO-01": {
        "test_file": "tests/test_auth.py",
        "source_file": "auth_service.py",
        "affected_func": "login()",
        "hyp_title": "Missing Null Check on User Repository Lookup",
        "hyp_desc": "find_user_by_email() returns None when requested email is not found. login() accesses user['email'] without null check.",
        "hyp_ev": "• user_repository.py returns None for unknown users.\n• auth_service.py line 21 attempts user['email'].\n• Failing test confirms crash with TypeError: 'NoneType' object is not subscriptable.",
    },
}


def _locate_test_target(project: ProjectModel, issue: IssueModel, project_path: str, is_demo: bool, meta: Optional[dict]) -> tuple[str, Optional[str]]:
    """
    Determines (test_framework, test_file) dynamically for any project.
    Returns (framework, test_file_or_None_for_full_suite).
    """
    inspection = inspect_project(project_path)
    test_framework = (
        project.test_framework
        if project.test_framework in ("pytest", "unittest")
        else inspection.get("test_framework", "pytest")
    )
    if test_framework == "None":
        test_framework = "pytest"

    if issue.test_file and os.path.exists(os.path.join(project_path, issue.test_file)):
        return test_framework, issue.test_file

    if is_demo and meta and os.path.exists(os.path.join(project_path, meta["test_file"])):
        return test_framework, meta["test_file"]

    test_files = inspection.get("test_files", [])
    if len(test_files) == 1:
        return test_framework, test_files[0]
    return test_framework, None


def _resolve_culpable_file(parsed_trace: dict, project_structure: dict, project_path: str, issue: IssueModel, is_demo: bool, meta: Optional[dict]) -> Optional[str]:
    """Resolves culpable source file dynamically from stack trace or project files."""
    candidate = parsed_trace.get("culpable_file")
    if candidate and os.path.isfile(os.path.join(project_path, candidate)):
        return candidate

    source_files = project_structure.get("source_files", [])
    if candidate:
        for sf in source_files:
            if sf == candidate or sf.endswith("/" + candidate) or os.path.basename(sf) == os.path.basename(candidate):
                return sf

    # Check if any source file is mentioned in stack trace or error message
    haystack = f"{issue.stack_trace or ''}\n{issue.error_message or ''}\n{issue.description or ''}"
    for sf in source_files:
        if sf in haystack or os.path.basename(sf) in haystack:
            return sf

    if is_demo and meta:
        return meta["source_file"]

    if len(source_files) == 1:
        return source_files[0]
    return None


def run_agent_workflow(session_id: str, db: Session, auto_verify: bool = True) -> dict:
    """
    Executes the agent investigation workflow.
    Steps 1-6: Analyzes stack trace, AST code analysis, runs baseline pytest,
    formulates root-cause hypothesis, generates candidate patch, and validates with AST.
    If auto_verify=True, immediately proceeds into autonomous multi-attempt verification.
    """
    session = db.query(DebugSessionModel).filter(DebugSessionModel.id == session_id).first()
    if not session:
        return {"error": "Debug session not found"}

    if session.status != "IDLE":
        return {
            "error": (
                f"Session '{session_id}' cannot be started because its current status is "
                f"'{session.status}'. Reset the session first to run again."
            )
        }

    has_existing = (
        db.query(AgentStepModel).filter(AgentStepModel.session_id == session_id).first() is not None
        or db.query(PatchModel).filter(PatchModel.session_id == session_id).first() is not None
        or db.query(DebugAttemptModel).filter(DebugAttemptModel.session_id == session_id).first() is not None
    )
    if has_existing:
        return {
            "error": f"Session '{session_id}' already has recorded debugging artifacts. Reset the session first."
        }

    issue = db.query(IssueModel).filter(IssueModel.id == session.issue_id).first()
    if not issue:
        return {"error": "Associated issue not found"}

    project = db.query(ProjectModel).filter(ProjectModel.id == issue.project_id).first()
    if not project:
        return {"error": "Associated project not found"}

    project_path = os.path.abspath(project.path)
    is_demo_project = project.id in PROJECT_METADATA
    meta = PROJECT_METADATA.get(project.id)

    ai_provider = get_ai_provider_name()
    session.ai_provider = ai_provider
    session.status = "INVESTIGATING"
    db.commit()

    try:
        project_structure = inspect_project(project_path)
        if "error" in project_structure:
            raise RuntimeError(project_structure["error"])

        # STEP 1: Parse Stack Trace
        parsed_trace = parse_stack_trace(issue.stack_trace, project_path)
        culpable_file = _resolve_culpable_file(
            parsed_trace, project_structure, project_path, issue, is_demo_project, meta
        )
        culpable_line = parsed_trace.get("culpable_line")
        culpable_func = parsed_trace.get("culpable_function") or (meta["affected_func"] if meta else None)

        # If traceback stopped in a test file (e.g. AssertionError), trace the imported implementation target
        if (not culpable_file or is_test_file(culpable_file)) and project_structure.get("source_files"):
            impl_file, impl_func = resolve_implementation_target_from_test(
                project_path,
                culpable_file or issue.test_file or "",
                culpable_func or issue.test_name,
                project_structure["source_files"],
            )
            if impl_file:
                culpable_file = impl_file
                culpable_line = None
                if impl_func:
                    culpable_func = impl_func

        if not culpable_file:
            raise RuntimeError(
                "Could not identify a target Python source file from the stack trace or project files."
            )

        exc_type = parsed_trace.get("exception_type") or "Exception"
        exc_msg = parsed_trace.get("exception_message") or issue.error_message

        step1_detail = (
            f"Parsed {len(parsed_trace.get('frames', []))} stack frames.\n"
            f"Exception: {exc_type}: {exc_msg}\n"
            f"Culpable File: {culpable_file}"
        )
        if culpable_line:
            step1_detail += f" (Line {culpable_line})"
        if culpable_func:
            step1_detail += f" in function {culpable_func}()"

        db.add(AgentStepModel(
            id=str(uuid.uuid4()),
            session_id=session_id,
            step_number=1,
            title="Parse Stack Trace",
            summary=f"Identified {exc_type} at {culpable_file}:{culpable_line or '?'}",
            detail=step1_detail,
            tool_name="stack_trace_parser",
            status="completed"
        ))
        db.commit()

        # STEP 2: Inspect Project Layout (already scanned via project_structure)

        db.add(AgentStepModel(
            id=str(uuid.uuid4()),
            session_id=session_id,
            step_number=2,
            title="Inspect Project Layout",
            summary=f"Discovered {project_structure.get('total_files', 0)} project files",
            detail=f"Files found: {', '.join(project_structure.get('files', []))}",
            tool_name="inspect_project",
            status="completed"
        ))
        db.commit()

        # STEP 3: AST Source Code Analysis & Capture Clean Baseline
        code_analysis = analyze_source_code(project_path, culpable_file, culpable_line)
        if "error" in code_analysis:
            file_res = read_file(project_path, culpable_file)
            if "error" in file_res:
                raise RuntimeError(file_res["error"])
            source_content = file_res.get("content", "")
            context_snippet = source_content[:500]
            enclosing_func = culpable_func
        else:
            source_content = code_analysis.get("full_source", "")
            context_snippet = code_analysis.get("context_snippet", "")
            enclosing_func = code_analysis.get("enclosing_function") or culpable_func

        clean_baseline_code = source_content

        step3_summary = f"Analyzed {culpable_file} ({len(source_content.splitlines())} lines)"
        step3_detail = (
            f"Enclosing function: {enclosing_func or 'module scope'}\n"
            f"Context around target line:\n{context_snippet}\n\n"
            f"Clean source baseline captured ({len(clean_baseline_code)} bytes)."
        )

        db.add(AgentStepModel(
            id=str(uuid.uuid4()),
            session_id=session_id,
            step_number=3,
            title="Analyze Source Code",
            summary=step3_summary,
            detail=step3_detail,
            tool_name="code_analyzer",
            status="completed"
        ))
        db.commit()

        # STEP 4: Run Baseline Test Suite
        test_framework, test_file = _locate_test_target(project, issue, project_path, is_demo_project, meta)
        before_test_res = run_project_test_suite(project_path, test_framework=test_framework, test_file=test_file)
        db.add(TestRunModel(
            id=str(uuid.uuid4()),
            session_id=session_id,
            run_type="BEFORE_FIX",
            total_tests=before_test_res["total_tests"],
            passed_tests=before_test_res["passed_tests"],
            failed_tests=before_test_res["failed_tests"],
            status=before_test_res["status"],
            stdout=before_test_res.get("stdout", ""),
            stderr=before_test_res.get("stderr", "")
        ))

        if before_test_res.get("execution_error"):
            db.add(AgentStepModel(
                id=str(uuid.uuid4()),
                session_id=session_id,
                step_number=4,
                title="Execute Baseline Test Suite",
                summary=before_test_res.get("error", "Baseline test execution error"),
                detail=before_test_res.get("stderr") or before_test_res.get("stdout", ""),
                tool_name="run_tests",
                status="failed"
            ))
            session.status = "FAILED"
            db.commit()
            return {"error": before_test_res.get("error", "Baseline test execution failed.")}

        failing_output = before_test_res.get("stdout", "") or before_test_res.get("stderr", "")
        db.add(AgentStepModel(
            id=str(uuid.uuid4()),
            session_id=session_id,
            step_number=4,
            title="Execute Baseline Test Suite",
            summary=f"Tests Executed: {before_test_res['passed_tests']} passed, {before_test_res['failed_tests']} failed",
            detail=f"Reproduced failure in {test_file}:\n{failing_output[:400]}",
            tool_name="run_tests",
            status="completed"
        ))
        db.commit()

        # STEP 5: Formulate Root Cause Hypothesis
        current_hyp_title = meta["hyp_title"] if meta else f"{exc_type} in {culpable_file}"
        current_hyp_desc = meta["hyp_desc"] if meta else f"{exc_msg} raised in {culpable_file}" + (f" ({enclosing_func})" if enclosing_func else "")
        current_hyp_ev = meta["hyp_ev"] if meta else f"• Failing test output:\n{failing_output[:600]}"
        current_confidence = 0.92
        ai_model_used = None

        if is_gemini_configured():
            llm_hyp = generate_root_cause_hypothesis(
                error_message=exc_msg,
                stack_trace=issue.stack_trace,
                source_file=culpable_file,
                source_code=clean_baseline_code,
                context_snippet=context_snippet,
                failing_test_output=failing_output,
                affected_function=enclosing_func
            )
            if llm_hyp.get("success"):
                current_hyp_title = llm_hyp.get("title", current_hyp_title)
                current_hyp_desc = llm_hyp.get("description", current_hyp_desc)
                current_confidence = float(llm_hyp.get("confidence", 0.92))
                current_hyp_ev = llm_hyp.get("evidence", current_hyp_ev)
                ai_model_used = llm_hyp.get("model_used")

        db.add(HypothesisModel(
            id=str(uuid.uuid4()),
            session_id=session_id,
            title=current_hyp_title,
            description=current_hyp_desc,
            confidence=current_confidence,
            status="Supported",
            evidence=current_hyp_ev,
            affected_file=culpable_file,
            affected_function=enclosing_func
        ))

        hyp_summary = (
            f"AI Hypothesis via {ai_model_used}: {current_hyp_title} ({int(current_confidence * 100)}% confidence)"
            if ai_model_used
            else f"Hypothesis formulated: {current_hyp_title} ({int(current_confidence * 100)}% confidence)"
        )
        db.add(AgentStepModel(
            id=str(uuid.uuid4()),
            session_id=session_id,
            step_number=5,
            title="Formulate Root-Cause Hypothesis",
            summary=hyp_summary,
            detail=f"{current_hyp_desc}\n\nEvidence:\n{current_hyp_ev}",
            tool_name="hypothesis_generator" if not ai_model_used else f"gemini_{ai_model_used}",
            status="completed"
        ))
        db.commit()

        # STEP 6: Synthesize Code Patch & AST Validation
        patch_after_code = None
        patch_strategy = "Defensive validation guard check"
        patch_source = "Deterministic Demo Engine"

        if is_gemini_configured():
            llm_patch = generate_code_patch(
                source_file=culpable_file,
                original_code=clean_baseline_code,
                hypothesis={"title": current_hyp_title, "description": current_hyp_desc},
                error_message=exc_msg,
                failing_test_output=failing_output,
                affected_function=enclosing_func
            )
            if llm_patch.get("success") and llm_patch.get("after_code"):
                patch_after_code = llm_patch["after_code"]
                patch_strategy = llm_patch.get("fix_strategy", patch_strategy)
                patch_source = f"Gemini ({llm_patch.get('model_used')})"

        if not patch_after_code:
            if not is_demo_project:
                raise RuntimeError(
                    "Live Gemini API is required to synthesize patches for custom projects, "
                    "and Gemini is either unconfigured or failed to return a valid patch."
                )
            fallback_patch = generate_patch_for_project(project.id)
            patch_after_code = fallback_patch["after_code"]
            patch_source = "Deterministic Demo Engine"

        diff_text = generate_diff(culpable_file, clean_baseline_code, patch_after_code)

        val_final = validate_patch(patch_after_code, expected_function=enclosing_func)
        val_summary = (
            "Passed AST syntax and security checks."
            if val_final["valid"]
            else f"AST Validator flagged: {val_final['error_message']} (Self-correction loop will recover)."
        )

        patch = PatchModel(
            id=str(uuid.uuid4()),
            session_id=session_id,
            affected_file=culpable_file,
            affected_function=enclosing_func or "unknown",
            before_code=clean_baseline_code,
            after_code=patch_after_code,
            diff_text=diff_text,
            status="GENERATED"
        )
        db.add(patch)
        session.status = "PATCH_GENERATED"

        db.add(AgentStepModel(
            id=str(uuid.uuid4()),
            session_id=session_id,
            step_number=6,
            title="Generate & Validate Code Patch",
            summary=f"Synthesized patch for {culpable_file} via {patch_source}",
            detail=f"Strategy: {patch_strategy}\nValidation: {val_summary}\n\nDiff:\n{diff_text[:350]}",
            tool_name="patch_generator",
            status="completed"
        ))
        db.commit()

        if auto_verify:
            # Immediately enter autonomous multi-attempt verification
            return execute_patch_and_verify(session_id, db)

        return {
            "status": "success",
            "session_id": session_id,
            "current_status": session.status,
            "patch_id": patch.id,
            "ai_mode": patch_source
        }

    except Exception as exc:
        db.rollback()
        try:
            sess = db.query(DebugSessionModel).filter(DebugSessionModel.id == session_id).first()
            if sess:
                sess.status = "FAILED"
            db.add(AgentStepModel(
                id=str(uuid.uuid4()),
                session_id=session_id,
                step_number=99,
                title="Investigation Failed",
                summary=f"Agent workflow aborted: {str(exc)}",
                detail=str(exc),
                tool_name="agent_service",
                status="failed"
            ))
            db.commit()
        except Exception:
            db.rollback()
        return {"error": f"Agent workflow failed: {str(exc)}"}


def execute_patch_and_verify(session_id: str, db: Session) -> dict:
    """
    Applies generated patch to target file, runs test verification,
    and if verification fails, activates the multi-attempt self-correction engine
    (up to MAX_DEBUG_ATTEMPTS) before rolling back cleanly.
    """
    session = db.query(DebugSessionModel).filter(DebugSessionModel.id == session_id).first()
    if not session:
        return {"error": "Debug session not found"}

    if session.status in ["VERIFIED", "PARTIAL", "APPLIED"]:
        return {"error": f"Session '{session_id}' is already in state '{session.status}'. Reset the session first to run again."}

    patch = db.query(PatchModel).filter(PatchModel.session_id == session_id).first()
    if not patch:
        return {"error": "No generated patch found for this session"}

    if patch.status not in ["GENERATED"]:
        return {"error": f"Patch '{patch.id}' is already in state '{patch.status}'."}

    issue = db.query(IssueModel).filter(IssueModel.id == session.issue_id).first()
    project = db.query(ProjectModel).filter(ProjectModel.id == issue.project_id).first()
    project_path = os.path.abspath(project.path)

    is_demo_project = project.id in PROJECT_METADATA
    meta = PROJECT_METADATA.get(project.id)
    test_framework, test_file = _locate_test_target(project, issue, project_path, is_demo_project, meta)

    culpable_file = patch.affected_file
    enclosing_func = None if patch.affected_function in (None, "", "unknown", "<module>") else patch.affected_function
    clean_baseline_code = patch.before_code

    max_attempts = int(os.environ.get("MAX_DEBUG_ATTEMPTS", "3"))

    previous_failure_info: Optional[Dict[str, Any]] = None
    after_test_res: Dict[str, Any] = {
        "passed_tests": 0,
        "failed_tests": 0,
        "skipped_tests": 0,
        "total_tests": 0,
    }
    is_verified = False
    step_counter = db.query(AgentStepModel).filter(AgentStepModel.session_id == session_id).count() + 1

    candidate_code = patch.after_code
    candidate_diff = patch.diff_text
    patch_source = session.ai_provider or "AI Agent"
    current_hyp_title = "Patch Verification"
    current_hyp_desc = "Applying and verifying candidate patch."

    hyp_rec = db.query(HypothesisModel).filter(HypothesisModel.session_id == session_id).order_by(HypothesisModel.created_at.desc()).first()
    if hyp_rec:
        current_hyp_title = hyp_rec.title
        current_hyp_desc = hyp_rec.description

    for attempt_num in range(1, max_attempts + 1):
        # Ensure clean baseline before each attempt
        apply_patch(project_path, culpable_file, clean_baseline_code)

        diagnosis_text = None

        if attempt_num > 1:
            # Self-correction synthesis
            patch_after_code = None
            if is_gemini_configured() and previous_failure_info:
                corr_res = generate_self_correction_patch(
                    source_file=culpable_file,
                    original_code=clean_baseline_code,
                    attempt_number=attempt_num,
                    previous_hypothesis={"title": current_hyp_title, "description": current_hyp_desc},
                    failed_patch_code=previous_failure_info.get("failed_code", ""),
                    failed_diff=previous_failure_info.get("failed_diff", ""),
                    failure_type=previous_failure_info.get("failure_type", "TEST_FAILED"),
                    failure_output=previous_failure_info.get("failure_output", ""),
                    error_message=issue.error_message,
                    affected_function=enclosing_func
                )
                if corr_res.get("success"):
                    diagnosis_text = corr_res.get("diagnosis_of_previous_failure")
                    current_hyp_title = corr_res.get("revised_hypothesis_title", current_hyp_title)
                    current_hyp_desc = corr_res.get("revised_hypothesis_description", current_hyp_desc)
                    patch_after_code = corr_res.get("after_code")
                    patch_source = f"Gemini ({corr_res.get('model_used')})"

            if not patch_after_code:
                if not is_demo_project:
                    diagnosis_text = f"Attempt #{attempt_num - 1} failed verification and Gemini self-correction did not return a revised patch."
                    db.add(AgentStepModel(
                        id=str(uuid.uuid4()),
                        session_id=session_id,
                        step_number=step_counter,
                        title=f"Attempt #{attempt_num}: Self-Correction Unavailable",
                        summary="Gemini self-correction failed to produce a revised patch for custom project.",
                        detail=diagnosis_text,
                        tool_name="self_correction_agent",
                        status="failed"
                    ))
                    step_counter += 1
                    db.commit()
                    break
                fallback_patch = generate_patch_for_project(project.id)
                patch_after_code = fallback_patch["after_code"]
                diagnosis_text = f"Attempt #{attempt_num - 1} failed verification. Regenerated patch against clean baseline."
                patch_source = "Deterministic Demo Engine (Self-Correction)"

            candidate_code = patch_after_code
            candidate_diff = generate_diff(culpable_file, clean_baseline_code, candidate_code)

            db.add(AgentStepModel(
                id=str(uuid.uuid4()),
                session_id=session_id,
                step_number=step_counter,
                title=f"Attempt #{attempt_num}: Self-Correction & Diagnosis",
                summary=f"Diagnosed prior failure and synthesized revised strategy via {patch_source}",
                detail=f"Diagnosis:\n{diagnosis_text}\n\nRevised Hypothesis:\n{current_hyp_desc}",
                tool_name="self_correction_agent",
                status="completed"
            ))
            step_counter += 1
            db.commit()

        # AST Validation check
        val_res = validate_patch(
            candidate_code or "",
            original_code=clean_baseline_code,
            expected_function=enclosing_func
        )

        if not val_res["valid"]:
            # Record AST validation failure as an attempt
            val_err = val_res["error_message"]
            db.add(DebugAttemptModel(
                id=str(uuid.uuid4()),
                session_id=session_id,
                attempt_number=attempt_num,
                hypothesis_title=current_hyp_title,
                hypothesis_description=current_hyp_desc,
                diagnosis_of_previous=diagnosis_text,
                affected_file=culpable_file,
                affected_function=enclosing_func,
                diff_text=candidate_diff,
                after_code=candidate_code or "",
                patch_validation_passed=False,
                patch_validation_error=val_err,
                test_status="NOT_RUN",
                passed_tests=0,
                failed_tests=0,
                total_tests=0,
                failure_output=f"AST Validation Error: {val_err}",
                status="VALIDATION_FAILED",
                model_used=patch_source
            ))

            db.add(AgentStepModel(
                id=str(uuid.uuid4()),
                session_id=session_id,
                step_number=step_counter,
                title=f"Attempt #{attempt_num}: AST Validation Rejected Patch",
                summary=f"AST Validator blocked invalid patch: {val_err}",
                detail=f"Validation Check: FAILED ({val_res.get('error_type')})\nError: {val_err}",
                tool_name="patch_validator",
                status="failed"
            ))
            step_counter += 1
            db.commit()

            previous_failure_info = {
                "failed_code": candidate_code or "",
                "failed_diff": candidate_diff,
                "failure_type": "VALIDATION_FAILED",
                "failure_output": f"Validation Error: {val_err}",
                "diagnosis": f"Attempt #{attempt_num} contained syntax/integrity errors: {val_err}"
            }

            if attempt_num < max_attempts:
                continue
            else:
                break

        # Apply patch to disk
        apply_res = apply_patch(project_path, culpable_file, candidate_code)
        if "error" in apply_res:
            apply_patch(project_path, culpable_file, clean_baseline_code)
            db.add(DebugAttemptModel(
                id=str(uuid.uuid4()),
                session_id=session_id,
                attempt_number=attempt_num,
                hypothesis_title=current_hyp_title,
                hypothesis_description=current_hyp_desc,
                diagnosis_of_previous=diagnosis_text,
                affected_file=culpable_file,
                affected_function=enclosing_func,
                diff_text=candidate_diff,
                after_code=candidate_code,
                patch_validation_passed=True,
                test_status="ERROR",
                failure_output=apply_res["error"],
                status="APPLICATION_FAILED",
                model_used=patch_source
            ))
            db.commit()
            if attempt_num < max_attempts:
                continue
            else:
                break

        patch.after_code = candidate_code
        patch.diff_text = candidate_diff
        patch.status = "APPLIED"
        session.status = "APPLIED"

        db.add(AgentStepModel(
            id=str(uuid.uuid4()),
            session_id=session_id,
            step_number=step_counter,
            title="Apply Generated Patch to Disk",
            summary=f"Applied candidate patch #{attempt_num} safely with automatic backup mechanism",
            detail=f"Target File: {culpable_file}\nPatch Status: Successfully written with pristine baseline backup.",
            tool_name="apply_patch",
            status="completed"
        ))
        step_counter += 1
        db.commit()

        # Run targeted test files for all open issues in custom projects (fast on large repos while preserving cross-issue verification)
        verify_test_file = test_file if is_demo_project else None
        verify_test_files = None
        if not is_demo_project and test_framework == "pytest":
            open_test_files = sorted({
                i.test_file for i in db.query(IssueModel).filter(
                    IssueModel.project_id == project.id,
                    IssueModel.status == "OPEN",
                    IssueModel.test_file.isnot(None),
                ).all() if i.test_file
            })
            if test_file and test_file not in open_test_files:
                open_test_files.append(test_file)
            if open_test_files:
                verify_test_files = open_test_files

        after_test_res = run_project_test_suite(
            project_path,
            test_framework=test_framework,
            test_file=verify_test_file,
            test_files=verify_test_files,
        )
        db.add(TestRunModel(
            id=str(uuid.uuid4()),
            session_id=session_id,
            run_type=f"ATTEMPT_{attempt_num}",
            total_tests=after_test_res["total_tests"],
            passed_tests=after_test_res["passed_tests"],
            failed_tests=after_test_res["failed_tests"],
            status=after_test_res["status"],
            stdout=after_test_res.get("stdout", ""),
            stderr=after_test_res.get("stderr", "")
        ))

        is_verified = (
            after_test_res["status"] == "PASSED"
            and not after_test_res.get("execution_error")
            and after_test_res["failed_tests"] == 0
            and after_test_res["total_tests"] > 0
        )

        # Check if the current session's specific test passed even if other unrelated tests failed
        t_results = after_test_res.get("test_results") or {}
        curr_node = f"{issue.test_file.replace(chr(92), '/')}::{issue.test_name}" if (issue.test_file and issue.test_name) else None
        curr_outcome = (t_results.get(curr_node) if curr_node else None) or (t_results.get(issue.test_name) if issue.test_name else None)
        is_partial_final = (
            not is_verified
            and attempt_num == max_attempts
            and not after_test_res.get("execution_error")
            and curr_outcome == "PASSED"
            and after_test_res["passed_tests"] > 0
        )

        if is_verified or is_partial_final:
            patch.status = "VERIFIED"
            cross_summary = verify_and_resolve_project_issues(
                project_id=project.id,
                session_id=session_id,
                patch_id=patch.id,
                current_issue_id=issue.id,
                test_res=after_test_res,
                test_framework=test_framework,
                db=db,
            )
            session.resolution_summary = json.dumps(cross_summary)
            is_partial = bool(is_partial_final or cross_summary.get("partial_resolution"))
            session.status = "PARTIAL" if is_partial else "VERIFIED"

            db.add(DebugAttemptModel(
                id=str(uuid.uuid4()),
                session_id=session_id,
                attempt_number=attempt_num,
                hypothesis_title=current_hyp_title,
                hypothesis_description=current_hyp_desc,
                diagnosis_of_previous=diagnosis_text,
                affected_file=culpable_file,
                affected_function=enclosing_func,
                diff_text=candidate_diff,
                after_code=candidate_code,
                patch_validation_passed=True,
                test_status=after_test_res["status"],
                passed_tests=after_test_res["passed_tests"],
                failed_tests=after_test_res["failed_tests"],
                total_tests=after_test_res["total_tests"],
                failure_output=None if is_verified else (after_test_res.get("stdout") or "")[-1000:],
                status="PARTIAL" if is_partial else "SUCCESS",
                model_used=patch_source
            ))

            step_summary = (
                f"Resolved {cross_summary['issues_resolved_count']}/{cross_summary['issues_checked']} issue(s) "
                f"on Attempt #{attempt_num} ({after_test_res['passed_tests']}/{after_test_res['total_tests']} tests passed)."
            )
            db.add(AgentStepModel(
                id=str(uuid.uuid4()),
                session_id=session_id,
                step_number=step_counter,
                title="Verify Patch & Cross-Issue Resolution",
                summary=step_summary,
                detail=(
                    f"Checked {cross_summary['issues_checked']} open issue(s): "
                    f"{cross_summary['issues_resolved_count']} resolved, "
                    f"{cross_summary['issues_remaining_count']} remaining open."
                ),
                tool_name="run_tests",
                status="completed"
            ))
            db.commit()
            return {
                "status": session.status,
                "current_status": session.status,
                "is_verified": not is_partial,
                "partial_resolution": is_partial,
                "attempts_executed": attempt_num,
                "rolled_back": False,
                "passed_tests": after_test_res["passed_tests"],
                "failed_tests": after_test_res["failed_tests"],
                "skipped_tests": after_test_res.get("skipped_tests", 0),
                "total_tests": after_test_res["total_tests"],
                "cross_issue_resolution": cross_summary,
            }

        else:
            # Revert to clean baseline immediately
            apply_patch(project_path, culpable_file, clean_baseline_code)

            failure_reason = after_test_res.get("error") or f"{after_test_res['failed_tests']} test(s) failed"
            failure_output_full = (
                after_test_res.get("stderr") or after_test_res.get("stdout") or failure_reason
            )

            attempt_status = "FAILED_RETRYING" if attempt_num < max_attempts else "FAILED_FINAL"

            db.add(DebugAttemptModel(
                id=str(uuid.uuid4()),
                session_id=session_id,
                attempt_number=attempt_num,
                hypothesis_title=current_hyp_title,
                hypothesis_description=current_hyp_desc,
                diagnosis_of_previous=diagnosis_text,
                affected_file=culpable_file,
                affected_function=enclosing_func,
                diff_text=candidate_diff,
                after_code=candidate_code,
                patch_validation_passed=True,
                test_status=after_test_res["status"],
                passed_tests=after_test_res["passed_tests"],
                failed_tests=after_test_res["failed_tests"],
                total_tests=after_test_res["total_tests"],
                failure_output=failure_output_full,
                status=attempt_status,
                model_used=patch_source
            ))

            db.add(AgentStepModel(
                id=str(uuid.uuid4()),
                session_id=session_id,
                step_number=step_counter,
                title=f"Attempt #{attempt_num}: Verification FAILED ({after_test_res['status']})",
                summary=f"Attempt #{attempt_num} failed verification: {failure_reason}. Restored clean baseline.",
                detail=f"Pytest Output:\n{failure_output_full[:500]}",
                tool_name="run_tests",
                status="failed"
            ))
            step_counter += 1
            db.commit()

            previous_failure_info = {
                "failed_code": candidate_code,
                "failed_diff": candidate_diff,
                "failure_type": "TEST_FAILED" if not after_test_res.get("execution_error") else "EXECUTION_ERROR",
                "failure_output": failure_output_full,
                "diagnosis": f"Attempt #{attempt_num} failed verification: {failure_reason}"
            }

    # All attempts exhausted
    apply_patch(project_path, culpable_file, clean_baseline_code)
    session.status = "FAILED"
    patch.status = "ROLLED_BACK"
    if issue.status == "RESOLVED":
        issue.status = "OPEN"

    db.add(AgentStepModel(
        id=str(uuid.uuid4()),
        session_id=session_id,
        step_number=step_counter,
        title="Debugging Session Finalized",
        summary=f"All {max_attempts} attempts failed verification. Clean baseline restored.",
        detail=f"Original source file {culpable_file} restored to pristine clean state.",
        tool_name="agent_service",
        status="failed"
    ))
    db.commit()

    return {
        "status": session.status,
        "current_status": session.status,
        "is_verified": False,
        "attempts_executed": max_attempts,
        "rolled_back": True,
        "reason": f"All {max_attempts} attempts failed verification.",
        "passed_tests": after_test_res["passed_tests"],
        "failed_tests": after_test_res["failed_tests"],
        "skipped_tests": after_test_res.get("skipped_tests", 0),
        "total_tests": after_test_res["total_tests"],
    }
