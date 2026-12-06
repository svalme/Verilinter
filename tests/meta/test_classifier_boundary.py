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
    "classify_reset": {
        "pkg/handlers/statements/procedural_block_handler.py",
        "pkg/classifiers/reset.py",
        "pkg/classifiers/reset_uses.py",
        "pkg/rules/fsms/missing_state_register_reset.py",
    },
    "classify_assignment_style": {"pkg/classifiers/assignment_triggers.py"},
    "classify_block_kind": {"pkg/classifiers/block_kind.py"},
    "classify_clock": {"pkg/rules/naming_and_style/clock_signal_naming.py"},
    "edge_count_class": {
        "pkg/classifiers/reset.py",
        "pkg/analysis/structures/fsm.py",
    },
}

# The queries that decide what a reset is. Only the reset classifier calls them; a rule reads `ResetClassification`
# (`classify_reset` or `block_reset`), so there is one definition of a reset to change.
LOW_LEVEL_RESET_QUERIES = {
    "edge_count_class",
    "procedural_block_edge_events",
    "procedural_block_reset_predicates",
    "procedural_block_top_level_reset_names",
    "procedural_block_async_reset_signals",
    "asserted_branch",
}

# Calls of `startswith`/`endswith` in the query layer that are not on a signal's spelling: (file, receiver text).
SPELLING_CHECK_EXCEPTIONS = {
    ("pkg/classifiers/block_kind.py", "type(event_control).__name__"),
    ("pkg/analysis/structures/loop_variables.py", "str(getattr(right, 'kind', ''))"),
    ("pkg/classifiers/reset_uses.py", "sys_name"),
}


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


def test_no_rule_calls_a_low_level_reset_query() -> None:
    """A rule that asks the edge list, the first statement or a polarity itself starts a second definition of a
    reset; it reads the classification instead."""
    offenders: dict[str, set[str]] = {}
    for path in (SRC_ROOT / "pkg" / "rules").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
        names |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
        names |= {alias.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) for alias in node.names}
        used = names & LOW_LEVEL_RESET_QUERIES
        if used:
            offenders[path.relative_to(SRC_ROOT).as_posix()] = used

    assert offenders == {}


# The files that may call a low-level reset query: the classifiers, and the module that defines them (where they call
# one another). A query elsewhere in `_syntax_queries/` that asks one itself starts a second definition of a reset.
LOW_LEVEL_RESET_QUERY_CALLERS = {
    "pkg/classifiers/clock.py",
    "pkg/classifiers/reset.py",
    "pkg/analysis/structures/fsm.py",
    "pkg/parser/_syntax_queries/procedural/sensitivity_and_reset.py",
}


@pytest.mark.parametrize("function", sorted(LOW_LEVEL_RESET_QUERIES - {"edge_count_class"}))
def test_low_level_reset_queries_are_called_only_inside_the_classifier_layer(function: str) -> None:
    assert _callers(function) <= LOW_LEVEL_RESET_QUERY_CALLERS


def test_no_query_decides_meaning_from_a_signal_spelling() -> None:
    """A signal's role (a clock, a reset, its polarity) comes from the code's structure, never from its name. Only a
    convention rule in `naming_and_style/` may read a spelling, to compare it with what the code does. The query
    layer and the classifiers are both checked."""
    found: set[tuple[str, str]] = set()
    for path in [
        *(SRC_ROOT / "pkg" / "parser" / "_syntax_queries").rglob("*.py"),
        *(SRC_ROOT / "pkg" / "analysis").rglob("*.py"),
        *(SRC_ROOT / "pkg" / "classifiers").rglob("*.py"),
    ]:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in ("startswith", "endswith")
            ):
                found.add((path.relative_to(SRC_ROOT).as_posix(), ast.unparse(node.func.value)))

    assert found == SPELLING_CHECK_EXCEPTIONS


def test_the_parser_does_not_import_the_classifiers() -> None:
    """The classifiers read the parser's queries; a parser module that imports a classifier makes the two layers
    depend on each other. A function that needs a classification belongs in `classifiers/`."""
    offenders: set[str] = set()
    for path in (SRC_ROOT / "pkg" / "parser").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and "classifiers" in (node.module or "").split("."):
                offenders.add(path.relative_to(SRC_ROOT).as_posix())
            elif isinstance(node, ast.Import) and any("classifiers" in alias.name.split(".") for alias in node.names):
                offenders.add(path.relative_to(SRC_ROOT).as_posix())

    assert offenders == set()
