"""
Debug Sessions API Router
Manages autonomous debugging sessions, agent steps, patches, and test verification.
"""

import os
import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session
from database import get_db
from models import (
    DebugSessionModel, DebugSessionSchema, AgentStepModel, AgentStepSchema,
    HypothesisModel, HypothesisSchema, PatchModel, PatchSchema,
    TestRunModel, TestRunSchema, DebugAttemptModel, DebugAttemptSchema,
    IssueModel, ProjectModel
)
from services.agent_service import (
    run_agent_workflow, execute_patch_and_verify,
    PROJECT_METADATA, _locate_test_target
)
from services.gemini_service import get_ai_provider_name
from services.patch_service import reset_project_file
from tools.apply_patch import apply_patch
from tools.run_tests import run_project_test_suite

router = APIRouter(prefix="/api/debug", tags=["Debug Sessions"])


@router.post("/sessions", response_model=DebugSessionSchema)
def create_debug_session(payload: dict = Body(...), db: Session = Depends(get_db)):
    """Create a new debugging session for an issue."""
    issue_id = payload.get("issue_id")
    issue = db.query(IssueModel).filter(IssueModel.id == issue_id).first()
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found")

    session_id = f"SESS-{str(uuid.uuid4())[:8].upper()}"
    ai_provider = get_ai_provider_name()

    new_session = DebugSessionModel(
        id=session_id,
        issue_id=issue_id,
        status="IDLE",
        ai_provider=ai_provider
    )

    db.add(new_session)
    db.commit()
    db.refresh(new_session)
    return new_session


@router.get("/sessions", response_model=List[DebugSessionSchema])
def list_debug_sessions(db: Session = Depends(get_db)):
    """List all debug sessions."""
    sessions = db.query(DebugSessionModel).order_by(DebugSessionModel.created_at.desc()).all()
    return sessions


@router.get("/sessions/{session_id}", response_model=DebugSessionSchema)
def get_debug_session(session_id: str, db: Session = Depends(get_db)):
    """Get complete debug session details."""
    db.expire_all()
    session = db.query(DebugSessionModel).filter(DebugSessionModel.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Debug session not found")
    return session


@router.post("/sessions/{session_id}/start")
def start_debugging_session(session_id: str, auto_verify: bool = False, db: Session = Depends(get_db)):
    """Triggers autonomous agent investigation workflow."""
    result = run_agent_workflow(session_id, db, auto_verify=auto_verify)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.get("/sessions/{session_id}/steps", response_model=List[AgentStepSchema])
def get_session_steps(session_id: str, db: Session = Depends(get_db)):
    """Get investigation steps for a session."""
    steps = db.query(AgentStepModel).filter(AgentStepModel.session_id == session_id).order_by(AgentStepModel.step_number.asc()).all()
    return steps


@router.get("/sessions/{session_id}/hypotheses", response_model=List[HypothesisSchema])
def get_session_hypotheses(session_id: str, db: Session = Depends(get_db)):
    """Get root cause hypotheses for a session."""
    hypotheses = db.query(HypothesisModel).filter(HypothesisModel.session_id == session_id).all()
    return hypotheses


@router.get("/sessions/{session_id}/patches", response_model=List[PatchSchema])
def get_session_patches(session_id: str, db: Session = Depends(get_db)):
    """Get generated code patches for a session."""
    patches = db.query(PatchModel).filter(PatchModel.session_id == session_id).all()
    return patches


@router.get("/sessions/{session_id}/tests", response_model=List[TestRunSchema])
def get_session_test_runs(session_id: str, db: Session = Depends(get_db)):
    """Get test execution runs for a session."""
    test_runs = db.query(TestRunModel).filter(TestRunModel.session_id == session_id).all()
    return test_runs


@router.get("/sessions/{session_id}/attempts", response_model=List[DebugAttemptSchema])
def get_session_attempts(session_id: str, db: Session = Depends(get_db)):
    """Get chronological debugging attempts for a session."""
    attempts = db.query(DebugAttemptModel).filter(
        DebugAttemptModel.session_id == session_id
    ).order_by(DebugAttemptModel.attempt_number.asc()).all()
    return attempts


@router.post("/sessions/{session_id}/apply-patch")
def apply_session_patch(session_id: str, db: Session = Depends(get_db)):
    """Applies code patch to demo project and runs test verification."""
    result = execute_patch_and_verify(session_id, db)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.post("/sessions/{session_id}/run-tests")
def run_session_tests(session_id: str, db: Session = Depends(get_db)):
    """Executes project pytest suite manually."""
    session = db.query(DebugSessionModel).filter(DebugSessionModel.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Debug session not found")

    issue = db.query(IssueModel).filter(IssueModel.id == session.issue_id).first()
    project = db.query(ProjectModel).filter(ProjectModel.id == issue.project_id).first()

    project_path = os.path.abspath(project.path)
    is_demo = project.id in PROJECT_METADATA
    meta = PROJECT_METADATA.get(project.id)
    test_framework, test_file = _locate_test_target(project, issue, project_path, is_demo, meta)
    test_res = run_project_test_suite(project_path, test_framework=test_framework, test_file=test_file)

    run_type = "AFTER_FIX" if session.status in ["APPLIED", "VERIFIED"] else "BEFORE_FIX"
    new_run = TestRunModel(
        id=str(uuid.uuid4()),
        session_id=session_id,
        run_type=run_type,
        total_tests=test_res["total_tests"],
        passed_tests=test_res["passed_tests"],
        failed_tests=test_res["failed_tests"],
        status=test_res["status"],
        stdout=test_res.get("stdout", ""),
        stderr=test_res.get("stderr", "")
    )
    db.add(new_run)
    db.commit()

    return test_res


@router.post("/sessions/{session_id}/reset")
def reset_session_and_demo(session_id: str, db: Session = Depends(get_db)):
    """Resets session state and restores demo source file to original buggy version."""
    session = db.query(DebugSessionModel).filter(DebugSessionModel.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Debug session not found")

    issue = db.query(IssueModel).filter(IssueModel.id == session.issue_id).first()
    project = db.query(ProjectModel).filter(ProjectModel.id == issue.project_id).first()

    # Reset file: demo projects use canonical buggy baseline; custom projects restore captured patch baseline
    abs_proj_path = os.path.abspath(project.path)
    if project.id in PROJECT_METADATA:
        reset_project_file(project.id, abs_proj_path)
    else:
        patches = db.query(PatchModel).filter(PatchModel.session_id == session_id).all()
        for p in patches:
            if p.affected_file and p.before_code is not None:
                apply_patch(abs_proj_path, p.affected_file, p.before_code)

    # Reset DB objects for this session
    db.query(AgentStepModel).filter(AgentStepModel.session_id == session_id).delete(synchronize_session='fetch')
    db.query(HypothesisModel).filter(HypothesisModel.session_id == session_id).delete(synchronize_session='fetch')
    db.query(PatchModel).filter(PatchModel.session_id == session_id).delete(synchronize_session='fetch')
    db.query(TestRunModel).filter(TestRunModel.session_id == session_id).delete(synchronize_session='fetch')
    db.query(DebugAttemptModel).filter(DebugAttemptModel.session_id == session_id).delete(synchronize_session='fetch')

    session.status = "IDLE"
    session.resolution_summary = None
    issue.status = "OPEN"
    issue.resolved_by_session_id = None
    issue.resolved_by_patch_id = None

    # Re-open any additional project issues that were auto-resolved by this session
    auto_resolved = db.query(IssueModel).filter(IssueModel.resolved_by_session_id == session_id).all()
    for extra_iss in auto_resolved:
        extra_iss.status = "OPEN"
        extra_iss.resolved_by_session_id = None
        extra_iss.resolved_by_patch_id = None

    db.commit()
    db.expire_all()

    return {"status": "success", "message": "Demo project and session state reset to original buggy version."}
