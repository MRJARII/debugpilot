"""
Projects API Router
Provides endpoints to list projects and get project file structure.
"""

import os
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from database import get_db
from models import ProjectModel, ProjectSchema, ProjectCreateSchema
from tools.inspect_project import inspect_project
from tools.read_file import read_file
from services.project_service import register_local_project, scan_project_for_errors

router = APIRouter(prefix="/api/projects", tags=["Projects"])


@router.get("", response_model=List[ProjectSchema])
def get_projects(db: Session = Depends(get_db)):
    """Fetch list of active projects."""
    projects = db.query(ProjectModel).order_by(ProjectModel.created_at.asc()).all()
    return projects


@router.post("", response_model=ProjectSchema)
def create_project(payload: ProjectCreateSchema, db: Session = Depends(get_db)):
    """Register a local Python project directory dynamically."""
    res = register_local_project(
        path=payload.path,
        db=db,
        name=payload.name,
        description=payload.description,
    )
    if "error" in res:
        raise HTTPException(status_code=res.get("status_code", 400), detail=res["error"])
    return res["project"]


@router.get("/{project_id}", response_model=ProjectSchema)
def get_project_by_id(project_id: str, db: Session = Depends(get_db)):
    """Fetch a single project by ID."""
    project = db.query(ProjectModel).filter(ProjectModel.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.delete("/{project_id}")
def delete_project(project_id: str, db: Session = Depends(get_db)):
    """
    Unregisters a project and its cascaded issues/sessions from SQLite.
    Never deletes files from the local filesystem.
    """
    project = db.query(ProjectModel).filter(ProjectModel.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    project_name = project.name
    db.delete(project)
    db.commit()
    return {
        "status": "success",
        "deleted_project_id": project_id,
        "message": f"Project '{project_name}' removed from DebugPilot (local files untouched).",
    }


@router.get("/{project_id}/tree")
def get_project_file_tree(project_id: str, db: Session = Depends(get_db)):
    """Returns project file tree structure and detected metadata."""
    project = db.query(ProjectModel).filter(ProjectModel.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    project_path = os.path.abspath(project.path)
    return inspect_project(project_path)


@router.get("/{project_id}/file")
def get_project_file_content(
    project_id: str,
    path: str = Query(..., description="Relative path inside registered project root"),
    db: Session = Depends(get_db),
):
    """Safely reads a source/config file inside a registered project root."""
    project = db.query(ProjectModel).filter(ProjectModel.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    res = read_file(os.path.abspath(project.path), path)
    if "error" in res:
        status_code = 403 if "Access denied" in res["error"] else 404
        raise HTTPException(status_code=status_code, detail=res["error"])
    return res


@router.post("/{project_id}/scan")
def scan_project_errors(project_id: str, db: Session = Depends(get_db)):
    """Discovers and executes project tests, creating deduplicated OPEN issues for failures."""
    res = scan_project_for_errors(project_id, db)
    if "error" in res:
        raise HTTPException(status_code=res.get("status_code", 400), detail=res["error"])
    return res
