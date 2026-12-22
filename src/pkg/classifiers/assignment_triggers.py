"""The assignments of a procedural block that trip the mixed-style and repeated-write rules, derived from each
assignment's `classify_assignment_style`."""
from __future__ import annotations

from ..parser.syntax_kinds import EXPRESSION_STATEMENT_KIND
from ..parser.types import SyntaxNode
from ..parser.traversal.visited_once import VisitedOnce
from ..caching.node_cache import NodeCacheLike
from ..parser.syntax import identifier_name, same_expression
from ..analysis.assignments.block_assignments import block_assignments
from .assignment_style import AssignmentStyle, classify_assignment_style
from ..parser.node_access import kind_of


def _enclosing_statement_parent(node: object) -> object:
    """Return the syntax parent of `node`'s nearest enclosing `ExpressionStatement`.

    Two nonblocking writes to the same target sharing this identity are direct
    siblings in the same straight-line statement list -- the second unconditionally
    overwrites the first, making the first dead. Two writes in different branches
    of the same `if`/`else`/`case` (or an unconditional default write followed by a
    *nested* conditional override, the standard "default assignment" idiom) get
    different parents here on purpose: `if`'s own body and its `ElseClause` are
    distinct nodes even though both hang off the same `ConditionalStatement`, and a
    conditionally-nested override's parent is the conditional, not the default
    write's own enclosing block. A node with no `ExpressionStatement` ancestor (shouldn't
    happen for an assignment used as a statement) gets a unique sentinel so it
    never spuriously matches another write.
    """
    if not isinstance(node, SyntaxNode):
        return object()
    stmt = node
    seen = VisitedOnce()
    while stmt is not None and kind_of(stmt) != EXPRESSION_STATEMENT_KIND and seen.first_time(stmt):
        stmt = getattr(stmt, "parent", None)
    if stmt is None:
        return object()
    return getattr(stmt, "parent", None)


def _is_repeated_sibling_write(
    seen: list[tuple[object, object]], parent: object, target: object
) -> bool:
    """True when an earlier write in `seen` (statement parent, target expression) came from the same
    statement parent and wrote the same target. `a[0] <= x; a[1] <= y;` writes different parts of `a`."""
    return any(parent is earlier_parent and same_expression(target, earlier_target) for earlier_parent, earlier_target in seen)


def procedural_block_assignment_triggers(
    block_raw: object,
    cache: NodeCacheLike | None = None,
) -> tuple[SyntaxNode | None, dict[str, SyntaxNode]]:
    """Compute `(mixed_assignment_trigger_node, multiple_nonblocking_write_trigger_nodes)` for a block
    from the block's assignments (`block_assignments`, found once for every consumer of the block).

    The mixed-style trigger is the first assignment whose blocking or non-blocking kind differs from the
    block's first assignment (a compound `x += y` is a blocking assignment); an assignment in a loop header
    is loop control and is not counted. The repeated-write
    triggers are `{target_name: second_write_node}` for a target written by two *direct-sibling*
    non-blocking assignments to the same reference -- see `_enclosing_statement_parent` for exactly what
    "sibling" excludes (mutually exclusive branches, and the unconditional-default-then-nested-override
    idiom), both deliberately not flagged since only the sibling case is definitely dead code rather
    than ordinary, correct RTL control flow.
    """
    if not isinstance(block_raw, SyntaxNode):
        return None, {}

    mix_trigger: SyntaxNode | None = None
    first_is_nonblocking: bool | None = None
    nb_triggers: dict[str, SyntaxNode] = {}
    seen_targets_by_name: dict[str, list[tuple[object, object]]] = {}

    for view in block_assignments(block_raw, cache).views:
        node = view.node
        style = classify_assignment_style(node)
        if not style.is_stated:
            continue
        is_nonblocking = style.value is AssignmentStyle.NONBLOCKING
        if first_is_nonblocking is None:
            first_is_nonblocking = is_nonblocking
        elif mix_trigger is None and is_nonblocking != first_is_nonblocking:
            mix_trigger = node

        if not is_nonblocking:
            continue
        parent = _enclosing_statement_parent(node)
        for leaf in view.leaves:
            name = identifier_name(leaf)
            if name is None:
                continue
            seen = seen_targets_by_name.setdefault(name, [])
            if name not in nb_triggers and _is_repeated_sibling_write(seen, parent, leaf):
                nb_triggers[name] = node
            seen.append((parent, leaf))

    return mix_trigger, nb_triggers
