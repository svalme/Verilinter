"""Recursion that a scan of one module cannot see carries a guard on every function of the cycle.

`test_recursion_and_depth_hygiene.py` finds a function that reaches itself through calls inside one module. This test
builds one call graph over all modules of `src/pkg` and finds the cycles that scan misses, then applies the same guard
rule to every function in them: a guard decorator, or a compared `depth` parameter that every call inside the cycle
advances. A cycle is reported when it spans two or more modules or when it needs one of the indirect links below.

Links followed:
- an imported function: `from .b import step` then `step(...)`, `from . import b` (or `import src.pkg.x.b as b`) then
  `b.step(...)`, and `from .b import Walker` then `Walker.run(...)`,
- a method of any object that is not an imported name (`hashlib.sha256(...)` is not a method of the package), when the method name belongs to exactly one class of the package, is not a dunder and is not a
  method of a builtin type (`obj.run()` reaches `Walker.run`; a name that two classes define is not followed, since the
  type of `obj` is not known without running the code),
- a constructor call: `Walker(...)` reaches the `__init__` and `__post_init__` of the class it builds,
- a function used as a value, not called: passed as an argument, stored, or listed in a module-level table (a dict, list
  or tuple at module level that names functions, or the same in a class body read as `self.TABLE`, `cls.TABLE` or
  `Walker.TABLE`), so that a function reading the table can reach every function in it.

A cycle through a function used as a value cannot show that its depth grows, so it needs a guard decorator.
Not followed: a method whose name two or more classes define (a forwarding method such as `SymbolTable.driver_kind`, which
calls `self._drivers.driver_kind(...)`, would look like recursion, and following every owner gave 14 false cycles of that
kind and no real one), `super().name(...)`, and a name that is rebound at run time.
"""
from __future__ import annotations

import ast
import builtins
from typing import NamedTuple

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
Binding = tuple[str, Module, str]  # ("module", module, "") or ("name", module, name)

BUILTIN_METHOD_NAMES = frozenset(
    name
    for kind in (dict, list, set, frozenset, tuple, str, bytes, int, float, object, type)
    for name in dir(kind)
) | frozenset(dir(builtins))


class Link(NamedTuple):
    call: ast.Call | None  # None for a function used as a value
    target: Node
    indirect: bool  # a method found by its name, a value or a table: not a plain call of a named function


def _bindings(tree: ast.AST, module: Module, is_init: bool, known: set[Module]) -> dict[str, Binding]:
    """Top-level import names: a module, or a name defined in a module."""
    bound: dict[str, Binding] = {}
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


def _imported_target(func: ast.expr, bound: dict[str, Binding], functions: set[Node]) -> Node | None:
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


def _module_tables(tree: ast.AST, module: Module, functions: set[Node], bound: dict[str, Binding]) -> dict[str, set[Node]]:
    """Module-level names bound to a value that names functions of the module: `TABLE = {"a": f, "b": g}`."""
    tables: dict[str, set[Node]] = {}
    for statement in ast.iter_child_nodes(tree):
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
            target, value = statement.targets[0], statement.value
        elif isinstance(statement, ast.AnnAssign) and statement.value is not None:
            target, value = statement.target, statement.value
        else:
            continue
        if not isinstance(target, ast.Name):
            continue
        names = [n.id for n in ast.walk(value) if isinstance(n, ast.Name)]
        named = {(module, "", name) for name in names} & functions
        named |= {(bound[name][1], "", bound[name][2]) for name in names if name in bound and bound[name][0] == "name"} & functions
        if named:
            tables[target.id] = named
    return tables


def _class_tables(tree: ast.AST, module: Module, functions: set[Node]) -> dict[tuple[str, str], set[Node]]:
    """`(class, attribute)` for a class-body name bound to a value that names functions: `HANDLERS = {"a": run}`."""
    tables: dict[tuple[str, str], set[Node]] = {}
    for definition in (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)):
        for statement in definition.body:
            if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
                target, value = statement.targets[0], statement.value
            elif isinstance(statement, ast.AnnAssign) and statement.value is not None:
                target, value = statement.target, statement.value
            else:
                continue
            if not isinstance(target, ast.Name):
                continue
            names = [n.id for n in ast.walk(value) if isinstance(n, ast.Name)]
            named = {(module, definition.name, name) for name in names} | {(module, "", name) for name in names}
            named &= functions
            if named:
                tables[(definition.name, target.id)] = named
    return tables


def _constructor_targets(callee: ast.expr, module: Module, bound: dict[str, Binding], functions: set[Node]) -> list[Node]:
    """The `__init__` and `__post_init__` of the class that `Name(...)` or `module.Name(...)` constructs."""
    classes: list[tuple[Module, str]] = []
    if isinstance(callee, ast.Name):
        classes.append((module, callee.id))
        if callee.id in bound and bound[callee.id][0] == "name":
            classes.append((bound[callee.id][1], bound[callee.id][2]))
    elif isinstance(callee, ast.Attribute) and isinstance(callee.value, ast.Name) and callee.value.id in bound:
        if bound[callee.value.id][0] == "module":
            classes.append((bound[callee.value.id][1], callee.attr))
    return [(m, c, init) for m, c in classes for init in ("__init__", "__post_init__") if (m, c, init) in functions]


def _is_super_call(expr: ast.expr) -> bool:
    return isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id == "super"


def _parameters(fn_node: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
    arguments = fn_node.args
    names = [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs, arguments.vararg, arguments.kwarg]
    return {argument.arg for argument in names if argument is not None}


def _table_names(name: str, module: Module, bound: dict[str, Binding]) -> list[tuple[Module, str]]:
    """Where a name read in `module` may be a table: the module itself, and the module it was imported from."""
    found = [(module, name)]
    if name in bound and bound[name][0] == "name":
        found.append((bound[name][1], bound[name][2]))
    return found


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
        tables = {
            module: _module_tables(tree, module, function_nodes, _bindings(tree, module, sources[module][1], known))
            for module, (tree, _) in collected.items()
        }
        class_tables = {module: _class_tables(tree, module, function_nodes) for module, (tree, _) in collected.items()}
        owners: dict[str, set[Node]] = {}
        for node in function_nodes:
            if node[1] and not node[2].startswith("__") and node[2] not in BUILTIN_METHOD_NAMES:
                owners.setdefault(node[2], set()).add(node)
        self.calls: dict[Node, list[Link]] = {}
        for module, (source, is_init) in sources.items():
            tree, functions = collected[module]
            local = {key for key, _ in functions}
            imported = _find_imported_symbols(tree)
            bound = _bindings(tree, module, is_init, known)
            for key, fn_node in functions:
                node = (module, key[0] or "", key[1])
                found = [
                    Link(call, (module, t[0] or "", t[1]), False) for call, t in _calls_to_known(key, fn_node, local, imported)
                ]
                called = set()
                for inner in ast.walk(fn_node):
                    if not isinstance(inner, ast.Call):
                        continue
                    called.add(id(inner.func))
                    callee = inner.func.value if isinstance(inner.func, ast.Attribute) and inner.func.attr == "descend" else inner.func
                    target = _imported_target(callee, bound, function_nodes)
                    if target is not None:
                        found.append(Link(inner, target, False))
                    elif isinstance(callee, ast.Attribute) and not _is_super_call(callee.value) and not (
                        isinstance(callee.value, ast.Name) and callee.value.id in ("self", "cls", *bound, *imported)
                    ):
                        owner = owners.get(callee.attr, set())
                        if len(owner) == 1:
                            found.append(Link(inner, next(iter(owner)), True))
                    found.extend(
                        Link(inner, target, True)
                        for target in _constructor_targets(inner.func, module, bound, function_nodes)
                    )
                parameters = _parameters(fn_node)
                for inner in (n for statement in fn_node.body for n in ast.walk(statement)):
                    if not isinstance(inner, ast.Name) or not isinstance(inner.ctx, ast.Load) or id(inner) in called:
                        continue
                    if inner.id in parameters:
                        continue
                    for table_owner, table_name in _table_names(inner.id, module, bound):
                        found.extend(Link(None, target, True) for target in tables.get(table_owner, {}).get(table_name, ()))
                    value = (module, "", inner.id) if (module, "", inner.id) in function_nodes else None
                    if value is None and inner.id in bound and bound[inner.id][0] == "name":
                        candidate = (bound[inner.id][1], "", bound[inner.id][2])
                        value = candidate if candidate in function_nodes else None
                    if value is not None:
                        found.append(Link(None, value, True))
                for inner in (n for statement in fn_node.body for n in ast.walk(statement)):
                    if isinstance(inner, ast.Attribute) and isinstance(inner.value, ast.Name):
                        reads = [(module, key[0] if inner.value.id in ("self", "cls") else inner.value.id)]
                        if inner.value.id in bound and bound[inner.value.id][0] == "name":
                            reads.append((bound[inner.value.id][1], bound[inner.value.id][2]))
                        for table_module, owner_class in reads:
                            named = class_tables.get(table_module, {}).get((owner_class or "", inner.attr), ())
                            found.extend(Link(None, target, True) for target in named)
                self.calls[node] = found
        self.edges = {node: {link.target for link in found} for node, found in self.calls.items()}


def unguarded_indirect_recursion(sources: dict[Module, tuple[str, bool]]) -> list[str]:
    """`file:line name` of every function in a call cycle a one-module scan misses that has no guard."""
    graph = _Graph(sources)
    groups = [set(group) for group in cycles(graph.edges)]
    groups += [{node} for node, links in graph.calls.items() if any(link.target == node and link.indirect for link in links)]
    problems: list[str] = []
    for group in groups:
        within = [link for node in group for link in graph.calls[node] if link.target in group]
        if len({module for module, _, _ in group}) < 2 and not any(link.indirect for link in within):
            continue
        for node in sorted(group):
            module, cls, name = node
            path = "/".join(module) + ".py"
            recursive = [link for link in graph.calls[node] if link.target in group]
            record = _guard_record(path, (cls or None, name), graph.functions[node], [l.call for l in recursive if l.call])
            value_used = any(link.call is None for link in recursive)
            if not record.has_guard_decorator and (value_used or not record.has_depth_guard):
                problems.append(f"{record.file}:{record.line} {name}")
    return problems


def _sources(**modules: str) -> dict[Module, tuple[str, bool]]:
    return {tuple(name.split("__")): (source, False) for name, source in modules.items()}


def test_no_unguarded_recursion_runs_through_several_modules_of_the_package() -> None:
    problems = unguarded_indirect_recursion(_package_sources())

    assert not problems, "recursion through several modules without a guard (add `@iterative` or a `depth` check): " + ", ".join(problems)


def test_two_modules_that_call_each_other_without_a_guard_are_found() -> None:
    sources = _sources(
        a__one="from .two import step\ndef walk(node):\n    return step(node)\n",
        a__two="from .one import walk\ndef step(node):\n    return walk(node)\n",
    )

    assert unguarded_indirect_recursion(sources) == ["a/one.py:2 walk", "a/two.py:2 step"]


def test_a_guard_on_each_function_of_the_cycle_is_accepted_and_one_missing_guard_is_found() -> None:
    both = _sources(
        a__one="from .two import step\n@iterative\ndef walk(node):\n    return step(node)\n",
        a__two="from .one import walk\n@guarded_traversal\ndef step(node):\n    return walk(node)\n",
    )
    one = _sources(
        a__one="from .two import step\n@iterative\ndef walk(node):\n    return step(node)\n",
        a__two="from .one import walk\ndef step(node):\n    return walk(node)\n",
    )

    assert unguarded_indirect_recursion(both) == []
    assert unguarded_indirect_recursion(one) == ["a/two.py:2 step"]


def test_a_depth_guard_counts_when_every_call_in_the_cycle_advances_the_depth() -> None:
    advanced = _sources(
        a__one="from .two import step\ndef walk(node, depth=0):\n    if depth > 9:\n        return None\n    return step(node, depth + 1)\n",
        a__two="from .one import walk\ndef step(node, depth=0):\n    if depth > 9:\n        return None\n    return walk(node, depth + 1)\n",
    )
    not_advanced = _sources(
        a__one="from .two import step\ndef walk(node, depth=0):\n    if depth > 9:\n        return None\n    return step(node, depth)\n",
        a__two="from .one import walk\ndef step(node, depth=0):\n    if depth > 9:\n        return None\n    return walk(node, depth + 1)\n",
    )

    assert unguarded_indirect_recursion(advanced) == []
    assert unguarded_indirect_recursion(not_advanced) == ["a/one.py:2 walk"]


def test_calls_through_a_module_name_and_through_a_class_of_another_module_are_followed() -> None:
    through_module = _sources(
        a__one="from . import two\ndef walk(node):\n    return two.step(node)\n",
        a__two="from . import one\ndef step(node):\n    return one.walk(node)\n",
    )
    through_class = _sources(
        a__one="from .two import Stepper\ndef walk(node):\n    return Stepper.run(node)\n",
        a__two="from .one import walk\nclass Stepper:\n    def run(node):\n        return walk(node)\n",
    )

    assert unguarded_indirect_recursion(through_module) == ["a/one.py:2 walk", "a/two.py:2 step"]
    assert unguarded_indirect_recursion(through_class) == ["a/one.py:2 walk", "a/two.py:3 run"]


def test_a_cycle_through_three_modules_is_found() -> None:
    sources = _sources(
        a__one="from .two import b\ndef a(node):\n    return b(node)\n",
        a__two="from .three import c\ndef b(node):\n    return c(node)\n",
        a__three="from .one import a\ndef c(node):\n    return a(node)\n",
    )

    assert len(unguarded_indirect_recursion(sources)) == 3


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

    assert unguarded_indirect_recursion(chain) == []
    assert unguarded_indirect_recursion(same_name) == []
    assert unguarded_indirect_recursion(other_module_function) == []


def test_a_method_found_by_a_name_that_one_class_defines_is_followed_across_modules_and_inside_one() -> None:
    across = _sources(
        a__one="def walk(node, other):\n    return other.run(node)\n",
        a__two="from .one import walk\nclass Stepper:\n    def run(self, node):\n        return walk(node, self)\n",
    )
    inside = _sources(
        a__one=(
            "class Walker:\n    def run(self, node, other):\n        return other.step(node)\n"
            "class Stepper:\n    def step(self, node):\n        return Walker().run(node, self)\n"
        ),
    )

    assert unguarded_indirect_recursion(across) == ["a/one.py:1 walk", "a/two.py:3 run"]
    assert unguarded_indirect_recursion(inside) == ["a/one.py:5 step", "a/one.py:2 run"]


def test_a_method_name_that_two_classes_define_or_an_imported_receiver_or_a_builtin_name_is_not_followed() -> None:
    two_owners = _sources(
        a__one="def walk(node, other):\n    return other.run(node)\n",
        a__two="from .one import walk\nclass A:\n    def run(self, node):\n        return walk(node, self)\nclass B:\n    def run(self, node):\n        return node\n",
    )
    imported_receiver = _sources(
        a__one="import hashlib\ndef walk(node):\n    return hashlib.sha256(node)\n",
        a__two="from .one import walk\nclass Cache:\n    def sha256(self, node):\n        return walk(node)\n",
    )
    builtin_name = _sources(
        a__one="def walk(node, table):\n    return table.get(node)\n",
        a__two="from .one import walk\nclass Cache:\n    def get(self, node):\n        return walk(node, {})\n",
    )

    assert unguarded_indirect_recursion(two_owners) == []
    assert unguarded_indirect_recursion(imported_receiver) == []
    assert unguarded_indirect_recursion(builtin_name) == []


def test_a_function_passed_as_a_value_is_a_link_and_a_depth_guard_does_not_cover_it() -> None:
    unguarded = _sources(
        a__one="def walk(node, apply):\n    return apply(node)\ndef start(node):\n    return walk(node, start)\n",
    )
    depth = _sources(
        a__one=(
            "def walk(node, apply, depth=0):\n    if depth > 9:\n        return None\n    return apply(node, depth + 1)\n"
            "def start(node, depth=0):\n    if depth > 9:\n        return None\n    return walk(node, start, depth + 1)\n"
        ),
    )
    decorated = _sources(
        a__one="def walk(node, apply):\n    return apply(node)\n@iterative\ndef start(node):\n    return walk(node, start)\n",
    )

    assert unguarded_indirect_recursion(unguarded) == ["a/one.py:3 start"]
    assert unguarded_indirect_recursion(depth) == ["a/one.py:5 start"]
    assert unguarded_indirect_recursion(decorated) == []


def test_a_function_listed_in_a_module_table_is_reached_by_a_function_that_reads_the_table() -> None:
    local = _sources(
        a__one="TABLE = {'x': leaf}\ndef leaf(node):\n    return run(node)\ndef run(node):\n    return TABLE['x'](node)\n",
    )
    imported = _sources(
        a__one="from .two import leaf\nTABLE = {'x': leaf}\ndef run(node):\n    return TABLE['x'](node)\n",
        a__two="from .three import TABLE\ndef leaf(node):\n    return TABLE['x'](node)\n",
        a__three="from .two import leaf\nTABLE = [leaf]\n",
    )

    assert unguarded_indirect_recursion(local) == ["a/one.py:2 leaf", "a/one.py:4 run"]
    assert unguarded_indirect_recursion(imported) == ["a/two.py:2 leaf"]


def test_a_parameter_with_the_name_of_a_function_and_an_unused_function_name_are_not_links() -> None:
    sources = _sources(
        a__one="def start(node):\n    return walk(node, node)\ndef walk(node, start):\n    return start\n",
        a__two="def walk(node):\n    return node\nHELPER = walk\n",
    )

    assert unguarded_indirect_recursion(sources) == []


def test_a_constructor_call_reaches_the_init_and_the_post_init_of_the_class() -> None:
    inside = _sources(
        a__one="def build(node):\n    return Node(node)\nclass Node:\n    def __init__(self, node):\n        build(node)\n",
    )
    across = _sources(
        a__one="from .two import Node\ndef build(node):\n    return Node(node)\n",
        a__two="from . import one\nclass Node:\n    def __post_init__(self):\n        one.build(self)\n",
    )
    itself = _sources(a__one="class Node:\n    def __init__(self, node):\n        Node(node)\n")

    assert unguarded_indirect_recursion(inside) == ["a/one.py:1 build", "a/one.py:4 __init__"]
    assert unguarded_indirect_recursion(across) == ["a/one.py:2 build", "a/two.py:3 __post_init__"]
    assert unguarded_indirect_recursion(itself) == ["a/one.py:2 __init__"]


def test_a_constructor_of_a_class_that_calls_nothing_back_is_not_a_cycle() -> None:
    sources = _sources(
        a__one="from .two import Node\ndef build(node):\n    return Node(node)\n",
        a__two="class Node:\n    def __init__(self, node):\n        self.node = node\n",
    )

    assert unguarded_indirect_recursion(sources) == []


def test_a_function_in_a_class_level_table_is_reached_by_a_method_that_reads_the_table() -> None:
    inside = _sources(
        a__one=(
            "class Walker:\n    def leaf(self, node):\n        return self.run(node)\n    TABLE = {'x': leaf}\n"
            "    def run(self, node):\n        return self.TABLE['x'](self, node)\n"
        ),
    )
    across = _sources(
        a__one="from .two import Walker\ndef run(node):\n    return Walker.TABLE['x'](node)\n",
        a__two="from .one import run\ndef leaf(node):\n    return run(node)\nclass Walker:\n    TABLE = {'x': leaf}\n",
    )
    no_read = _sources(
        a__one="class Walker:\n    def leaf(self, node):\n        return self.run(node)\n    TABLE = {'x': leaf}\n    def run(self, node):\n        return node\n",
    )

    assert unguarded_indirect_recursion(inside) == ["a/one.py:2 leaf", "a/one.py:5 run"]
    assert unguarded_indirect_recursion(across) == ["a/one.py:2 run", "a/two.py:2 leaf"]
    assert unguarded_indirect_recursion(no_read) == []


def test_a_call_through_super_is_not_followed_to_a_method_of_the_same_name() -> None:
    sources = _sources(
        a__one="class Sub(Base):\n    def run(self, node):\n        return super().run(node)\n",
    )

    assert unguarded_indirect_recursion(sources) == []
