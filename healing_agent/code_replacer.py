import ast
import sys
from pathlib import Path
from typing import Dict, List, Tuple

# ----------------------------------------------------------------------
# Helper: turn an AST into source code (works on all supported versions)
# ----------------------------------------------------------------------
def _ast_to_source(tree: ast.AST) -> str:
    """
    Return a nicely formatted source string for *tree*.

    * Python ≥3.9 → ``ast.unparse`` (standard library).
    * Python <3.9  → ``astor.to_source`` (optional dependency).
    """
    if sys.version_info >= (3, 9):
        # ``ast.unparse`` already returns a string with sensible indentation.
        # It may add a final newline – we normalise that later.
        return ast.unparse(tree)
    # ------------------------------------------------------------------
    # Legacy path – try to import astor (user must have it installed)
    # ------------------------------------------------------------------
    try:
        import astor
    except ImportError as exc:
        raise RuntimeError(
            "Your Python version (<3.9) needs the 'astor' package to convert "
            "ASTs back to source code. Install it with `pip install astor`."
        ) from exc
    return astor.to_source(tree)


# ----------------------------------------------------------------------
# 1️⃣  Decorator‑checker
# ----------------------------------------------------------------------
def decorator_checker(file_path: str) -> bool:
    """
    Ensure every top‑level function (except ``main``) has *exactly one*
    ``@healing_agent`` decorator.

    Returns
    -------
    bool
        ``True``  – file was modified and written back.
        ``False`` – no changes were necessary (or an error occurred).
    """
    try:
        src = Path(file_path).read_text(encoding="utf-8")
        tree = ast.parse(src)

        # ------------------------------------------------------------------
        # Collect data about each function: (node, needs_decorator, duplicate)
        # ------------------------------------------------------------------
        changes_needed = False
        func_info: List[Tuple[ast.FunctionDef, bool, bool]] = []  # (node, need_one, has_multiple)

        for node in ast.iter_child_nodes(tree):
            if not isinstance(node, ast.FunctionDef):
                continue
            if node.name == "main":
                continue

            # Count how many @healing_agent decorators we already have
            healing_decs = [
                d for d in getattr(node, "decorator_list", [])
                if isinstance(d, ast.Name) and d.id == "healing_agent"
            ]

            if len(healing_decs) == 0:
                changes_needed = True
                func_info.append((node, True, False))   # needs a decorator
                print(f"♣ Function {node.name} missing healing_agent decorator")
            elif len(healing_decs) > 1:
                changes_needed = True
                func_info.append((node, False, True))   # too many → keep only one
                print(f"♣ Function {node.name} has multiple healing_agent decorators")
            else:
                # exactly one – nothing to do
                func_info.append((node, False, False))

        if not changes_needed:
            print("♣ All functions have correct healing_agent decorator usage")
            return False

        # ------------------------------------------------------------------
        # Apply the fixes directly on the AST (no line‑number gymnastics)
        # ------------------------------------------------------------------
        for node, need_one, has_multiple in func_info:
            # 1️⃣  Remove *all* existing healing_agent decorators
            node.decorator_list = [
                d for d in getattr(node, "decorator_list", [])
                if not (isinstance(d, ast.Name) and d.id == "healing_agent")
            ]
            # 2️⃣  If we need one, prepend a fresh decorator node
            if need_one:
                node.decorator_list.insert(
                    0, ast.Name(id="healing_agent", ctx=ast.Load())
                )

        # ------------------------------------------------------------------
        # Write the corrected source back to disk
        # ------------------------------------------------------------------
        new_src = _ast_to_source(tree)
        # Normalise final newline (POSIX style: exactly one)
        new_src = new_src.rstrip() + "\n"
        Path(file_path).write_text(new_src, encoding="utf-8")
        print("♣ Successfully updated healing_agent decorators")
        return True

    except Exception as exc:                     # pragma: no cover
        print(f"♣ Error checking/correcting decorators: {exc}")
        return False


# ----------------------------------------------------------------------
# 2️⃣  Function replacer
# ----------------------------------------------------------------------
def function_replacer(context: Dict, fixed_code: str) -> bool:
    """
    Replace the buggy function identified by *context* with *fixed_code*.

    Expected ``context`` layout (generated by the Healing‑Agent):
        {
            "error": {"file": "path/to/module.py"},
            "function_info": {"name": "buggy_function"}
        }

    Parameters
    ----------
    context : dict
        Must contain ``error.file`` and ``function_info.name``.
    fixed_code : str
        A **complete** function definition (including the ``def`` line).

    Returns
    -------
    bool
        ``True`` if the file was rewritten, ``False`` otherwise.
    """
    try:
        # --------------------------------------------------------------
        # 1️⃣ Extract what we need from the context dict
        # --------------------------------------------------------------
        file_path = Path(context["error"]["file"])
        func_name = context["function_info"]["name"]

        if not (file_path.is_file() and func_name and fixed_code):
            print("♣ Missing required parameters for code replacement")
            return False

        # --------------------------------------------------------------
        # 2️⃣ Parse the original module and the replacement snippet
        # --------------------------------------------------------------
        original_src = file_path.read_text(encoding="utf-8")
        orig_tree = ast.parse(original_src)

        fixed_tree = ast.parse(fixed_code)
        if not (fixed_tree.body and isinstance(fixed_tree.body[0], ast.FunctionDef)):
            print("♣ Fixed code does not contain a function definition")
            return False
        fixed_func_node = fixed_tree.body[0]

        # --------------------------------------------------------------
        # 3️⃣ Find the function to replace in the original AST
        # --------------------------------------------------------------
        for idx, node in enumerate(orig_tree.body):
            if isinstance(node, ast.FunctionDef) and node.name == func_name:
                orig_tree.body[idx] = fixed_func_node
                break
        else:
            print(f"♣ Could not find function {func_name!r} in {file_path}")
            return False

        # --------------------------------------------------------------
        # 4️⃣ Render the modified AST back to source code
        # --------------------------------------------------------------
        new_src = _ast_to_source(orig_tree)
        # Ensure a single trailing newline (most editors expect this)
        new_src = new_src.rstrip() + "\n"

        # --------------------------------------------------------------
        # 5️⃣ Write the updated file
        # --------------------------------------------------------------
        file_path.write_text(new_src, encoding="utf-8")
        print(f"♣ Successfully replaced {func_name!r} in {file_path}")
        return True

    except Exception as exc:                     # pragma: no cover
        print(f"♣ Error updating file: {exc}")
        print(f"♣ Exception type: {type(exc).__name__}")
        print(f"♣ Details: {repr(exc)}")
        return False