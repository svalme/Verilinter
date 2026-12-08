"""Recursion that runs through several modules of `src/pkg` carries a guard on every function of the cycle.

`test_recursion_and_depth_hygiene.py` finds a function that reaches itself inside one module. Two modules can also
recurse through each other (`a.walk` calls `b.step`, `b.step` calls `a.walk`), and no single-module scan sees that.
This test builds one call graph over all modules and applies the same guard rule to every function in a cycle that
spans two or more modules: a guard decorator, or a compared `depth` parameter that every call inside the cycle advances.

A call is followed to another module when the callee is named through an import of the module:
- `from .b import step` then `step(...)`,
- `from . import b` (or `import src.pkg.x.b as b`) then `b.step(...)`,
- `from .b import Walker` then `Walker.run(...)`.
A method reached through an instance of another module's class (`obj.run()`) is not followed: the type of `obj` is not
known without running the code. The limit is the same one `test_recursion_and_depth_hygiene.py` has for callbacks.
"""
from __future__ import annotations

import ast

import pytest

from tests.meta.test_import_cycles import Module, _package_sources, _resolve, cycles
from tests.meta.test_recursion_and_depth_hygiene import (
    _Collector,
    _calls_to_known,
    _find_imported_symbols,
    _guard_record,
)

pytestmark = pytest.mark.meta

Node = tuple[Module, str, str]  # (module, enclosing class or "", function name)


def _bindings(tree: ast.AST, module: Module, is_init: bool, known: set[Module]) -> dict[str, tuple[str, Module, str]]:
    """Top-level import names: `("module", module, "")` for a module, `("name", module, name)` for a name of a module."""
    bound: dict[str, tuple[str, Module, str]] = {}
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.ImportFrom):
            base = _resolve(node, module, is_init)
            if base is None:
                continue
            for alias in node.names:
                local = alias.asname or alias.name
                if base + (alias.name,) in known:
                    bound[local] = ("module", base + (alias.name,), "")
                elif base in known:
                    bound[local] = ("name", base, alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                segments = tuple(alias.name.split("."))
                if alias.asname and segments[:2] == ("src", "pkg") and segments[2:] in known:
                    bound[alias.asname] = ("module", segments[2:], "")
    return bound


def _imported_target(func: ast.expr, bound: dict[str, tuple[str, Module, str]], functions: set[Node]) -> Node | None:
    """The function in another module that the callee expression names through an import, or None."""
    if isinstance(func, ast.Name) and func.id in bound and bound[func.id][0] == "name":
        _, module, name = bound[func.id]
        return (module, "", name) if (module, "", name) in functions else None
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id in bound:
        kind, module, name = bound[func.value.id]
        if kind == "module":
            return (module, "", func.attr) if (module, "", func.attr) in functions else None
        return (module, name, func.attr) if (module, name, func.attr) in functions else None
    return None


class _Graph:
    def __init__(self, sources: dict[Module, tuple[str, bool]]) -> None:
        known = set(sources)
        self.functions: dict[Node, ast.FunctionDef | ast.AsyncFunctionDef] = {}
        collected: dict[Module, tuple[ast.AST, list]] = {}
        for module, (source, _) in sources.items():
            tree = ast.parse(source)
            collector = _Collector()
            collector.visit(tree)
            collected[module] = (tree, collector.functions)
            for (cls, name), fn_node in collector.functions:
                self.functions[(module, cls or "", name)] = fn_node
        function_nodes = set(self.functions)
        self.calls: dict[Node, list[tuple[ast.Call, Node]]] = {}
        for module, (source, is_init) in sources.items():
            tree, functions = collected[module]
            local = {key for key, _ in functions}
            imported = _find_imported_symbols(tree)
            bound = _bindings(tree, module, is_init, known)
            for key, fn_node in functions:
                node = (module, key[0] or "", key[1])
                found = [(call, (module, t[0] or "", t[1])) for call, t in _calls_to_known(key, fn_node, local, imported)]
                for inner in ast.walk(fn_node):
                    if not isinstance(inner, ast.Call):
                        continue
                    callee = inner.func.value if isinstance(inner.func, ast.Attribute) and inner.func.attr == "descend" else inner.func
                    target = _imported_target(callee, bound, function_nodes)
                    if target is not None:
                        found.append((inner, target))
                self.calls[node] = found
        self.edges = {node: {target for _, target in found} for node, found in self.calls.items()}


def unguarded_cross_module_recursion(sources: dict[Module, tuple[str, bool]]) -> list[str]:
    """`file:line name` of every function in a call cycle spanning two or more modules that has no guard."""
    graph = _Graph(sources)
    problems: list[str] = []
    for group in cycles(graph.edges):
        if len({module for module, _, _ in group}) < 2:
            continue
        for node in sorted(group):
            module, cls, name = node
            path = "/".join(module) + ".py"
            fn_node = graph.functions[node]
            recursive = [call for call, target in graph.calls[node] if target in group]
            record = _guard_record(path, (cls or None, name), fn_node, recursive)
            if not record.has_guard_decorator and not record.has_depth_guard:
                problems.append(f"{record.file}:{record.line} {name}")
    return problems


def _sources(**modules: str) -> dict[Module, tuple[str, bool]]:
    return {tuple(name.split("__")): (source, False) for name, source in modules.items()}


def test_no_unguarded_recursion_runs_through_several_modules_of_the_package() -> None:
    problems = unguarded_cross_module_recursion(_package_sources())

    assert not problems, "recursion through several modules without a guard (add `@iterative` or a `depth` check): " + ", ".join(problems)


def test_two_modules_that_call_each_other_without_a_guard_are_found() -> None:
    sources = _sources(
        a__one="from .two import step\ndef walk(node):\n    return step(node)\n",
        a__two="from .one import walk\ndef step(node):\n    return walk(node)\n",
    )

    assert unguarded_cross_module_recursion(sources) == ["a/one.py:2 walk", "a/two.py:2 step"]


def test_a_guard_on_each_function_of_the_cycle_is_accepted_and_one_missing_guard_is_found() -> None:
    both = _sources(
        a__one="from .two import step\n@iterative\ndef walk(node):\n    return step(node)\n",
        a__two="from .one import walk\n@guarded_traversal\ndef step(node):\n    return walk(node)\n",
    )
    one = _sources(
        a__one="from .two import step\n@iterative\ndef walk(node):\n    return step(node)\n",
        a__two="from .one import walk\ndef step(node):\n    return walk(node)\n",
    )

    assert unguarded_cross_module_recursion(both) == []
    assert unguarded_cross_module_recursion(one) == ["a/two.py:2 step"]


def test_a_depth_guard_counts_when_every_call_in_the_cycle_advances_the_depth() -> None:
    advanced = _sources(
        a__one="from .two import step\ndef walk(node, depth=0):\n    if depth > 9:\n        return None\n    return step(node, depth + 1)\n",
        a__two="from .one import walk\ndef step(node, depth=0):\n    if depth > 9:\n        return None\n    return walk(node, depth + 1)\n",
    )
    not_advanced = _sources(
        a__one="from .two import step\ndef walk(node, depth=0):\n    if depth > 9:\n        return None\n    return step(node, depth)\n",
        a__two="from .one import walk\ndef step(node, depth=0):\n    if depth > 9:\n        return None\n    return walk(node, depth + 1)\n",
    )

    assert unguarded_cross_module_recursion(advanced) == []
    assert unguarded_cross_module_recursion(not_advanced) == ["a/one.py:2 walk"]


def test_calls_through_a_module_name_and_through_a_class_of_another_module_are_followed() -> None:
    through_module = _sources(
        a__one="from . import two\ndef walk(node):\n    return two.step(node)\n",
        a__two="from . import one\ndef step(node):\n    return one.walk(node)\n",
    )
    through_class = _sources(
        a__one="from .two import Stepper\ndef walk(node):\n    return Stepper.run(node)\n",
        a__two="from .one import walk\nclass Stepper:\n    def run(node):\n        return walk(node)\n",
    )

    assert unguarded_cross_module_recursion(through_module) == ["a/one.py:2 walk", "a/two.py:2 step"]
    assert unguarded_cross_module_recursion(through_class) == ["a/one.py:2 walk", "a/two.py:3 run"]


def test_a_cycle_through_three_modules_is_found() -> None:
    sources = _sources(
        a__one="from .two import b\ndef a(node):\n    return b(node)\n",
        a__two="from .three import c\ndef b(node):\n    return c(node)\n",
        a__three="from .one import a\ndef c(node):\n    return a(node)\n",
    )

    assert len(unguarded_cross_module_recursion(sources)) == 3


def test_calls_that_do_not_come_back_or_name_another_function_are_not_cycles() -> None:
    chain = _sources(
        a__one="from .two import step\ndef walk(node):\n    return step(node)\n",
        a__two="def step(node):\n    return node\n",
    )
    same_name = _sources(
        a__one="def walk(node):\n    return step(node)\ndef step(node):\n    return node\n",
        a__two="from .one import walk\ndef step(node):\n    return walk(node)\n",
    )
    other_module_function = _sources(
        a__one="from .two import step\ndef walk(node):\n    return step(node)\n",
        a__two="from .three import walk\ndef step(node):\n    return walk(node)\n",
        a__three="def walk(node):\n    return node\n",
    )

    assert unguarded_cross_module_recursion(chain) == []
    assert unguarded_cross_module_recursion(same_name) == []
    assert unguarded_cross_module_recursion(other_module_function) == []
