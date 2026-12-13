"""The decorators `src/pkg` and `tests` use are on a list, so a new one is added on purpose.

A decorator that is not listed fails, and so does a listed decorator that nothing uses any more, so the lists stay true.
Where `@iterative` (the guard of a recursive query) is applied is pinned per file: a new recursive query, or a removed one,
changes the table in the same commit. Classes and handlers do not register themselves with a decorator
(`test_registration_tables.py`).
"""
from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path

import pytest

pytestmark = pytest.mark.meta

ROOT = Path(__file__).resolve().parents[2]
SRC_PKG = ROOT / "src" / "pkg"
TESTS = ROOT / "tests"

ALLOWED_IN_SRC = frozenset(
    {
        "abstractmethod",
        "cached_property",
        "classmethod",
        "contextmanager",
        "dataclass",
        "functools.wraps",
        "iterative",
        "lru_cache",
        "memoized_node_query",
        "property",
        "runtime_checkable",
        "setter",
        "staticmethod",
    }
)

# `guarded_traversal` and `guarded_generator` are kept as utilities and are applied only by their own unit tests.
ALLOWED_IN_TESTS = frozenset(
    {
        "contextmanager",
        "dataclass",
        "guarded_generator",
        "guarded_traversal",
        "iterative",
        "location.setter",
        "memoized_node_query",
        "property",
        "pytest.fixture",
        "pytest.mark.parametrize",
        "pytest.mark.slow",
        "pytest.mark.xfail",
    }
)

# Uses of `@iterative` per file under `src/pkg`: a recursive query is a generator run on a heap stack, so its depth never
# changes an answer. Add the file here, with the count, in the commit that adds a recursive query.
ITERATIVE_USES_BY_FILE = {
    "analysis/assignments/latch.py": 1,
    "analysis/expressions/constant_evaluation.py": 1,
    "analysis/expressions/literal_folding.py": 1,
    "analysis/expressions/type_widths.py": 2,
    "analysis/expressions/width_estimators.py": 3,
    "resolvers/expression_type_resolver.py": 2,
}


def _dotted(node: ast.expr) -> str:
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    if isinstance(node, ast.Name):
        return node.id
    return ast.unparse(node)


def decorator_names(tree: ast.AST, *, merge_property_accessors: bool) -> list[str]:
    """The name of every decorator applied to a function or a class in `tree`, written as in the source."""
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            for decorator in node.decorator_list:
                name = _dotted(decorator.func if isinstance(decorator, ast.Call) else decorator)
                if merge_property_accessors and name.rsplit(".", 1)[-1] in {"setter", "getter", "deleter"}:
                    name = name.rsplit(".", 1)[-1]
                names.append(name)
    return names


def _uses(root: Path, *, merge_property_accessors: bool) -> dict[str, Counter[str]]:
    """Decorator name -> uses per file (a path relative to `root`) for every module below `root`."""
    found: dict[str, Counter[str]] = {}
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        relative = path.relative_to(root).as_posix()
        for name in decorator_names(ast.parse(path.read_bytes()), merge_property_accessors=merge_property_accessors):
            found.setdefault(name, Counter())[relative] += 1
    return found


def _unlisted(uses: dict[str, Counter[str]], allowed: frozenset[str]) -> list[str]:
    return sorted(f"@{name} in {', '.join(sorted(files))}" for name, files in uses.items() if name not in allowed)


def test_src_uses_only_listed_decorators() -> None:
    unlisted = _unlisted(_uses(SRC_PKG, merge_property_accessors=True), ALLOWED_IN_SRC)

    assert not unlisted, "decorators missing from ALLOWED_IN_SRC (add one only on purpose): " + "; ".join(unlisted)


def test_every_listed_src_decorator_is_still_used() -> None:
    unused = sorted(ALLOWED_IN_SRC - set(_uses(SRC_PKG, merge_property_accessors=True)))

    assert not unused, f"decorators in ALLOWED_IN_SRC that no module of src/pkg uses (remove them): {unused}"


def test_tests_use_only_listed_decorators() -> None:
    unlisted = _unlisted(_uses(TESTS, merge_property_accessors=False), ALLOWED_IN_TESTS)

    assert not unlisted, "decorators missing from ALLOWED_IN_TESTS (add one only on purpose): " + "; ".join(unlisted)


def test_every_listed_test_decorator_is_still_used() -> None:
    unused = sorted(ALLOWED_IN_TESTS - set(_uses(TESTS, merge_property_accessors=False)))

    assert not unused, f"decorators in ALLOWED_IN_TESTS that no test uses (remove them): {unused}"


def test_iterative_is_applied_where_the_table_says() -> None:
    actual = dict(_uses(SRC_PKG, merge_property_accessors=True).get("iterative", Counter()))

    assert actual == ITERATIVE_USES_BY_FILE, "update ITERATIVE_USES_BY_FILE when a recursive query is added or removed"


def test_the_scanner_reads_names_calls_attributes_and_property_accessors() -> None:
    tree = ast.parse(
        "@a\n"
        "class C:\n"
        "    @b(1)\n"
        "    def f(self): ...\n"
        "    @pkg.c.d(x=1)\n"
        "    def g(self): ...\n"
        "    @value.setter\n"
        "    def value(self, v): ...\n"
    )

    assert decorator_names(tree, merge_property_accessors=False) == ["a", "b", "pkg.c.d", "value.setter"]
    assert decorator_names(tree, merge_property_accessors=True) == ["a", "b", "pkg.c.d", "setter"]


def test_a_decorator_that_is_not_listed_is_reported_with_its_file() -> None:
    uses = {"register": Counter({"rules/x.py": 1, "rules/a.py": 2}), "property": Counter({"y.py": 1})}

    assert _unlisted(uses, frozenset({"property"})) == ["@register in rules/a.py, rules/x.py"]
