"""
Data Models and Pydantic Schemas
Defines database entities and API payload schemas.
"""

from datetime import datetime
from typing import List, Optional
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Float, Boolean
from sqlalchemy.orm import relationship
from pydantic import BaseModel
from database import Base


# ==========================================
# SQLAlchemy Database Entities
# ==========================================

class ProjectModel(Base):
    __tablename__ = "projects"

    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    language = Column(String, default="Python")
    framework = Column(String, default="Unknown")
    test_framework = Column(String, default="Unknown")
    entry_point = Column(String, nullable=True)
    dependencies_file = Column(String, nullable=True)
    path = Column(String, nullable=False)
    status = Column(String, default="Active")
    created_at = Column(DateTime, default=datetime.utcnow)

    issues = relationship("IssueModel", back_populates="project", cascade="all, delete-orphan")


class IssueModel(Base):
    __tablename__ = "issues"

    id = Column(String, primary_key=True, index=True)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    error_message = Column(Text, nullable=False)
    stack_trace = Column(Text, nullable=False)
    test_file = Column(String, nullable=True)
    test_name = Column(String, nullable=True)
    resolved_by_session_id = Column(String, nullable=True)
    resolved_by_patch_id = Column(String, nullable=True)
    status = Column(String, default="OPEN")
    created_at = Column(DateTime, default=datetime.utcnow)

    project = relationship("ProjectModel", back_populates="issues")
    sessions = relationship("DebugSessionModel", back_populates="issue", cascade="all, delete-orphan")


class DebugSessionModel(Base):
    __tablename__ = "debug_sessions"

    id = Column(String, primary_key=True, index=True)
    issue_id = Column(String, ForeignKey("issues.id"), nullable=False)
    status = Column(String, default="IDLE")  # IDLE, INVESTIGATING, PATCH_GENERATED, APPLIED, VERIFIED, PARTIAL, FAILED
    ai_provider = Column(String, default="Demo / Local")
    resolution_summary = Column(Text, nullable=True)  # JSON summary of cross-issue verification
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    issue = relationship("IssueModel", back_populates="sessions")
    steps = relationship("AgentStepModel", back_populates="session", cascade="all, delete-orphan")
    hypotheses = relationship("HypothesisModel", back_populates="session", cascade="all, delete-orphan")
    patches = relationship("PatchModel", back_populates="session", cascade="all, delete-orphan")
    test_runs = relationship("TestRunModel", back_populates="session", cascade="all, delete-orphan")
    attempts = relationship("DebugAttemptModel", back_populates="session", cascade="all, delete-orphan", order_by="DebugAttemptModel.attempt_number.asc()")


class AgentStepModel(Base):
    __tablename__ = "agent_steps"

    id = Column(String, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("debug_sessions.id"), nullable=False)
    step_number = Column(Integer, nullable=False)
    title = Column(String, nullable=False)
    summary = Column(Text, nullable=False)
    detail = Column(Text, nullable=True)
    tool_name = Column(String, nullable=True)
    status = Column(String, default="completed")  # running, completed, failed
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("DebugSessionModel", back_populates="steps")


class HypothesisModel(Base):
    __tablename__ = "hypotheses"

    id = Column(String, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("debug_sessions.id"), nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    confidence = Column(Float, default=0.85)
    status = Column(String, default="Supported")
    evidence = Column(Text, nullable=False)
    affected_file = Column(String, nullable=True)
    affected_function = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("DebugSessionModel", back_populates="hypotheses")


class PatchModel(Base):
    __tablename__ = "patches"

    id = Column(String, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("debug_sessions.id"), nullable=False)
    affected_file = Column(String, nullable=False)
    affected_function = Column(String, nullable=False)
    before_code = Column(Text, nullable=False)
    after_code = Column(Text, nullable=False)
    diff_text = Column(Text, nullable=False)
    status = Column(String, default="GENERATED")  # GENERATED, APPLIED, VERIFIED
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("DebugSessionModel", back_populates="patches")


class TestRunModel(Base):
    __tablename__ = "test_runs"

    id = Column(String, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("debug_sessions.id"), nullable=False)
    run_type = Column(String, nullable=False)  # BEFORE_FIX, AFTER_FIX
    total_tests = Column(Integer, default=0)
    passed_tests = Column(Integer, default=0)
    failed_tests = Column(Integer, default=0)
    status = Column(String, nullable=False)  # PASSED, FAILED
    stdout = Column(Text, nullable=True)
    stderr = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("DebugSessionModel", back_populates="test_runs")


class DebugAttemptModel(Base):
    __tablename__ = "debug_attempts"

    id = Column(String, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("debug_sessions.id"), nullable=False)
    attempt_number = Column(Integer, nullable=False)
    hypothesis_title = Column(String, nullable=True)
    hypothesis_description = Column(Text, nullable=True)
    diagnosis_of_previous = Column(Text, nullable=True)
    affected_file = Column(String, nullable=True)
    affected_function = Column(String, nullable=True)
    diff_text = Column(Text, nullable=True)
    after_code = Column(Text, nullable=True)
    patch_validation_passed = Column(Boolean, default=True)
    patch_validation_error = Column(Text, nullable=True)
    test_status = Column(String, nullable=True)  # PASSED, FAILED, ERROR, TIMEOUT, NOT_RUN
    passed_tests = Column(Integer, default=0)
    failed_tests = Column(Integer, default=0)
    total_tests = Column(Integer, default=0)
    failure_output = Column(Text, nullable=True)
    status = Column(String, default="IN_PROGRESS")  # SUCCESS, FAILED_RETRYING, FAILED_FINAL, VALIDATION_FAILED, API_FAILED
    model_used = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("DebugSessionModel", back_populates="attempts")


# ==========================================
# Pydantic Schemas for API Requests/Responses
# ==========================================

class ProjectCreateSchema(BaseModel):
    path: str
    name: Optional[str] = None
    description: Optional[str] = None


class ProjectSchema(BaseModel):
    id: str
    name: str
    description: Optional[str]
    language: str
    framework: str
    test_framework: Optional[str] = "Unknown"
    entry_point: Optional[str] = None
    dependencies_file: Optional[str] = None
    path: str
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class IssueCreateSchema(BaseModel):
    project_id: str
    title: str
    description: str
    error_message: str
    stack_trace: str
    test_file: Optional[str] = None
    test_name: Optional[str] = None


class IssueSchema(BaseModel):
    id: str
    project_id: str
    title: str
    description: str
    error_message: str
    stack_trace: str
    test_file: Optional[str] = None
    test_name: Optional[str] = None
    resolved_by_session_id: Optional[str] = None
    resolved_by_patch_id: Optional[str] = None
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class AgentStepSchema(BaseModel):
    id: str
    session_id: str
    step_number: int
    title: str
    summary: str
    detail: Optional[str]
    tool_name: Optional[str]
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class HypothesisSchema(BaseModel):
    id: str
    session_id: str
    title: str
    description: str
    confidence: float
    status: str
    evidence: str
    affected_file: Optional[str]
    affected_function: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class PatchSchema(BaseModel):
    id: str
    session_id: str
    affected_file: str
    affected_function: str
    before_code: str
    after_code: str
    diff_text: str
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class TestRunSchema(BaseModel):
    id: str
    session_id: str
    run_type: str
    total_tests: int
    passed_tests: int
    failed_tests: int
    status: str
    stdout: Optional[str]
    stderr: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class DebugAttemptSchema(BaseModel):
    id: str
    session_id: str
    attempt_number: int
    hypothesis_title: Optional[str] = None
    hypothesis_description: Optional[str] = None
    diagnosis_of_previous: Optional[str] = None
    affected_file: Optional[str] = None
    affected_function: Optional[str] = None
    diff_text: Optional[str] = None
    after_code: Optional[str] = None
    patch_validation_passed: bool = True
    patch_validation_error: Optional[str] = None
    test_status: Optional[str] = None
    passed_tests: int = 0
    failed_tests: int = 0
    total_tests: int = 0
    failure_output: Optional[str] = None
    status: str
    model_used: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class DebugSessionSchema(BaseModel):
    id: str
    issue_id: str
    status: str
    ai_provider: str
    resolution_summary: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    issue: Optional[IssueSchema] = None
    steps: List[AgentStepSchema] = []
    hypotheses: List[HypothesisSchema] = []
    patches: List[PatchSchema] = []
    test_runs: List[TestRunSchema] = []
    attempts: List[DebugAttemptSchema] = []

    class Config:
        from_attributes = True
