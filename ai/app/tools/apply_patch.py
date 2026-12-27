"""
Tool: apply_patch
Applies modified file content safely to target project with backup and rollback support.
"""

import os
from tools.path_utils import resolve_safe_path


def apply_patch(project_path: str, relative_file_path: str, new_content: str) -> dict:
    """
    Safely writes new_content to relative_file_path in project_path and returns original content for backup.
    """
    target_path, error = resolve_safe_path(project_path, relative_file_path)
    if error:
        return {"error": f"Security alert: {error}"}

    try:
        existed = os.path.exists(target_path)
        if existed:
            with open(target_path, "r", encoding="utf-8") as f:
                old_content = f.read()
        else:
            old_content = ""

        os.makedirs(os.path.dirname(target_path), exist_ok=True)
        with open(target_path, "w", encoding="utf-8") as f:
            f.write(new_content)

        return {
            "status": "success",
            "file": relative_file_path.replace("\\", "/"),
            "lines_before": len(old_content.splitlines()),
            "lines_after": len(new_content.splitlines()),
            "backup_content": old_content,
            "existed": existed,
        }
    except Exception as e:
        return {"error": f"Failed to apply patch: {str(e)}"}


def restore_backup(project_path: str, relative_file_path: str, backup_content: str, existed: bool = True) -> dict:
    """
    Restores a file to its pre-patch content (or removes it if it did not exist before).
    """
    target_path, error = resolve_safe_path(project_path, relative_file_path)
    if error:
        return {"error": f"Security alert: {error}"}

    try:
        if existed:
            with open(target_path, "w", encoding="utf-8") as f:
                f.write(backup_content)
        elif os.path.exists(target_path):
            os.remove(target_path)
        return {"status": "restored", "file": relative_file_path.replace("\\", "/")}
    except Exception as e:
        return {"error": f"Failed to restore backup: {str(e)}"}
