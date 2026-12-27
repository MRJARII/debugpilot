"""
Tool: inspect_project
Scans any local Python project directory safely to enumerate source files,
test files, configuration/dependency files, likely entry points, and framework metadata.
"""

import os
from typing import Dict, Any, List


IGNORED_DIRS = {
    ".git", ".hg", ".svn", ".venv", "venv", "env", ".env",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    "node_modules", "dist", "build", ".tox", ".eggs",
}

CONFIG_FILENAMES = {
    "requirements.txt", "pyproject.toml", "setup.py", "setup.cfg",
    "pytest.ini", "tox.ini", "pipfile", "poetry.lock", "readme.md",
}

ENTRY_POINT_CANDIDATES = ("main.py", "app.py", "run.py", "manage.py", "wsgi.py", "asgi.py", "__main__.py")


def is_test_file(rel_path: str) -> bool:
    """Returns True if a relative file path looks like a Python test module."""
    norm = rel_path.replace("\\", "/")
    if not norm.endswith(".py"):
        return False
    basename = os.path.basename(norm).lower()
    parts = [p.lower() for p in norm.split("/")]
    return (
        basename.startswith("test_")
        or basename.endswith("_test.py")
        or "tests" in parts[:-1]
        or "test" in parts[:-1]
    )


def _detect_framework(project_path: str, config_files: List[str], source_files: List[str]) -> str:
    """Best-effort framework detection from dependency files and Python imports."""
    signals = []
    for cf in config_files:
        lower = cf.lower()
        if lower in ("requirements.txt", "pyproject.toml", "setup.py", "setup.cfg"):
            try:
                with open(os.path.join(project_path, cf), "r", encoding="utf-8", errors="ignore") as f:
                    signals.append(f.read().lower())
            except OSError:
                pass

    for sf in source_files[:20]:
        try:
            with open(os.path.join(project_path, sf), "r", encoding="utf-8", errors="ignore") as f:
                signals.append(f.read(4096).lower())
        except OSError:
            pass

    blob = "\n".join(signals)
    if "fastapi" in blob:
        return "FastAPI"
    if "django" in blob:
        return "Django"
    if "flask" in blob:
        return "Flask"
    if "starlette" in blob:
        return "Starlette"
    if source_files:
        return "Python"
    return "Unknown"


def _detect_test_framework(project_path: str, config_files: List[str], test_files: List[str]) -> str:
    """Detects whether the project uses pytest, unittest, or has no tests."""
    if not test_files:
        return "None"

    for cf in config_files:
        lower = cf.lower()
        if lower in ("pytest.ini", "conftest.py"):
            return "pytest"
        if lower in ("requirements.txt", "pyproject.toml", "setup.cfg", "tox.ini"):
            try:
                with open(os.path.join(project_path, cf), "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read().lower()
                if "pytest" in content:
                    return "pytest"
            except OSError:
                pass

    has_unittest = False
    for tf in test_files[:15]:
        try:
            with open(os.path.join(project_path, tf), "r", encoding="utf-8", errors="ignore") as f:
                content = f.read(4096)
            if "import pytest" in content or "from pytest" in content:
                return "pytest"
            if "unittest.TestCase" in content or "import unittest" in content:
                has_unittest = True
        except OSError:
            pass

    if has_unittest:
        return "unittest"
    return "pytest"


def inspect_project(project_path: str) -> Dict[str, Any]:
    """
    Scans a project directory and returns both the flat file list (backward-compatible)
    and structured project metadata (source files, test files, config files, entry points, frameworks).
    """
    abs_path = os.path.realpath(os.path.abspath(project_path))
    if not os.path.exists(abs_path) or not os.path.isdir(abs_path):
        return {"error": f"Project path '{project_path}' does not exist or is not a directory."}

    all_files: List[str] = []
    source_files: List[str] = []
    test_files: List[str] = []
    config_files: List[str] = []
    test_dirs_set = set()

    for root, dirs, files in os.walk(abs_path):
        dirs[:] = [
            d for d in sorted(dirs)
            if d not in IGNORED_DIRS and not d.startswith(".") and not d.endswith(".egg-info")
        ]
        for f in sorted(files):
            full_path = os.path.join(root, f)
            rel_path = os.path.relpath(full_path, abs_path).replace("\\", "/")
            lower_name = f.lower()

            is_py = f.endswith(".py")
            is_cfg = lower_name in CONFIG_FILENAMES or f.endswith(".ini") or f.endswith(".toml")
            is_doc_or_json = f.endswith(".json") or f.endswith(".md") or f.endswith(".txt")

            if is_py or is_cfg or is_doc_or_json:
                all_files.append(rel_path)

            if is_cfg:
                config_files.append(rel_path)

            if is_py:
                if is_test_file(rel_path):
                    test_files.append(rel_path)
                    parent_dir = os.path.dirname(rel_path)
                    if parent_dir:
                        test_dirs_set.add(parent_dir)
                else:
                    source_files.append(rel_path)

    entry_points = [
        sf for sf in source_files
        if os.path.basename(sf).lower() in ENTRY_POINT_CANDIDATES
    ]

    dependencies_file = next(
        (cf for cf in config_files if os.path.basename(cf).lower() in ("requirements.txt", "pyproject.toml", "setup.py")),
        None,
    )

    framework = _detect_framework(abs_path, config_files, source_files)
    test_framework = _detect_test_framework(abs_path, config_files, test_files)

    return {
        "project_name": os.path.basename(abs_path) or "Python Project",
        "project_path": abs_path,
        "total_files": len(all_files),
        "files": sorted(all_files),
        "source_files": sorted(source_files),
        "test_files": sorted(test_files),
        "test_directories": sorted(test_dirs_set),
        "config_files": sorted(config_files),
        "entry_points": sorted(entry_points),
        "dependencies_file": dependencies_file,
        "language": "Python" if (source_files or test_files or dependencies_file) else "Unknown",
        "framework": framework,
        "test_framework": test_framework,
    }
