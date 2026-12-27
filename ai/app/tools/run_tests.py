"""
Tool: run_tests
Executes test suite in the project directory using subprocess with accurate result parsing.
"""

import os
import sys
import subprocess
import re
from typing import Optional, List, Dict, Any
from tools.path_utils import resolve_safe_path


def _sanitized_env() -> Dict[str, str]:
    """Returns a copy of os.environ with sensitive credentials stripped for test subprocesses."""
    sensitive_tokens = ("KEY", "SECRET", "TOKEN", "PASSWORD")
    return {
        k: v for k, v in os.environ.items()
        if not any(tok in k.upper() for tok in sensitive_tokens)
    }


def _parse_pytest_counts(output: str) -> dict:
    """Parse passed, failed, skipped, and error counts from pytest summary output."""
    passed = 0
    failed = 0
    skipped = 0
    errors = 0

    pass_match = re.search(r"(\d+)\s+passed", output)
    fail_match = re.search(r"(\d+)\s+failed", output)
    skip_match = re.search(r"(\d+)\s+skipped", output)
    err_match = re.search(r"(\d+)\s+errors?", output)

    if pass_match:
        passed = int(pass_match.group(1))
    if fail_match:
        failed = int(fail_match.group(1))
    if skip_match:
        skipped = int(skip_match.group(1))
    if err_match:
        errors = int(err_match.group(1))

    total = passed + failed + skipped + errors
    if total == 0:
        # Fallback to per-line verbose markers if summary line was absent
        passed = len(re.findall(r"\bPASSED\b", output))
        failed = len(re.findall(r"\bFAILED\b", output))
        skipped = len(re.findall(r"\bSKIPPED\b", output))
        errors = len(re.findall(r"\bERROR\b", output))
        total = passed + failed + skipped + errors

    return {
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "errors": errors,
        "total": total,
    }


def run_tests(project_path: str, test_file: str = "tests/test_auth.py", timeout: int = 60) -> dict:
    """
    Executes pytest on the target project with timeout protection.
    Distinguishes normal test failures (FAILED) from collection/execution errors (ERROR).
    """
    abs_project = os.path.realpath(os.path.abspath(project_path))
    if not os.path.exists(abs_project):
        return {
            "status": "ERROR",
            "execution_error": True,
            "error": f"Project directory '{project_path}' does not exist.",
            "return_code": -1,
            "total_tests": 0,
            "passed_tests": 0,
            "failed_tests": 0,
            "skipped_tests": 0,
            "error_count": 0,
            "stdout": "",
            "stderr": f"Project directory '{project_path}' does not exist.",
        }

    safe_test_path, path_err = resolve_safe_path(abs_project, test_file)
    if path_err:
        return {
            "status": "ERROR",
            "execution_error": True,
            "error": path_err,
            "return_code": -1,
            "total_tests": 0,
            "passed_tests": 0,
            "failed_tests": 0,
            "skipped_tests": 0,
            "error_count": 0,
            "stdout": "",
            "stderr": path_err,
        }

    cmd = [sys.executable, "-m", "pytest", test_file, "-v"]

    try:
        process = subprocess.run(
            cmd,
            cwd=abs_project,
            env=_sanitized_env(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout
        )

        stdout = process.stdout or ""
        stderr = process.stderr or ""
        output = stdout + "\n" + stderr

        counts = _parse_pytest_counts(output)
        rc = process.returncode

        # Pytest exit codes:
        # 0 = all tests passed
        # 1 = tests collected and ran, some failed
        # 2 = interrupted / collection error
        # 3 = internal error
        # 4 = pytest command line usage error
        # 5 = no tests collected
        if rc == 0 and counts["failed"] == 0 and counts["errors"] == 0 and counts["total"] > 0:
            status = "PASSED"
            execution_error = False
            error_msg = None
        elif rc == 1 and counts["errors"] == 0:
            status = "FAILED"
            execution_error = False
            error_msg = None
        else:
            status = "ERROR"
            execution_error = True
            if rc == 5 or counts["total"] == 0:
                error_msg = f"No tests collected or collection failed (pytest exit code {rc})."
            else:
                error_msg = f"Pytest execution/collection error (exit code {rc})."

        result = {
            "status": status,
            "execution_error": execution_error,
            "return_code": rc,
            "total_tests": counts["total"],
            "passed_tests": counts["passed"],
            "failed_tests": counts["failed"],
            "skipped_tests": counts["skipped"],
            "error_count": counts["errors"],
            "stdout": stdout,
            "stderr": stderr,
            "test_results": parse_test_case_outcomes(output, "pytest"),
        }
        if error_msg:
            result["error"] = error_msg
        return result

    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return {
            "status": "ERROR",
            "execution_error": True,
            "error": "Test execution timed out after 15 seconds.",
            "return_code": -1,
            "total_tests": 0,
            "passed_tests": 0,
            "failed_tests": 0,
            "skipped_tests": 0,
            "error_count": 0,
            "stdout": stdout,
            "stderr": stderr or "TimeoutExpired after 15s",
        }
    except Exception as e:
        return {
            "status": "ERROR",
            "execution_error": True,
            "error": f"Failed to run tests: {str(e)}",
            "return_code": -1,
            "total_tests": 0,
            "passed_tests": 0,
            "failed_tests": 0,
            "skipped_tests": 0,
            "error_count": 0,
            "stdout": "",
            "stderr": str(e),
        }


def _parse_unittest_counts(output: str) -> dict:
    """Parse test counts from Python unittest runner output."""
    ran_match = re.search(r"Ran\s+(\d+)\s+tests?", output)
    total = int(ran_match.group(1)) if ran_match else 0
    failed = 0
    errors = 0
    skipped = 0

    fail_match = re.search(r"failures=(\d+)", output)
    err_match = re.search(r"errors=(\d+)", output)
    skip_match = re.search(r"skipped=(\d+)", output)
    if fail_match:
        failed = int(fail_match.group(1))
    if err_match:
        errors = int(err_match.group(1))
    if skip_match:
        skipped = int(skip_match.group(1))

    passed = max(0, total - failed - errors - skipped)
    return {
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "errors": errors,
        "total": total,
    }


def run_project_test_suite(
    project_path: str,
    test_framework: str = "pytest",
    test_file: Optional[str] = None,
    test_files: Optional[List[str]] = None,
    timeout: int = 120,
) -> Dict[str, Any]:
    """
    Executes either pytest or unittest across the project root (or a specific test_file)
    with a sanitized environment and timeout protection.
    """
    if test_framework == "unittest":
        abs_project = os.path.realpath(os.path.abspath(project_path))
        if not os.path.exists(abs_project):
            return {
                "status": "ERROR",
                "execution_error": True,
                "error": f"Project directory '{project_path}' does not exist.",
                "return_code": -1,
                "total_tests": 0,
                "passed_tests": 0,
                "failed_tests": 0,
                "skipped_tests": 0,
                "error_count": 0,
                "stdout": "",
                "stderr": f"Project directory '{project_path}' does not exist.",
            }

        cmd = [sys.executable, "-m", "unittest", "discover", "-v"]
        if test_file:
            safe_test_path, path_err = resolve_safe_path(abs_project, test_file)
            if path_err:
                return {
                    "status": "ERROR",
                    "execution_error": True,
                    "error": path_err,
                    "return_code": -1,
                    "total_tests": 0,
                    "passed_tests": 0,
                    "failed_tests": 0,
                    "skipped_tests": 0,
                    "error_count": 0,
                    "stdout": "",
                    "stderr": path_err,
                }
            cmd = [sys.executable, "-m", "unittest", test_file, "-v"]

        try:
            proc = subprocess.run(
                cmd,
                cwd=abs_project,
                env=_sanitized_env(),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            stdout = proc.stdout or ""
            stderr = proc.stderr or ""
            output = stdout + "\n" + stderr
            counts = _parse_unittest_counts(output)
            rc = proc.returncode

            if rc == 0 and counts["total"] > 0:
                status = "PASSED"
                execution_error = False
                error_msg = None
            elif counts["failed"] > 0 or counts["errors"] > 0:
                status = "FAILED"
                execution_error = False
                error_msg = None
            else:
                status = "ERROR"
                execution_error = True
                error_msg = "No unittest tests discovered or runner error."

            res = {
                "status": status,
                "execution_error": execution_error,
                "return_code": rc,
                "total_tests": counts["total"],
                "passed_tests": counts["passed"],
                "failed_tests": counts["failed"] + counts["errors"],
                "skipped_tests": counts["skipped"],
                "error_count": counts["errors"],
                "stdout": output,
                "stderr": stderr,
                "test_results": parse_test_case_outcomes(output, "unittest"),
            }
            if error_msg:
                res["error"] = error_msg
            return res
        except subprocess.TimeoutExpired:
            return {
                "status": "ERROR",
                "execution_error": True,
                "error": f"Test execution timed out after {timeout} seconds.",
                "return_code": -1,
                "total_tests": 0,
                "passed_tests": 0,
                "failed_tests": 0,
                "skipped_tests": 0,
                "error_count": 0,
                "stdout": "",
                "stderr": f"TimeoutExpired after {timeout}s",
            }
        except Exception as exc:
            return {
                "status": "ERROR",
                "execution_error": True,
                "error": f"Failed to run unittest: {str(exc)}",
                "return_code": -1,
                "total_tests": 0,
                "passed_tests": 0,
                "failed_tests": 0,
                "skipped_tests": 0,
                "error_count": 0,
                "stdout": "",
                "stderr": str(exc),
            }

    # Pytest mode
    if test_file and not test_files:
        return run_tests(project_path, test_file, timeout=timeout)

    abs_project = os.path.realpath(os.path.abspath(project_path))
    if not os.path.exists(abs_project):
        return {
            "status": "ERROR",
            "execution_error": True,
            "error": f"Project directory '{project_path}' does not exist.",
            "return_code": -1,
            "total_tests": 0,
            "passed_tests": 0,
            "failed_tests": 0,
            "skipped_tests": 0,
            "error_count": 0,
            "stdout": "",
            "stderr": f"Project directory '{project_path}' does not exist.",
        }

    validated_files: List[str] = []
    if test_files:
        for tf in test_files:
            _, path_err = resolve_safe_path(abs_project, tf)
            if path_err:
                return {
                    "status": "ERROR",
                    "execution_error": True,
                    "error": path_err,
                    "return_code": -1,
                    "total_tests": 0,
                    "passed_tests": 0,
                    "failed_tests": 0,
                    "skipped_tests": 0,
                    "error_count": 0,
                    "stdout": "",
                    "stderr": path_err,
                }
            validated_files.append(tf)

    cmd = [sys.executable, "-m", "pytest", *validated_files, "-v", "--tb=short"]
    try:
        process = subprocess.run(
            cmd,
            cwd=abs_project,
            env=_sanitized_env(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        stdout = process.stdout or ""
        stderr = process.stderr or ""
        output = stdout + "\n" + stderr
        counts = _parse_pytest_counts(output)
        rc = process.returncode

        if rc == 0 and counts["failed"] == 0 and counts["errors"] == 0 and counts["total"] > 0:
            status = "PASSED"
            execution_error = False
            error_msg = None
        elif rc == 1 and counts["errors"] == 0:
            status = "FAILED"
            execution_error = False
            error_msg = None
        else:
            status = "ERROR"
            execution_error = True
            if rc == 5 or counts["total"] == 0:
                error_msg = f"No tests collected or collection failed (pytest exit code {rc})."
            else:
                error_msg = f"Pytest execution/collection error (exit code {rc})."

        res = {
            "status": status,
            "execution_error": execution_error,
            "return_code": rc,
            "total_tests": counts["total"],
            "passed_tests": counts["passed"],
            "failed_tests": counts["failed"],
            "skipped_tests": counts["skipped"],
            "error_count": counts["errors"],
            "stdout": stdout,
            "stderr": stderr,
            "test_results": parse_test_case_outcomes(output, "pytest"),
        }
        if error_msg:
            res["error"] = error_msg
        return res
    except subprocess.TimeoutExpired:
        return {
            "status": "ERROR",
            "execution_error": True,
            "error": f"Test execution timed out after {timeout} seconds.",
            "return_code": -1,
            "total_tests": 0,
            "passed_tests": 0,
            "failed_tests": 0,
            "skipped_tests": 0,
            "error_count": 0,
            "stdout": "",
            "stderr": f"TimeoutExpired after {timeout}s",
        }
    except Exception as exc:
        return {
            "status": "ERROR",
            "execution_error": True,
            "error": f"Failed to run pytest: {str(exc)}",
            "return_code": -1,
            "total_tests": 0,
            "passed_tests": 0,
            "failed_tests": 0,
            "skipped_tests": 0,
            "error_count": 0,
            "stdout": "",
            "stderr": str(exc),
        }


def parse_test_failures(output: str, test_framework: str = "pytest") -> List[Dict[str, str]]:
    """
    Parses pytest or unittest output into structured per-failure records containing:
    - test_name
    - test_file
    - error_message
    - stack_trace
    """
    if not output or not output.strip():
        return []

    failures: List[Dict[str, str]] = []

    if test_framework == "unittest":
        blocks = re.split(r"(?m)^={60,}\n(?:FAIL|ERROR):\s+", output)
        for blk in blocks[1:]:
            lines = blk.splitlines()
            header = lines[0].strip() if lines else "unittest_failure"
            test_name = header.split()[0]
            trace_body = "\n".join(lines[1:]).strip()
            err_lines = [ln.strip() for ln in trace_body.splitlines() if ln.strip() and not ln.startswith("---")]
            err_msg = err_lines[-1] if err_lines else "Test failure"
            failures.append({
                "test_name": test_name,
                "test_file": "",
                "error_message": err_msg,
                "stack_trace": trace_body or output[-1500:],
            })
        return failures

    # Pytest parsing:
    # 1. Extract short test summary lines: "FAILED tests/test_x.py::test_fn - ZeroDivisionError: division by zero"
    summary_map: Dict[str, str] = {}
    for line in output.splitlines():
        m = re.match(r"^(?:FAILED|ERROR)\s+([^\s]+)(?:\s+-\s+(.*))?$", line.strip())
        if m:
            node_id = m.group(1)
            msg = (m.group(2) or "").strip()
            summary_map[node_id] = msg

    # 2. Extract per-test failure blocks from "=== FAILURES ===" section
    fail_section_match = re.search(r"={5,}\s*FAILURES\s*={5,}(.*?)(?:={5,}\s*(?:short test summary|warnings summary|\d+ failed)|\Z)", output, re.DOTALL)
    block_by_name: Dict[str, str] = {}
    if fail_section_match:
        section = fail_section_match.group(1)
        parts = re.split(r"(?m)^_{5,}\s+(.+?)\s+_{5,}\s*$", section)
        # parts[1::2] are headers, parts[2::2] are bodies
        for idx in range(1, len(parts) - 1, 2):
            hdr = parts[idx].strip()
            body = parts[idx + 1].strip()
            block_by_name[hdr] = body

    if summary_map:
        for node_id, msg in summary_map.items():
            test_file = node_id.split("::")[0] if "::" in node_id else ""
            test_name = node_id.split("::")[-1] if "::" in node_id else node_id
            # Match block_by_name by test_name or dotted header
            trace = block_by_name.get(test_name)
            if not trace:
                for k, v in block_by_name.items():
                    if k.endswith(test_name) or test_name in k:
                        trace = v
                        break
            if not trace:
                trace = output[-2000:]

            if not msg:
                e_lines = [ln.strip() for ln in trace.splitlines() if ln.strip().startswith("E   ")]
                msg = e_lines[-1][4:].strip() if e_lines else f"{test_name} failed"

            failures.append({
                "test_name": test_name,
                "test_file": test_file,
                "error_message": msg,
                "stack_trace": trace,
            })
    elif block_by_name:
        for hdr, trace in block_by_name.items():
            e_lines = [ln.strip() for ln in trace.splitlines() if ln.strip().startswith("E   ")]
            msg = e_lines[-1][4:].strip() if e_lines else f"{hdr} failed"
            failures.append({
                "test_name": hdr,
                "test_file": "",
                "error_message": msg,
                "stack_trace": trace,
            })

    return failures


def parse_test_case_outcomes(output: str, test_framework: str = "pytest") -> Dict[str, str]:
    """
    Maps individual test identifiers (both full node IDs like 'tests/test_x.py::test_fn'
    and short test names like 'test_fn') to their outcome: PASSED, FAILED, SKIPPED, or ERROR.
    """
    if not output:
        return {}

    outcomes: Dict[str, str] = {}
    short_conflicts = set()

    if test_framework == "unittest":
        for line in output.splitlines():
            m = re.match(r"^(test_[^\s]+)\s+\([^)]+\)\s+\.\.\.\s+(ok|FAIL|ERROR|skipped)", line.strip())
            if m:
                name = m.group(1)
                raw_status = m.group(2)
                status = (
                    "PASSED" if raw_status == "ok"
                    else "FAILED" if raw_status == "FAIL"
                    else "SKIPPED" if raw_status == "skipped"
                    else "ERROR"
                )
                outcomes[name] = status
        return outcomes

    for line in output.splitlines():
        m = re.match(r"^([^\s]+::[^\s]+)\s+(PASSED|FAILED|SKIPPED|ERROR)\b", line.strip())
        if m:
            node_id = m.group(1).replace("\\", "/")
            outcome = m.group(2)
            outcomes[node_id] = outcome
            short_name = node_id.split("::")[-1]
            if short_name in outcomes and outcomes[short_name] != outcome:
                short_conflicts.add(short_name)
            else:
                outcomes[short_name] = outcome

    for conflicted in short_conflicts:
        outcomes.pop(conflicted, None)

    return outcomes

