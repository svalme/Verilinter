"""No new layering debt.

Layering means that a module imports only from modules beneath it, so a lower level can be read, tested and changed without
the levels above it. Layering debt is an import that points the wrong way or goes around the structure: a dependency between
folders that did not exist, a private package used from outside, an import hidden in a function body to avoid a cycle, a star
import that hides where a name comes from, a lower level that imports one above it.

The tables below list the debt that exists. A change that adds to it fails here; a change that removes some must also remove it
from the table (a table entry for debt that is gone fails too), so the tables only shrink. To add a dependency that is not
debt, put the code in the level it belongs to; do not add it to a table."""
from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path

SRC_ROOT = Path(__file__).resolve().parents[2] / "src" / "pkg"

# Folders that import nothing else of this package. A dependency on one cannot form a cycle and points down by construction, so
# it is not listed below; the test checks that each of them stays a leaf.
LEAF_FOLDERS = frozenset({"caching"})

# Dependencies between top-level folders (`(root)` is the modules directly in `src/pkg`). A folder that imports another
# appears here; the one pair that points both ways (`handlers` and `walk`) is the kept exception below. A new pair is new debt.
FOLDER_DEPENDENCIES = frozenset(
    {
        ("(root)", "handlers"), ("(root)", "parser"), ("(root)", "resolvers"), ("(root)", "rules"), ("(root)", "semantic"),
        ("(root)", "store"), ("(root)", "vnodes"), ("(root)", "walk"),
        ("classifiers", "parser"),
        ("handlers", "classifiers"), ("handlers", "parser"), ("handlers", "resolvers"), ("handlers", "semantic"),
        ("handlers", "vnodes"), ("handlers", "walk"),
        ("parser", "semantic"),
        ("resolvers", "parser"), ("resolvers", "semantic"), ("resolvers", "vnodes"),
        ("rules", "classifiers"), ("rules", "parser"), ("rules", "resolvers"), ("rules", "semantic"), ("rules", "vnodes"),
        ("rules", "walk"),
        ("store", "rules"), ("store", "semantic"),
        ("vnodes", "parser"),
        ("walk", "handlers"), ("walk", "parser"), ("walk", "resolvers"), ("walk", "semantic"), ("walk", "vnodes"),
    }
)

# Imports of a private package (a path segment that starts with one underscore) from outside the package that owns it.
PRIVATE_PACKAGE_IMPORTS = {
    "classifiers/assignment_style.py": 2,
    "classifiers/assignment_triggers.py": 3,
    "classifiers/block_kind.py": 1,
    "classifiers/clock.py": 2,
    "classifiers/reset.py": 3,
    "classifiers/reset_polarity.py": 2,
    "classifiers/reset_uses.py": 1,
}

# The two modules that re-export the queries: the public facade and the intermediate one it is built from.
QUERY_FACADES = frozenset({("parser", "syntax"), ("parser", "syntax_queries")})

# Imports of either facade, written inside a function body, by the query modules the facades re-export: a cycle worked around by
# importing late.
LATE_IMPORTS_THROUGH_THE_FACADE = {
    "parser/_syntax_queries/access.py": 10,
    "parser/_syntax_queries/assignment_records.py": 3,
    "parser/_syntax_queries/declarators.py": 5,
    "parser/_syntax_queries/fsm.py": 3,
    "parser/_syntax_queries/keywords_and_tokens.py": 8,
    "parser/_syntax_queries/literals.py": 2,
    "parser/_syntax_queries/module_file.py": 2,
    "parser/_syntax_queries/procedural/blocks.py": 4,
    "parser/_syntax_queries/procedural/branches.py": 3,
    "parser/_syntax_queries/procedural/latch.py": 3,
    "parser/_syntax_queries/procedural/sensitivity_and_reset.py": 5,
    "parser/_syntax_queries/real_number_conversions.py": 1,
}

# `from x import *`: where a name comes from is not written, and what is imported can change with the module it names.
STAR_IMPORTS = {
    "engine.py": 3,
    "prescans.py": 3,
    "rules/register_rules.py": 1,
    "walk/walker.py": 1,
    "workers.py": 3,
}

# A module of `walk` importing a module of `handlers`, while the handlers import `walk`. Kept on purpose: the dispatch table
# needs the handler base class and the default handler, and both are handlers, so they stay in `handlers/` (organization by
# theme comes before this rule). A new import of a handler module by `walk` still fails.
WALK_IMPORTS_OF_HANDLERS = {"walk/dispatch.py": 2}


def _resolve(path: Path, node: ast.ImportFrom) -> tuple[str, ...] | None:
    """The module an import names, as path segments under `src/pkg`, or None for a module outside the package."""
    package = path.relative_to(SRC_ROOT).with_suffix("").parts[:-1]
    if node.level == 0:
        if not node.module:
            return None
        segments = node.module.split(".")
        return tuple(segments[2:]) if segments[:2] == ["src", "pkg"] else None
    base = package[: len(package) - (node.level - 1)] if node.level > 1 else package
    return tuple(base) + tuple(node.module.split(".") if node.module else ())


def _is_type_checking_test(test: ast.expr) -> bool:
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
    )


class _Imports(ast.NodeVisitor):
    def __init__(self, path: Path) -> None:
        self.path = path
        self.relative = path.relative_to(SRC_ROOT).as_posix()
        self.own = path.relative_to(SRC_ROOT).with_suffix("").parts
        self.function_depth = 0
        self.folder_dependencies: set[tuple[str, str]] = set()
        self.private: Counter[str] = Counter()
        self.late_facade: Counter[str] = Counter()
        self.star: Counter[str] = Counter()
        self.walk_to_handlers: Counter[str] = Counter()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self.function_depth += 1
        self.generic_visit(node)
        self.function_depth -= 1

    visit_AsyncFunctionDef = visit_FunctionDef  # type: ignore[assignment]

    def visit_If(self, node: ast.If) -> None:
        if _is_type_checking_test(node.test):  # an import for a type annotation is not a runtime dependency
            for other in node.orelse:
                self.visit(other)
            return
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if any(alias.name == "*" for alias in node.names):
            self.star[self.relative] += 1
        target = _resolve(self.path, node)
        if not target:
            return
        own_folder = self.own[0] if len(self.own) > 1 else "(root)"
        target_folder = target[0]
        if target_folder != own_folder and (SRC_ROOT / target_folder).is_dir():
            self.folder_dependencies.add((own_folder, target_folder))
        for index, segment in enumerate(target):
            if segment.startswith("_") and not segment.startswith("__") and self.own[:index] != target[:index]:
                self.private[self.relative] += 1
                break
        if self.own[:2] == ("parser", "_syntax_queries") and self.function_depth and target in QUERY_FACADES:
            self.late_facade[self.relative] += 1
        if own_folder == "walk" and target_folder == "handlers":
            self.walk_to_handlers[self.relative] += 1


def _scan() -> _Imports:
    total = _Imports(SRC_ROOT / "engine.py")
    for path in sorted(SRC_ROOT.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        one = _Imports(path)
        one.visit(ast.parse(path.read_text(encoding="utf-8")))
        total.folder_dependencies |= one.folder_dependencies
        total.private += one.private
        total.late_facade += one.late_facade
        total.star += one.star
        total.walk_to_handlers += one.walk_to_handlers
    return total


_FOUND = _scan()


def _assert_same(found: dict[str, int], listed: dict[str, int], what: str, how_to_fix: str) -> None:
    added = {name: count for name, count in found.items() if count > listed.get(name, 0)}
    removed = {name: (listed[name], found.get(name, 0)) for name in listed if found.get(name, 0) < listed[name]}
    assert not added, f"New layering debt, {what}: {added}. {how_to_fix}"
    assert not removed, (
        f"Layering debt paid, {what}. Lower the entry in the table of this test (listed, found): {removed}"
    )


def test_a_leaf_folder_imports_nothing_else_of_the_package() -> None:
    leaving = sorted(pair for pair in _FOUND.folder_dependencies if pair[0] in LEAF_FOLDERS)

    assert not leaving, f"A leaf folder imports another folder of the package (it is no longer a leaf): {leaving}"


def test_no_folder_depends_on_another_folder_that_it_did_not_before() -> None:
    found = {pair for pair in _FOUND.folder_dependencies if pair[1] not in LEAF_FOLDERS}
    added = sorted(found - FOLDER_DEPENDENCIES)
    removed = sorted(FOLDER_DEPENDENCIES - found)

    assert not added, (
        f"New layering debt, a folder depends on another folder it did not before: {added}. Put the code in the folder "
        "that owns it, or in a folder beneath both; do not add the pair to FOLDER_DEPENDENCIES."
    )
    assert not removed, f"A folder dependency is gone; remove it from FOLDER_DEPENDENCIES: {removed}"


def test_no_private_package_is_imported_from_outside_its_owner() -> None:
    _assert_same(
        dict(_FOUND.private), PRIVATE_PACKAGE_IMPORTS, "a private package imported from outside",
        "Import it through the public facade of its package, or move the code the caller needs into a shared package.",
    )


def test_no_query_module_imports_the_facade_late() -> None:
    _assert_same(
        dict(_FOUND.late_facade), LATE_IMPORTS_THROUGH_THE_FACADE, "an import of the facade inside a function body",
        "Import the module that defines the name, from a level beneath the importer; a function-body import hides a cycle.",
    )


def test_no_star_import_is_added() -> None:
    _assert_same(
        dict(_FOUND.star), STAR_IMPORTS, "a star import",
        "Import the names used, or call an explicit registration function; a star import hides where a name comes from.",
    )


def test_walk_does_not_import_more_of_handlers() -> None:
    _assert_same(
        dict(_FOUND.walk_to_handlers), WALK_IMPORTS_OF_HANDLERS, "walk importing handlers",
        "Handlers register into walk; walk never names a handler module.",
    )
