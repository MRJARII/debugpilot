"""
Issues API Router
Provides endpoints to create and list software bug issues.
"""

import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models import IssueModel, IssueSchema, IssueCreateSchema, ProjectModel

router = APIRouter(prefix="/api/issues", tags=["Issues"])


@router.get("", response_model=List[IssueSchema])
def get_issues(db: Session = Depends(get_db)):
    """Fetch all reported issues."""
    return db.query(IssueModel).order_by(IssueModel.created_at.desc()).all()


@router.get("/{issue_id}", response_model=IssueSchema)
def get_issue_by_id(issue_id: str, db: Session = Depends(get_db)):
    """Fetch single issue by ID."""
    issue = db.query(IssueModel).filter(IssueModel.id == issue_id).first()
    if not issue:
        raise HTTPException(status_code=404, detail="Issue not found")
    return issue


@router.post("", response_model=IssueSchema)
def create_issue(payload: IssueCreateSchema, db: Session = Depends(get_db)):
    """Create a new issue."""
    project = db.query(ProjectModel).filter(ProjectModel.id == payload.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    new_issue = IssueModel(
        id=f"ISSUE-{str(uuid.uuid4())[:8].upper()}",
        project_id=payload.project_id,
        title=payload.title,
        description=payload.description,
        error_message=payload.error_message,
        stack_trace=payload.stack_trace,
        status="OPEN"
    )

    db.add(new_issue)
    db.commit()
    db.refresh(new_issue)
    return new_issue
