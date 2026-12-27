"""
Tool: patch_validator
Performs static analysis and safety validation on generated code patches
prior to applying them to the file system.
"""

import ast
from typing import Dict, Any, Optional, List


# Disallowed dangerous modules or builtins in generated patches
BANNED_IMPORTS = {"subprocess", "pty", "commands"}
BANNED_CALLS = {"eval", "exec", "__import__"}


def validate_patch(
    after_code: str,
    original_code: Optional[str] = None,
    expected_function: Optional[str] = None
) -> Dict[str, Any]:
    """
    Validates candidate code before applying it to disk.
    Checks:
    1. Non-empty string
    2. Valid Python syntax (ast.parse)
    3. Security checks (no dangerous system execution primitives)
    4. Structural integrity (expected functions preserved)
    """
    if not isinstance(after_code, str) or not after_code.strip():
        return {
            "valid": False,
            "error_type": "EmptyCodeError",
            "error_message": "Generated patch code is empty.",
        }

    # 1. Syntax Check
    try:
        tree = ast.parse(after_code)
    except SyntaxError as syn_err:
        return {
            "valid": False,
            "error_type": "SyntaxError",
            "error_message": f"Syntax error at line {syn_err.lineno}, col {syn_err.offset}: {syn_err.msg}",
        }

    # 2. Security Check (AST Walk)
    for node in ast.walk(tree):
        # Check imports
        if isinstance(node, ast.Import):
            for alias in node.names:
                mod_name = alias.name.split(".")[0]
                if mod_name in BANNED_IMPORTS:
                    return {
                        "valid": False,
                        "error_type": "SecurityViolation",
                        "error_message": f"Patch imports prohibited module: '{alias.name}'",
                    }
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                mod_name = node.module.split(".")[0]
                if mod_name in BANNED_IMPORTS:
                    return {
                        "valid": False,
                        "error_type": "SecurityViolation",
                        "error_message": f"Patch imports from prohibited module: '{node.module}'",
                    }

        # Check banned function calls
        elif isinstance(node, ast.Call):
            func_name = None
            if isinstance(node.func, ast.Name):
                func_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                # Check os.system, os.popen
                if isinstance(node.func.value, ast.Name) and node.func.value.id == "os":
                    if node.func.attr in {"system", "popen", "spawn"}:
                        return {
                            "valid": False,
                            "error_type": "SecurityViolation",
                            "error_message": f"Patch invokes prohibited system call: 'os.{node.func.attr}'",
                        }

            if func_name in BANNED_CALLS:
                return {
                    "valid": False,
                    "error_type": "SecurityViolation",
                    "error_message": f"Patch invokes prohibited builtin function: '{func_name}'",
                }

    # 3. Structural Integrity Check
    if expected_function:
        clean_name = expected_function.rstrip("()")
        found_func = False
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name == clean_name:
                    found_func = True
                    break
        if not found_func:
            return {
                "valid": False,
                "error_type": "StructuralIntegrityError",
                "error_message": f"Patch accidentally removed expected function '{clean_name}'.",
            }

    return {
        "valid": True,
        "error_type": None,
        "error_message": None,
    }
