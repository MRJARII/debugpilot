"""
Database Configuration Module
Uses SQLite with SQLAlchemy for local zero-config persistence.
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "debugpilot.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI Dependency for database session injection."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initializes database tables and applies lightweight additive column migrations."""
    Base.metadata.create_all(bind=engine)
    _ensure_column("projects", "test_framework", "VARCHAR DEFAULT 'Unknown'")
    _ensure_column("projects", "entry_point", "VARCHAR")
    _ensure_column("projects", "dependencies_file", "VARCHAR")
    _ensure_column("issues", "test_file", "VARCHAR")
    _ensure_column("issues", "test_name", "VARCHAR")
    _ensure_column("issues", "resolved_by_session_id", "VARCHAR")
    _ensure_column("issues", "resolved_by_patch_id", "VARCHAR")
    _ensure_column("debug_sessions", "resolution_summary", "TEXT")


def _ensure_column(table_name: str, column_name: str, column_def: str):
    """Safely adds missing columns to existing SQLite tables without data loss."""
    from sqlalchemy import text
    with engine.connect() as conn:
        rows = conn.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
        existing = {row[1] for row in rows}
        if column_name not in existing:
            conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_def}"))
            conn.commit()
