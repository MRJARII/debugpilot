"""
Tool: read_file
Reads file contents within the allowed project sandbox.
"""

import os
from tools.path_utils import resolve_safe_path


def read_file(project_path: str, relative_file_path: str) -> dict:
    """
    Safely reads file content from relative_file_path inside project_path.
    """
    target_path, error = resolve_safe_path(project_path, relative_file_path)
    if error:
        return {"error": error}

    if not os.path.exists(target_path) or not os.path.isfile(target_path):
        return {"error": f"File '{relative_file_path}' not found."}

    try:
        with open(target_path, "r", encoding="utf-8") as f:
            content = f.read()
        return {
            "file": relative_file_path.replace("\\", "/"),
            "content": content,
            "lines": len(content.splitlines())
        }
    except Exception as e:
        return {"error": f"Failed to read file: {str(e)}"}
