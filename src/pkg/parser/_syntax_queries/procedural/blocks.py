"""Walking a procedural block: the identifiers it reads and how deeply statements nest."""
from __future__ import annotations
from ....caching.tags import query_key

from collections.abc import Iterator
from ...syntax_kinds import (
    DATA_DECLARATION_KINDS,
    PARALLEL_BLOCK_STATEMENT_KIND,
    SCOPED_NAME_KIND,
    SEQUENTIAL_BLOCK_STATEMENT_KIND,
)
from ...traversal.preorder import preorder
from ...traversal.visited_once import VisitedOnce
from ...types import SyntaxNode
from ..shared import identifier_name
from .syntax_walks import iter_identifier_nodes, syntax_children
from ..node_kind_checks import (
    is_block_statement,
    is_case_statement,
    is_conditional_statement,
    is_identifier_name_node,
    is_procedural_block,
)
from ..conditional_shapes import is_else_if_continuation
from ...node_access import kind_of


_PROCEDURAL_NESTING_DEPTH_QUERY = query_key("procedural_nesting_depth", __name__)


def block_declares_names(raw: object) -> bool:
    """True for a `begin ... end` or `fork ... join` block that declares a variable of its own.

    Such a block is a namespace: `automatic int idx;` in two blocks names two variables."""
    if kind_of(raw) not in (SEQUENTIAL_BLOCK_STATEMENT_KIND, PARALLEL_BLOCK_STATEMENT_KIND):
        return False
    return any(kind_of(item) in DATA_DECLARATION_KINDS for item in getattr(raw, "items", ()))


def block_statement_label(raw: object) -> str | None:
    """The `: label` of a `begin` or `fork` block, or None when it has none."""
    if kind_of(raw) not in (SEQUENTIAL_BLOCK_STATEMENT_KIND, PARALLEL_BLOCK_STATEMENT_KIND):
        return None
    value = getattr(getattr(getattr(raw, "blockName", None), "name", None), "value", None)
    return value if isinstance(value, str) and value else None


def reference_path(node: object) -> str | None:
    """The reference a name expression writes, with its selects taken off: `clk` for `clk` and `clks[i]`,
    `bus.clk` for `bus.clk`, `pkg::clk` for `pkg::clk`, `buses.clk` for `buses[0].clk`. `None` when the expression
    is not a name or a qualified name. Two references name the same signal only when their paths are equal."""

    pieces: list[str] = []
    seen = VisitedOnce()
    current = node
    while kind_of(current) == SCOPED_NAME_KIND and seen.first_time(current):
        right = getattr(current, "right", None)
        name = identifier_name(right) if is_identifier_name_node(right) else None
        if name is None:
            return None
        pieces.append(name)
        pieces.append(str(getattr(current, "separator", "")).strip())
        current = getattr(current, "left", None)
    base = identifier_name(current) if is_identifier_name_node(current) else None
    if base is None:
        return None
    return base + "".join(reversed(pieces))


def enclosing_qualified_reference(node: object) -> tuple[str | None, bool] | None:
    """For a name that is a part of a qualified reference (`bus` or `rst_n` in `bus.rst_n`, `pkg` or `rst_n` in
    `pkg::rst_n`): the path of the whole reference (`None` when it is not a plain path) and whether `node` is its
    last name. `None` when `node` is not part of a qualified reference."""
    current = node
    seen = VisitedOnce()
    while kind_of(getattr(current, "parent", None)) == SCOPED_NAME_KIND and seen.first_time(current):
        current = current.parent
    if current is node:
        return None
    return reference_path(current), getattr(current, "right", None) is node


def referenced_signal_names(root: SyntaxNode) -> set[str]:
    """The signals `root` reads by name: each plain name, and each qualified reference as its whole path. A name
    that is a part of a qualified reference (`rst_n` in `bus.rst_n`) is not a plain name of its own."""
    names = {name for name, node in iter_identifier_nodes(root) if enclosing_qualified_reference(node) is None}
    names.update(qualified_reference_paths(root))
    return names


def signal_leaf(path: str) -> str:
    """The last name of a reference path from `reference_path`: `clk` for `bus.clk` and for `pkg::clk`."""
    dot, scope = path.rfind("."), path.rfind("::")
    if dot > scope:
        return path[dot + 1 :]
    return path[scope + 2 :] if scope >= 0 else path


def qualified_reference_paths(root: SyntaxNode) -> set[str]:
    """The paths of the qualified references (`bus.rst_n`, `pkg::rst`) in `root`, each as the whole reference."""
    paths: set[str] = set()
    for node in preorder(root, syntax_children):
        if kind_of(node) != SCOPED_NAME_KIND:
            continue
        parent = getattr(node, "parent", None)
        if kind_of(parent) == SCOPED_NAME_KIND and getattr(parent, "left", None) is node:
            continue
        path = reference_path(node)
        if path is not None:
            paths.add(path)
    return paths


def procedural_nesting_depth(ctx: "Context") -> int:
    """Count block/conditional/case-statement ancestors above the current
    position (an `else if` is another branch of its chain, not a level), back to (but not including) the nearest enclosing procedural
    block. The current node itself is excluded -- callers add 1 back in for
    it. Loop statements are deliberately not counted -- `DEEPLY_NESTED_BLOCK`
    only tracks begin/end and if/case nesting, not loop-body nesting.
    """
    return ctx.fold(_PROCEDURAL_NESTING_DEPTH_QUERY, _nesting_step, 0, include_self=False)


def _nesting_step(vnode: object, depth_above: int) -> int:
    """The nesting depth at a vnode, from the depth above it: it restarts at a procedural block and adds one for a block,
    a case statement and a conditional that is not the `else if` of another."""

    raw = vnode.raw  # type: ignore[attr-defined]
    if is_procedural_block(raw):
        return 0
    if is_conditional_statement(raw):
        return depth_above + (0 if is_else_if_continuation(raw) else 1)
    if is_block_statement(raw) or is_case_statement(raw):
        return depth_above + 1
    return depth_above
