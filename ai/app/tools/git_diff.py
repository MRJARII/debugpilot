"""
Tool: git_diff
Generates a unified text diff between before and after code blocks.
"""

import difflib


def generate_diff(file_path: str, before_code: str, after_code: str) -> str:
    """
    Produces standard unified diff string for before vs after code snippets.
    """
    before_lines = before_code.splitlines(keepends=True)
    after_lines = after_code.splitlines(keepends=True)

    diff = difflib.unified_diff(
        before_lines,
        after_lines,
        fromfile=f"a/{file_path}",
        tofile=f"b/{file_path}",
        lineterm=""
    )

    return "".join(diff)
