"""`semantic/` does not name `classifiers/`, at runtime or in a type annotation.

The classifiers read the semantic model, so a classifier may import from `semantic/`. If `semantic/` named a classifier
type in return (a type-only import counts), the two folders would refer to each other and neither could be read
without the other. The symbol table stores plain records (`ResetStyleEvent`), not a classifier's result."""
from __future__ import annotations

import ast
from pathlib import Path

SEMANTIC = Path(__file__).resolve().parents[2] / "src" / "pkg" / "semantic"


def test_no_module_of_semantic_imports_a_classifier() -> None:
    offenders = []
    for path in sorted(SEMANTIC.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and "classifiers" in (node.module or "").split("."):
                offenders.append(f"{path.relative_to(SEMANTIC).as_posix()}:{node.lineno}")
            if isinstance(node, ast.Import) and any("classifiers" in alias.name.split(".") for alias in node.names):
                offenders.append(f"{path.relative_to(SEMANTIC).as_posix()}:{node.lineno}")

    assert not offenders, f"semantic/ names classifiers/: {offenders}"
