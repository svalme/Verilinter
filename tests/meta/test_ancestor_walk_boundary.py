"""Every walk up from a node is on a list, so a new one is added on purpose and not by habit.

A use that asks what encloses it by walking up from itself costs its depth, and in a long if / else-if chain that is
quadratic over the chain. The ancestor questions of the walk are answered once per context (`Context.nearest`, `collect`,
`collect_above`) and the branch signature once per node (`branch_exclusivity_signature(..., cache=...)`). A new walk
that starts again at the use brings the cost back.

Two kinds of site are listed per file:
1. a call of `iter_ancestors` or of `Context.enclosing` (the walk of the context chain);
2. a loop that climbs a parent (`x = x.parent`, `x = getattr(x, "parent", None)`, `x = x._parent`).

A site in a file that is not listed, or more sites than listed, fails here, and so does a list that is longer than the
code. Ask through `Context.nearest`, `collect` or `collect_above` when the question is asked per use. Add the file to the
list, with the reason, only when the walk runs once per construct and not once per use.

The status of a file says what is known about it:
- `owner`: the code that implements the memoized walks over contexts (`chain_value`, which does the same for a fact about a syntax node, climbs through a function and is not a site the scanner counts);
- `memoized`: a walk that runs behind a memo, once per node;
- `constant`: a walk that stops after a fixed number of steps (the rule asks for the parent vnode and takes the second item);
- `to fix`: a walk known to run per use, to be moved onto the context questions;
- `unclassified`: a walk that was there when the list was made, not yet read for whether it runs per use or once per
  construct. A status may move away from this one and may not move back to it."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.meta

SRC_PKG_DIR = Path(__file__).resolve().parents[2] / "src" / "pkg"
PARENT_ATTRIBUTES = {"parent", "_parent"}
WALK_METHODS = {"iter_ancestors", "enclosing"}
STATUSES = {"owner", "memoized", "constant", "to fix", "unclassified"}

# file -> (number of sites, status)
ANCESTOR_WALKS_BY_FILE: dict[str, tuple[int, str]] = {
    "walk/context.py": (7, "owner"),
    "parser/_syntax_queries/access.py": (3, "owner"),
    "rules/combinational_logic/no_nonblocking_comb.py": (1, "constant"),
    "classifiers/assignment_triggers.py": (1, "unclassified"),
    "classifiers/reset_uses.py": (3, "unclassified"),
    "parser/_syntax_queries/assignment_expression_position.py": (1, "unclassified"),
    "parser/_syntax_queries/declarators.py": (9, "unclassified"),
    "parser/_syntax_queries/enclosing_constructs.py": (1, "unclassified"),
    "parser/_syntax_queries/expressions/symbol_resolution.py": (1, "unclassified"),
    "parser/_syntax_queries/fsm.py": (2, "unclassified"),
    "parser/_syntax_queries/generate/blocks.py": (1, "unclassified"),
    "parser/_syntax_queries/implicit_net_positions.py": (1, "unclassified"),
    "parser/_syntax_queries/keywords_and_tokens.py": (5, "unclassified"),
    "parser/_syntax_queries/literals.py": (2, "unclassified"),
    "parser/_syntax_queries/loop_variables.py": (1, "unclassified"),
    "parser/_syntax_queries/loops.py": (1, "unclassified"),
    "parser/_syntax_queries/procedural/blocks.py": (2, "unclassified"),
    "parser/_syntax_queries/procedural/latch.py": (1, "unclassified"),
    "parser/_syntax_queries/procedural/sensitivity_and_reset.py": (1, "unclassified"),
    "parser/_syntax_queries/procedural/temporaries.py": (3, "unclassified"),
    "parser/_syntax_queries/storage_kind.py": (1, "unclassified"),
    "parser/_syntax_queries/structural_name_predicates.py": (1, "unclassified"),
    "parser/_syntax_queries/subroutines.py": (6, "unclassified"),
    "parser/_syntax_queries/write_regions.py": (1, "unclassified"),
    "resolvers/hierarchical_resolver.py": (1, "unclassified"),
    "rules/combinational_logic/read_before_write_rule.py": (1, "unclassified"),
    "semantic/scope.py": (1, "unclassified"),
}


def _is_parent_expression(node: ast.AST) -> bool:
    if isinstance(node, ast.Attribute) and node.attr in PARENT_ATTRIBUTES:
        return True
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "getattr"
        and len(node.args) >= 2
        and isinstance(node.args[1], ast.Constant)
        and node.args[1].value in PARENT_ATTRIBUTES
    )


def _assigns_parent(value: ast.AST) -> bool:
    """True for `x = x.parent` and for the tuple form `node, parent = parent, getattr(parent, "parent", None)`."""
    if isinstance(value, ast.Tuple):
        return any(_is_parent_expression(element) for element in value.elts)
    return _is_parent_expression(value)


class _WalkFinder(ast.NodeVisitor):
    """Counts the calls of a walk method and the loops (the innermost one) that assign a parent to a name."""

    def __init__(self) -> None:
        self.calls = 0
        self._loops: list[ast.AST] = []
        self._climbing: set[int] = set()

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Attribute) and node.func.attr in WALK_METHODS:
            self.calls += 1
        self.generic_visit(node)

    def _visit_loop(self, node: ast.AST) -> None:
        self._loops.append(node)
        self.generic_visit(node)
        self._loops.pop()

    visit_While = _visit_loop
    visit_For = _visit_loop

    def visit_Assign(self, node: ast.Assign) -> None:
        if self._loops and _assigns_parent(node.value):
            self._climbing.add(id(self._loops[-1]))
        self.generic_visit(node)

    @property
    def sites(self) -> int:
        return self.calls + len(self._climbing)


def count_walks(source: str) -> int:
    finder = _WalkFinder()
    finder.visit(ast.parse(source))
    return finder.sites


def _found_in_src() -> dict[str, int]:
    found = {}
    for path in sorted(SRC_PKG_DIR.rglob("*.py")):
        sites = count_walks(path.read_text(encoding="utf-8"))
        if sites:
            found[path.relative_to(SRC_PKG_DIR).as_posix()] = sites
    return found


def test_ancestor_walks_are_on_the_list() -> None:
    found = _found_in_src()
    listed = {name: count for name, (count, _status) in ANCESTOR_WALKS_BY_FILE.items()}

    unlisted = {name: count for name, count in found.items() if name not in listed}
    changed = {name: (listed[name], found[name]) for name in found if name in listed and listed[name] != found[name]}
    gone = sorted(name for name in listed if name not in found)

    assert not (unlisted or changed or gone), (
        "The walks up from a node in src/pkg changed. A question asked per use must go through Context.nearest, collect or "
        "collect_above; a walk that runs once per construct is added to "
        "ANCESTOR_WALKS_BY_FILE with its reason.\n"
        f"  in files not listed: {unlisted}\n  count changed (listed, found): {changed}\n  listed but without walks: {gone}"
    )


def test_every_listed_file_has_a_known_status() -> None:
    assert {status for _count, status in ANCESTOR_WALKS_BY_FILE.values()} <= STATUSES


def test_the_owners_and_the_memoized_walks_are_few() -> None:
    owners = [name for name, (_c, status) in ANCESTOR_WALKS_BY_FILE.items() if status in {"owner", "memoized"}]

    assert sorted(owners) == [
        "parser/_syntax_queries/access.py",
        "walk/context.py",
    ]


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("for a in ctx.iter_ancestors():\n    pass\n", 1),
        ("x = ctx.enclosing(lambda v: True)\n", 1),
        ("while node is not None:\n    node = node.parent\n", 1),
        ("while node is not None:\n    node = getattr(node, 'parent', None)\n", 1),
        ("while c is not None:\n    c = c._parent\n", 1),
        ("for s in items:\n    while t:\n        t = t.parent\n", 1),  # the innermost loop is counted once
        ("while a:\n    a = a.parent\nwhile b:\n    b = b.parent\n", 2),
        ("parent = node.parent\nname = parent.name\n", 0),  # a read of a parent outside a loop
        ("for child in node.children:\n    x = child.name\n", 0),
        ("text = 'ctx.iter_ancestors()'\n", 0),  # mentioned in a string
        ("def iter_ancestors(self):\n    yield self\n", 0),  # a definition is not a call
    ],
)
def test_the_scanner_finds_a_walk_and_only_a_walk(source: str, expected: int) -> None:
    assert count_walks(source) == expected
