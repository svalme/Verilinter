"""Meta-test keeping classifier calls in a known set of files.

A classifier answers whether the code states a property (`classify_reset`, `classify_clock`) and returns a
`Classification`. `edge_count_class` is not one: it counts edges and returns a bare string, so a rule that
compares its result with `"sync"` or `"async"` repeats the mistake a classification prevents (an unstated reset
read as a style). Each function below is called only from the files listed for it. A file that starts calling one
has to be added here, which is the moment to ask whether it should read a `Classification` instead; a rule that
calls `edge_count_class` is an exception to move onto a classifier, and the number of those can only go down.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.meta

SRC_ROOT = Path(__file__).resolve().parents[2] / "src"

# function -> files that call it (the files that define it or only re-export it are not callers)
ALLOWED_CALLERS: dict[str, set[str]] = {
    "classify_reset": {"pkg/handlers/statements/procedural_block_handler.py"},
    "classify_assignment_style": {"pkg/parser/_syntax_queries/procedural/branches.py"},
    "classify_block_kind": {"pkg/parser/_syntax_queries/access.py"},
    "classify_clock": {"pkg/rules/naming_and_style/clock_signal_naming.py"},
    "edge_count_class": {
        "pkg/handlers/statements/procedural_block_handler.py",
        "pkg/parser/_syntax_queries/classifiers/reset.py",
        "pkg/parser/_syntax_queries/fsm.py",
        "pkg/rules/fsms/missing_state_register_reset.py",
    },
}

RULE_EXCEPTIONS = {"pkg/rules/fsms/missing_state_register_reset.py"}  # a rule reading `edge_count_class` itself


def _callers(function: str) -> set[str]:
    callers: set[str] = set()
    for path in SRC_ROOT.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else None
                if name == function:
                    callers.add(path.relative_to(SRC_ROOT).as_posix())
    return callers


@pytest.mark.parametrize("function", sorted(ALLOWED_CALLERS))
def test_classifier_is_called_only_from_listed_files(function: str) -> None:
    assert _callers(function) == ALLOWED_CALLERS[function]


def test_rules_reading_edge_count_class_do_not_grow() -> None:
    rule_callers = {path for path in ALLOWED_CALLERS["edge_count_class"] if path.startswith("pkg/rules/")}

    assert rule_callers == RULE_EXCEPTIONS
