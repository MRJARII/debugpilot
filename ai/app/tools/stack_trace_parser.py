"""
Tool: stack_trace_parser
Parses raw Python exception tracebacks into structured frame records,
exception types, error messages, and locates the primary culpable frame.
"""

import os
import re
from typing import List, Dict, Any, Optional


FRAME_PATTERN = re.compile(
    r'File\s+["\'](?P<file>[^"\']+)["\'],\s+line\s+(?P<line>\d+)(?:,\s+in\s+(?P<func>\S+))?',
    re.IGNORECASE
)

PYTEST_SHORT_FRAME_PATTERN = re.compile(
    r'^(?P<file>[^\s:]+\.py):(?P<line>\d+):\s+in\s+(?P<func>\S+)'
)

EXCEPTION_PATTERN = re.compile(
    r'^(?:E\s+)?(?P<type>[A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception|Warning|Interrupt)):\s*(?P<msg>.*)$'
)


def parse_stack_trace(stack_trace_str: str, project_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Parses a Python traceback string and extracts:
    - exception_type: str (e.g. TypeError, ZeroDivisionError)
    - exception_message: str (e.g. 'NoneType' object is not subscriptable)
    - frames: list of dicts with file, line, function, code
    - culpable_frame: the most relevant source frame within project code
    - culpable_file: relative/basename of the culpable file
    - culpable_line: integer line number
    - culpable_function: function name (e.g. login, divide, calculate_total)
    """
    if not stack_trace_str:
        return {
            "exception_type": "UnknownException",
            "exception_message": "No stack trace provided",
            "frames": [],
            "culpable_frame": None,
            "culpable_file": None,
            "culpable_line": None,
            "culpable_function": None,
        }

    lines = [line.rstrip() for line in stack_trace_str.strip().splitlines() if line.strip()]
    frames: List[Dict[str, Any]] = []

    current_frame: Optional[Dict[str, Any]] = None
    exception_type = "UnknownError"
    exception_message = ""

    # Parse line by line
    for line in lines:
        frame_match = FRAME_PATTERN.search(line) or PYTEST_SHORT_FRAME_PATTERN.match(line.strip())
        if frame_match:
            raw_file = frame_match.group("file").replace("\\", "/")
            raw_line = int(frame_match.group("line"))
            raw_func = frame_match.group("func") or "<module>"

            current_frame = {
                "raw_file": raw_file,
                "file_basename": os.path.basename(raw_file),
                "line": raw_line,
                "function": raw_func,
                "code": ""
            }
            frames.append(current_frame)
            continue

        # Check if line is code line for current frame
        if current_frame is not None and not current_frame["code"]:
            stripped = line.strip()
            # Ignore traceback caret underlines like ~~~~^^^^^^^^^
            if not all(c in "~^ -|" for c in stripped) and not stripped.startswith("Traceback"):
                current_frame["code"] = stripped
                continue

        # Check for exception line (usually at or near the end)
        exc_match = EXCEPTION_PATTERN.match(line.strip())
        if exc_match:
            exception_type = exc_match.group("type")
            exception_message = exc_match.group("msg").strip()

    # If exception_type not matched via regex, fallback to last non-empty line
    if exception_type == "UnknownError" and lines:
        last_line = lines[-1].strip()
        if ":" in last_line:
            parts = last_line.split(":", 1)
            exception_type = parts[0].strip()
            exception_message = parts[1].strip()
        else:
            exception_message = last_line

    # Locate the culpable frame
    culpable = _select_culpable_frame(frames, project_path)
    culpable_rel = _resolve_project_relative_file(culpable, project_path) if culpable else None

    return {
        "exception_type": exception_type,
        "exception_message": exception_message,
        "frames": frames,
        "culpable_frame": culpable,
        "culpable_file": culpable_rel,
        "culpable_line": culpable["line"] if culpable else None,
        "culpable_function": culpable["function"] if culpable else None,
    }


def _resolve_project_relative_file(frame: Dict[str, Any], project_path: Optional[str]) -> str:
    """Resolves a frame's file path to a project-relative path when project_path is available."""
    raw_file = frame["raw_file"].replace("\\", "/")
    basename = frame["file_basename"]
    if not project_path or not os.path.isdir(project_path):
        return basename

    abs_proj = os.path.realpath(os.path.abspath(project_path))
    # 1. Absolute raw_file inside project_path
    if os.path.isabs(raw_file):
        abs_raw = os.path.realpath(os.path.abspath(raw_file))
        try:
            if os.path.commonpath([abs_proj, abs_raw]) == abs_proj:
                return os.path.relpath(abs_raw, abs_proj).replace("\\", "/")
        except ValueError:
            pass

    # 2. Direct relative match inside project_path
    candidate = os.path.join(abs_proj, raw_file)
    if os.path.isfile(candidate):
        return raw_file

    # 3. Walk project_path to match suffix or basename (ignoring .venv/pycache)
    matches = []
    for root, dirs, files in os.walk(abs_proj):
        dirs[:] = [d for d in dirs if d not in {".git", ".venv", "venv", "__pycache__", ".pytest_cache"}]
        for fn in files:
            if fn == basename:
                rel = os.path.relpath(os.path.join(root, fn), abs_proj).replace("\\", "/")
                if raw_file.endswith(rel):
                    return rel
                matches.append(rel)

    return matches[0] if len(matches) == 1 else basename


def _select_culpable_frame(frames: List[Dict[str, Any]], project_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Selects the most specific culpable frame:
    1. Filter out pytest runner internals and site-packages.
    2. Prefer non-test project files over test files.
    3. Take the deepest (most recent) matching frame.
    """
    if not frames:
        return None

    # Filter out external library frames
    candidate_frames = []
    for f in frames:
        rf = f["raw_file"].lower()
        if "site-packages" in rf or "_pytest" in rf or "pluggy" in rf:
            continue
        candidate_frames.append(f)

    if not candidate_frames:
        candidate_frames = frames

    # Separate test files from implementation files
    source_frames = []
    test_frames = []
    for f in candidate_frames:
        basename = f["file_basename"].lower()
        raw = f["raw_file"].lower()
        if basename.startswith("test_") or basename.endswith("_test.py") or "/tests/" in raw or "\\tests\\" in raw:
            test_frames.append(f)
        else:
            source_frames.append(f)

    # If there are source frames, the deepest one is the source defect location
    if source_frames:
        return source_frames[-1]

    # Otherwise fallback to deepest test frame
    if test_frames:
        return test_frames[-1]

    return candidate_frames[-1]
