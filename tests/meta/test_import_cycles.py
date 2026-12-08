"""No two modules of `src/pkg` import each other, directly or through others.

The folder table of `test_layering_boundary.py` keeps the folders in order, but it allows any import inside one folder, so
two modules of a folder could still import each other. This test reads every module and finds the groups of modules that
reach one another (the strongly connected components of the import graph).

- A cycle through imports that run (anything outside an `if TYPE_CHECKING:` block, function bodies included) fails the test.
- A cycle that exists only through `TYPE_CHECKING` imports is allowed only where it is listed in `ANNOTATION_ONLY_CYCLES`.
  The list only shrinks: a new one fails, and a listed one that is gone fails until it is removed from the list.

Resolving an import to the module it names follows the package layout: a relative import from a module resolves from its
folder (from the folder itself for an `__init__`), an absolute `src.pkg` import from the package root, and `from x import
name` names the submodule `x.name` when there is one and the module `x` otherwise.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.meta

SRC_PKG = Path(__file__).resolve().parents[2] / "src" / "pkg"
ABSOLUTE_PREFIX = ("src", "pkg")

# Cycles that exist only through imports for annotations. Each is a group of modules, written as dotted paths below `src/pkg`.
# `semantic.*`: a `Symbol` names its `Scope` and a `Scope` holds its symbols, and `PackageResolver` takes and returns both. Callers use the
# full `Scope` through `symbol.scope`, so breaking the annotation imports would need protocols that copy most of `Scope`'s interface.
ANNOTATION_ONLY_CYCLES = frozenset(
    {frozenset({"semantic.symbol", "semantic.package_resolver", "semantic.scope"})}
)

Module = tuple[str, ...]


def _is_type_checking_test(test: ast.expr) -> bool:
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
    )


def _resolve(node: ast.ImportFrom, module: Module, is_init: bool) -> Module | None:
    if node.level:
        package = list(module) if is_init else list(module[:-1])
        up = node.level - 1
        if up > len(package):
            return None
        package = package[: len(package) - up]
        return tuple(package + (node.module.split(".") if node.module else []))
    segments = tuple((node.module or "").split("."))
    return segments[len(ABSOLUTE_PREFIX):] if segments[: len(ABSOLUTE_PREFIX)] == ABSOLUTE_PREFIX else None


def imports_of(source: str, module: Module, is_init: bool, known: set[Module]) -> tuple[set[Module], set[Module]]:
    """The modules `source` imports at runtime and the modules it imports only for annotations."""
    runtime: set[Module] = set()
    annotation: set[Module] = set()
    stack: list[tuple[ast.AST, bool]] = [(ast.parse(source), False)]
    while stack:
        node, in_block = stack.pop()
        for child in ast.iter_child_nodes(node):
            child_in_block = in_block
            if isinstance(node, ast.If):
                negated = isinstance(node.test, ast.UnaryOp) and isinstance(node.test.op, ast.Not)
                inner = node.test.operand if negated else node.test
                if _is_type_checking_test(inner):
                    child_in_block = in_block or ((child in node.body) != negated)
            targets: list[Module] = []
            if isinstance(child, ast.ImportFrom):
                base = _resolve(child, module, is_init)
                if base is not None:
                    for alias in child.names:
                        targets.append(base + (alias.name,) if base + (alias.name,) in known else base)
            elif isinstance(child, ast.Import):
                for alias in child.names:
                    segments = tuple(alias.name.split("."))
                    if segments[: len(ABSOLUTE_PREFIX)] == ABSOLUTE_PREFIX:
                        targets.append(segments[len(ABSOLUTE_PREFIX):])
            for target in targets:
                if target in known and target != module:
                    (annotation if child_in_block else runtime).add(target)
            stack.append((child, child_in_block))
    return runtime, annotation


def import_graph(sources: dict[Module, tuple[str, bool]]) -> tuple[dict[Module, set[Module]], dict[Module, set[Module]]]:
    """`{module: (source, is_init)}` -> (runtime edges, edges of runtime and annotation imports together)."""
    known = set(sources)
    runtime: dict[Module, set[Module]] = {}
    both: dict[Module, set[Module]] = {}
    for module, (source, is_init) in sources.items():
        run, annotation = imports_of(source, module, is_init, known)
        runtime[module] = run
        both[module] = run | annotation
    return runtime, both


def cycles(edges: dict[Module, set[Module]]) -> list[frozenset[Module]]:
    """The groups of two or more modules that reach one another (Tarjan, with an explicit stack: no recursion)."""
    index: dict[Module, int] = {}
    low: dict[Module, int] = {}
    on_stack: set[Module] = set()
    stack: list[Module] = []
    found: list[frozenset[Module]] = []
    counter = 0
    for root in sorted(edges):
        if root in index:
            continue
        index[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on_stack.add(root)
        work = [(root, iter(sorted(edges.get(root, ()))))]
        while work:
            vertex, targets = work[-1]
            advanced = False
            for target in targets:
                if target not in index:
                    index[target] = low[target] = counter
                    counter += 1
                    stack.append(target)
                    on_stack.add(target)
                    work.append((target, iter(sorted(edges.get(target, ())))))
                    advanced = True
                    break
                if target in on_stack:
                    low[vertex] = min(low[vertex], index[target])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[vertex])
            if low[vertex] == index[vertex]:
                group = []
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    group.append(member)
                    if member == vertex:
                        break
                if len(group) > 1:
                    found.append(frozenset(group))
    return found


def _package_sources() -> dict[Module, tuple[str, bool]]:
    sources: dict[Module, tuple[str, bool]] = {}
    for path in sorted(SRC_PKG.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        relative = path.relative_to(SRC_PKG).with_suffix("")
        is_init = relative.name == "__init__"
        module = tuple(relative.parts[:-1]) if is_init else tuple(relative.parts)
        sources[module] = (path.read_text(encoding="utf-8"), is_init)
    return sources


def _dotted(group: frozenset[Module]) -> frozenset[str]:
    return frozenset(".".join(module) or "(package root)" for module in group)


def test_no_modules_of_the_package_import_each_other_at_runtime() -> None:
    runtime, _ = import_graph(_package_sources())

    found = sorted(sorted(_dotted(group)) for group in cycles(runtime))

    assert not found, f"modules that import each other at runtime (move the shared code down a level): {found}"


def test_the_cycles_that_exist_only_for_annotations_are_the_listed_ones() -> None:
    runtime, both = import_graph(_package_sources())
    runtime_cycles = set(cycles(runtime))
    annotation_only = {_dotted(group) for group in cycles(both) if not any(group >= inner for inner in runtime_cycles)}

    assert annotation_only == set(ANNOTATION_ONLY_CYCLES), (
        "annotation-only cycles differ from ANNOTATION_ONLY_CYCLES (add none; remove one when it is gone): "
        f"new {sorted(map(sorted, annotation_only - ANNOTATION_ONLY_CYCLES))}, "
        f"gone {sorted(map(sorted, ANNOTATION_ONLY_CYCLES - annotation_only))}"
    )


def _graph(**modules: str) -> tuple[dict[Module, set[Module]], dict[Module, set[Module]]]:
    return import_graph({tuple(name.split("__")): (source, False) for name, source in modules.items()})


def test_two_modules_that_import_each_other_are_a_cycle() -> None:
    runtime, _ = _graph(a__one="from .two import X\n", a__two="from .one import Y\n")

    assert cycles(runtime) == [frozenset({("a", "one"), ("a", "two")})]


def test_a_cycle_through_three_modules_and_across_folders_is_found() -> None:
    runtime, _ = _graph(
        a__x="from ..b import y\n",
        b__y="from ..c import z\n",
        c__z="from src.pkg.a import x\n",
        c__other="X = 1\n",
    )

    assert [sorted(group) for group in cycles(runtime)] == [[("a", "x"), ("b", "y"), ("c", "z")]]


def test_a_chain_and_a_diamond_are_not_cycles() -> None:
    runtime, _ = _graph(
        top="from .left import L\nfrom .right import R\n",
        left="from .base import B\n",
        right="from .base import B\n",
        base="X = 1\n",
    )

    assert cycles(runtime) == []


def test_a_module_that_imports_itself_is_not_a_group_of_two() -> None:
    runtime, _ = _graph(a__one="from .one import X\n")

    assert cycles(runtime) == []


def test_an_import_under_type_checking_makes_an_annotation_only_cycle() -> None:
    runtime, both = _graph(
        a__one="from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from .two import X\n",
        a__two="from .one import Y\n",
    )

    assert cycles(runtime) == []
    assert cycles(both) == [frozenset({("a", "one"), ("a", "two")})]


def test_a_type_checking_block_is_found_by_its_shape_not_by_its_text() -> None:
    sources = {
        "typing.TYPE_CHECKING": "import typing\nif typing.TYPE_CHECKING:\n    from .two import X\n",
        "else of a block": "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    pass\nelse:\n    from .two import X\n",
        "not TYPE_CHECKING": "from typing import TYPE_CHECKING\nif not TYPE_CHECKING:\n    from .two import X\n",
        "a flag with a similar name": "NOT_TYPE_CHECKING = 1\nif NOT_TYPE_CHECKING:\n    from .two import X\n",
    }
    known = {("a", "one"), ("a", "two")}

    found = {
        name: "annotation" if imports_of(source, ("a", "one"), False, known)[1] else "runtime"
        for name, source in sources.items()
    }

    assert found == {
        "typing.TYPE_CHECKING": "annotation",
        "else of a block": "runtime",
        "not TYPE_CHECKING": "runtime",
        "a flag with a similar name": "runtime",
    }


def test_an_import_inside_a_function_counts_as_runtime() -> None:
    runtime, _ = _graph(
        a__one="def late():\n    from .two import X\n",
        a__two="from .one import Y\n",
    )

    assert len(cycles(runtime)) == 1


def test_a_package_init_imports_from_its_own_folder_and_a_submodule_from_its_folder() -> None:
    known = {("a",), ("a", "child"), ("a", "sibling")}

    init_runtime, _ = imports_of("from .child import X\n", ("a",), True, known)
    child_runtime, _ = imports_of("from . import sibling\nfrom .. import a\n", ("a", "child"), False, known)

    assert init_runtime == {("a", "child")}
    assert child_runtime == {("a", "sibling"), ("a",)}
