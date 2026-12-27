"""
Isolated Test Database Helper
Provides a temporary SQLite database and FastAPI dependency override
so automated tests never read or modify the live ai/debugpilot.db.
"""

import os
import shutil
import tempfile
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import database
import main


class IsolatedTestDB:
    """Manages an isolated temporary SQLite database for a test class or test method."""

    def __init__(self, seed_demo: bool = True):
        self.seed_demo = seed_demo
        self.tmpdir = tempfile.mkdtemp(prefix="dp_test_db_")
        self.db_path = os.path.join(self.tmpdir, "test_debugpilot.db")
        self.engine = create_engine(
            f"sqlite:///{self.db_path}",
            connect_args={"check_same_thread": False},
        )
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)

        self._orig_db_engine = database.engine
        self._orig_db_session = database.SessionLocal
        self._orig_main_session = main.SessionLocal
        self._orig_overrides = dict(main.app.dependency_overrides)

    def start(self):
        database.engine = self.engine
        database.SessionLocal = self.SessionLocal
        main.SessionLocal = self.SessionLocal

        def override_get_db():
            db = self.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        main.app.dependency_overrides[database.get_db] = override_get_db
        database.Base.metadata.create_all(bind=self.engine)

        main.startup_event()
        if self.seed_demo:
            main.seed_demo_projects()

        return self

    def stop(self):
        main.app.dependency_overrides = self._orig_overrides
        database.engine = self._orig_db_engine
        database.SessionLocal = self._orig_db_session
        main.SessionLocal = self._orig_main_session
        self.engine.dispose()
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
