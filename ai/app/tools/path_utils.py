"""
Path Safety Utilities
Ensures all file tool operations remain strictly inside the project sandbox.
"""

import os
from typing import Tuple, Optional


def resolve_safe_path(project_path: str, relative_file_path: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Resolve relative_file_path inside project_path and verify containment.
    Handles symlinks (via realpath), prefix-bypass, '..' traversal, and cross-drive paths.

    Returns:
        (resolved_target_path, error_message)
    """
    if not relative_file_path or not isinstance(relative_file_path, str):
        return None, "Access denied: Invalid file path."

    abs_project = os.path.realpath(os.path.abspath(project_path))
    candidate = os.path.join(abs_project, relative_file_path)
    abs_target = os.path.realpath(os.path.abspath(candidate))

    try:
        common = os.path.commonpath([abs_project, abs_target])
    except ValueError:
        # Cross-drive path on Windows (e.g., C:\ vs D:\)
        return None, "Access denied: Path is on a different drive outside project sandbox."

    if common != abs_project:
        return None, "Access denied: Path is outside project sandbox."

    return abs_target, None
