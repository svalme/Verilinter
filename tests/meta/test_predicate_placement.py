"""A predicate that only asks the kind of a node lives in the module of kind predicates.

A predicate is placed by what it asks about, not by who asks (`AGENTS.md` rule 20). A *kind-only* predicate is a function
named `is_...` or `has_...` whose whole body is one comparison of a node's kind (`getattr(raw, "kind", None) == X` or `in X_KINDS`).
Node kinds are asked in `parser/_syntax_queries/node_kind_checks.py` and token kinds in `keywords_and_tokens.py`. A predicate with
more to it (a parent, a text, a count, a scope) is a shape or value predicate and lives with its theme; it is not counted here.

The table lists the kind-only predicates that are elsewhere today, per file. It only shrinks: a new kind-only predicate outside
the two modules fails, and a predicate that moves lowers the entry of its file."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.meta

PKG_ROOT = Path(__file__).resolve().parents[2] / "src" / "pkg"
SCANNED_ROOTS = (PKG_ROOT / "parser", PKG_ROOT / "analysis")
HOMES = {"parser/_syntax_queries/node_kind_checks.py", "parser/_syntax_queries/keywords_and_tokens.py"}

# kind-only predicates outside their home, per file
KIND_ONLY_PREDICATES_OUTSIDE_THEIR_HOME = {
    "parser/_syntax_queries/access.py": 1,
    "parser/_syntax_queries/conditional_shapes.py": 2,
    "parser/_syntax_queries/declarators.py": 1,
    "parser/_syntax_queries/generate/blocks.py": 1,
    "parser/_syntax_queries/instantiation.py": 1,
    "analysis/structures/loops.py": 1,
    "parser/_syntax_queries/module_file.py": 1,
    "parser/_syntax_queries/shapes.py": 3,
}


def _is_kind_only(function: ast.FunctionDef) -> bool:
    body = [item for item in function.body if not (isinstance(item, ast.Expr) and isinstance(getattr(item, "value", None), ast.Constant))]
    if len(body) != 1 or not isinstance(body[0], ast.Return):
        return False
    value = body[0].value
    return (
        isinstance(value, ast.Compare)
        and len(value.ops) == 1
        and isinstance(value.ops[0], (ast.Eq, ast.NotEq, ast.In, ast.NotIn))
        and _is_kind_of_a_name(value.left)
    )


def _is_kind_of_a_name(node: ast.expr) -> bool:
    """`getattr(name, "kind", None)` or `kind_of(name)` of a plain name: a predicate that first unwraps or fetches its argument is not kind-only."""
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
        return False
    if node.func.id == "kind_of":
        return len(node.args) == 1 and isinstance(node.args[0], ast.Name)
    return (
        node.func.id == "getattr"
        and len(node.args) >= 2
        and isinstance(node.args[0], ast.Name)
        and isinstance(node.args[1], ast.Constant)
        and node.args[1].value == "kind"
    )


def _found() -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for root in SCANNED_ROOTS:
        for path in sorted(root.rglob("*.py")):
            relative = path.relative_to(PKG_ROOT).as_posix()
            if "__pycache__" in path.parts or relative in HOMES:
                continue
            for item in ast.parse(path.read_text(encoding="utf-8")).body:
                if isinstance(item, ast.FunctionDef) and item.name.startswith(("is_", "has_")) and _is_kind_only(item):
                    found.setdefault(relative, []).append(item.name)
    return found


def test_no_new_kind_only_predicate_is_written_outside_its_home() -> None:
    found = _found()
    added = {file: names for file, names in found.items() if len(names) > KIND_ONLY_PREDICATES_OUTSIDE_THEIR_HOME.get(file, 0)}
    moved = {
        file: (listed, len(found.get(file, ())))
        for file, listed in KIND_ONLY_PREDICATES_OUTSIDE_THEIR_HOME.items()
        if len(found.get(file, ())) < listed
    }

    assert not added, (
        f"A predicate that only asks a node's kind is outside node_kind_checks.py: {added}. Put a node-kind predicate in "
        "node_kind_checks.py and a token-kind predicate in keywords_and_tokens.py; do not add it to the table."
    )
    assert not moved, f"A kind-only predicate moved to its home; lower the entry of its file (listed, found): {moved}"


def test_the_check_recognizes_a_kind_only_predicate_and_not_a_shape_predicate() -> None:
    kind_only = ast.parse('def is_x(raw):\n    """doc"""\n    return getattr(raw, "kind", None) in X_KINDS\n').body[0]
    kind_only_helper = ast.parse('def is_k(raw):\n    return kind_of(raw) == K_KIND\n').body[0]
    shape = ast.parse('def is_y(raw):\n    return getattr(raw, "kind", None) == Y and raw.parent is not None\n').body[0]
    two_steps = ast.parse('def is_z(raw):\n    kind = getattr(raw, "kind", None)\n    return kind == Z\n').body[0]

    unwrapped = ast.parse('def is_w(expr):\n    return getattr(unwrap_parentheses(expr), "kind", None) in W_KINDS\n').body[0]
    unwrapped_helper = ast.parse('def is_u(expr):\n    return kind_of(unwrap_parentheses(expr)) in U_KINDS\n').body[0]

    assert _is_kind_only(kind_only) and _is_kind_only(kind_only_helper)
    assert not _is_kind_only(shape) and not _is_kind_only(two_steps)
    assert not _is_kind_only(unwrapped) and not _is_kind_only(unwrapped_helper)
