"""
Tool: code_analyzer
Uses Python AST and line slicing to extract syntactic structures,
enclosing function definitions, parameters, and localized code context.
"""

import ast
import os
from typing import Dict, Any, Optional, List
from tools.path_utils import resolve_safe_path


def analyze_source_code(project_path: str, file_path: str, target_line: Optional[int] = None) -> Dict[str, Any]:
    """
    Parses a Python source file, extracts function boundaries, AST nodes,
    and returns context around target_line.
    """
    full_path, err = resolve_safe_path(project_path, file_path)
    if err:
        return {"error": err}
    if not os.path.isfile(full_path):
        return {"error": f"File '{file_path}' does not exist"}

    try:
        with open(full_path, "r", encoding="utf-8") as f:
            source_content = f.read()
    except Exception as exc:
        return {"error": f"Failed to read file '{file_path}': {str(exc)}"}

    lines = source_content.splitlines()
    total_lines = len(lines)

    # Parse AST
    syntax_error = None
    tree = None
    try:
        tree = ast.parse(source_content, filename=file_path)
    except SyntaxError as syn_err:
        syntax_error = f"SyntaxError at line {syn_err.lineno}: {syn_err.msg}"

    functions_info: List[Dict[str, Any]] = []
    enclosing_function: Optional[str] = None
    function_code: Optional[str] = None
    function_start: Optional[int] = None
    function_end: Optional[int] = None

    if tree:
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                start_l = node.lineno
                end_l = getattr(node, "end_lineno", start_l)
                arg_names = [a.arg for a in node.args.args]
                func_entry = {
                    "name": node.name,
                    "start_line": start_l,
                    "end_line": end_l,
                    "args": arg_names,
                    "is_async": isinstance(node, ast.AsyncFunctionDef),
                }
                functions_info.append(func_entry)

                if target_line is not None and start_l <= target_line <= end_l:
                    enclosing_function = node.name
                    function_start = start_l
                    function_end = end_l
                    # Slice function lines
                    func_lines = lines[start_l - 1:end_l]
                    function_code = "\n".join(func_lines)

    # Context window around target line (+- 6 lines)
    context_lines = []
    if target_line is not None and 1 <= target_line <= total_lines:
        c_start = max(1, target_line - 6)
        c_end = min(total_lines, target_line + 6)
        for idx in range(c_start, c_end + 1):
            marker = ">>>" if idx == target_line else "   "
            context_lines.append(f"{marker} {idx:4d} | {lines[idx - 1]}")
    context_snippet = "\n".join(context_lines)

    return {
        "file_path": file_path,
        "total_lines": total_lines,
        "full_source": source_content,
        "syntax_error": syntax_error,
        "functions": functions_info,
        "enclosing_function": enclosing_function,
        "function_code": function_code,
        "function_start": function_start,
        "function_end": function_end,
        "context_snippet": context_snippet,
    }


def resolve_implementation_target_from_test(
    project_path: str,
    test_file: str,
    test_func_name: Optional[str],
    source_files: List[str],
) -> tuple[Optional[str], Optional[str]]:
    """
    When a failure (such as AssertionError) occurs inside a test file, inspects the
    test file's AST imports and function calls to locate the underlying implementation
    source file and function name in source_files.
    """
    if not test_file or not source_files:
        return None, None

    full_path, err = resolve_safe_path(project_path, test_file)
    if err or not os.path.isfile(full_path):
        return None, None

    try:
        with open(full_path, "r", encoding="utf-8") as f:
            content = f.read()
        tree = ast.parse(content, filename=test_file)
    except Exception:
        return None, None

    # Build module name -> relative source file path lookup
    module_to_file: Dict[str, str] = {}
    for sf in source_files:
        norm = sf.replace("\\", "/")
        if not norm.endswith(".py"):
            continue
        mod_dotted = norm[:-3].replace("/", ".")
        if mod_dotted.endswith(".__init__"):
            mod_dotted = mod_dotted[:-9]
        module_to_file[mod_dotted] = norm
        module_to_file[os.path.basename(norm)[:-3]] = norm

    imported_symbols: Dict[str, tuple[str, str]] = {}  # local_name -> (source_file, orig_name)
    imported_modules: Dict[str, str] = {}  # alias -> source_file

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            target_sf = module_to_file.get(node.module) or module_to_file.get(node.module.split(".")[-1])
            if target_sf:
                for alias in node.names:
                    local_name = alias.asname or alias.name
                    imported_symbols[local_name] = (target_sf, alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                target_sf = module_to_file.get(alias.name) or module_to_file.get(alias.name.split(".")[-1])
                if target_sf:
                    local_name = alias.asname or alias.name.split(".")[-1]
                    imported_modules[local_name] = target_sf

    # Inspect calls inside the failing test function first, then whole test file
    search_nodes: List[ast.AST] = []
    if test_func_name:
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == test_func_name:
                search_nodes.append(node)
                break
    if not search_nodes:
        search_nodes = [tree]

    for root_node in search_nodes:
        for node in ast.walk(root_node):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in imported_symbols:
                    return imported_symbols[node.func.id]
                if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                    mod_alias = node.func.value.id
                    if mod_alias in imported_modules:
                        return imported_modules[mod_alias], node.func.attr

    if imported_symbols:
        first_sym = next(iter(imported_symbols.values()))
        return first_sym
    if imported_modules:
        return next(iter(imported_modules.values())), None
    return None, None
