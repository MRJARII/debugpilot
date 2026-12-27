"""
Tool: search_code
Searches for text/keyword patterns inside project files.
"""

import os


def search_code(project_path: str, keyword: str) -> dict:
    """
    Searches all Python files in project_path for keyword.
    """
    matches = []
    abs_project = os.path.abspath(project_path)

    for root, dirs, files in os.walk(abs_project):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"]
        for f in files:
            if f.endswith(".py"):
                file_path = os.path.join(root, f)
                rel_path = os.path.relpath(file_path, abs_project).replace("\\", "/")
                try:
                    with open(file_path, "r", encoding="utf-8") as file_obj:
                        for line_num, line in enumerate(file_obj, 1):
                            if keyword.lower() in line.lower():
                                matches.append({
                                    "file": rel_path,
                                    "line_number": line_num,
                                    "line_content": line.strip()
                                })
                except Exception:
                    continue

    return {
        "keyword": keyword,
        "total_matches": len(matches),
        "matches": matches
    }
