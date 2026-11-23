"""Meta-test keeping the data model below the resolvers.

`src/pkg/semantic/` holds what the walk records (symbols, scopes, the symbol table, registries and records);
`src/pkg/resolvers/` answers questions over it (which module a name means, who drives a signal, what width an
expression has). A resolver reads the data model, so the data model never imports a resolver: the two layers
would depend on each other, and a lookup written into a record could not be changed in one place.

`package_resolver.py` stays in `semantic/`: it is the reader of the package registry that `Scope` uses to find
a package member, so it is part of the data model.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.meta

PKG_ROOT = Path(__file__).resolve().parents[2] / "src" / "pkg"


def _imports_of(layer: str, target: str) -> set[str]:
    found: set[str] = set()
    for path in (PKG_ROOT / layer).rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and target in (node.module or "").split("."):
                found.add(path.relative_to(PKG_ROOT).as_posix())
            elif isinstance(node, ast.Import) and any(target in alias.name.split(".") for alias in node.names):
                found.add(path.relative_to(PKG_ROOT).as_posix())
    return found


def test_the_data_model_does_not_import_the_resolvers() -> None:
    assert _imports_of("semantic", "resolvers") == set()


def test_the_parser_and_the_classifiers_do_not_import_the_resolvers() -> None:
    assert _imports_of("parser", "resolvers") == set()
    assert _imports_of("classifiers", "resolvers") == set()
