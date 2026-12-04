from ..syntax_kinds import (
    ALWAYS_COMB_BLOCK_KIND,
    ELEMENT_SELECT_KIND,
    FOR_LOOP_STATEMENT_KIND,
    NONBLOCKING_ASSIGNMENT_KIND,
)
from ..traversal.preorder import preorder
from ..traversal.visited_once import VisitedOnce
from ..types import SyntaxNode, ProceduralBlockNode
from .expressions.width_estimators import simple_expression_width_and_signed
from .shared import identifier_name
from .node_kind_checks import is_identifier_name_node
from collections.abc import Iterator
from .procedural.syntax_walks import node_syntax_children, syntax_children


def contains_descendant(root: SyntaxNode, target: SyntaxNode) -> bool:
    return any(node is target for node in preorder(root, syntax_children))


def assignment_left(raw: object) -> SyntaxNode | None:
    from ..syntax_queries import is_assignment_expression

    if not is_assignment_expression(raw):
        return None
    left = getattr(raw, "left", None)
    return left if isinstance(left, SyntaxNode) else None


def binary_operands(raw: object) -> tuple[SyntaxNode, SyntaxNode] | None:
    """Return `(left, right)` for any binary-expression-shaped node -- shift,
    divide, and mod expressions all share this plain `.left`/`.right` shape --
    else `None`."""
    left = getattr(raw, "left", None)
    right = getattr(raw, "right", None)
    if isinstance(left, SyntaxNode) and isinstance(right, SyntaxNode):
        return left, right
    return None


def unary_write_operand(raw: object) -> SyntaxNode | None:
    from ..syntax_queries import is_read_write_unary_expression

    if not is_read_write_unary_expression(raw):
        return None
    operand = getattr(raw, "operand", None)
    return operand if isinstance(operand, SyntaxNode) else None


def _selectors_containing_identifier(raw: object, raw_identifier: SyntaxNode) -> bool:
    """True when `raw_identifier` sits inside a select of `raw` or of a node on the way down to it."""
    seen = VisitedOnce()
    current = raw
    while isinstance(current, SyntaxNode) and seen.first_time(current):
        selectors = getattr(current, "selectors", None)
        if selectors is not None:
            for selector in selectors:
                if isinstance(selector, SyntaxNode) and contains_descendant(selector, raw_identifier):
                    return True

        select = getattr(current, "select", None)
        if select is not None and isinstance(select, SyntaxNode) and contains_descendant(select, raw_identifier):
            return True

        if getattr(current, "kind", None) == ELEMENT_SELECT_KIND:
            return contains_descendant(current, raw_identifier)

        # the identifier is in one child at most, so the search continues in that child
        current = next((child for child in syntax_children(current) if contains_descendant(child, raw_identifier)), None)
    return False


# An ancestor that can decide how an identifier is accessed: its raw node, the raw node just below it on the way down to
# the identifier, the left side when it is an assignment, and the operand when it is a read-write unary expression.
_WriteAnchor = tuple[object, object, "SyntaxNode | None", "SyntaxNode | None"]


def _access_modes_from_anchors(anchors: list[_WriteAnchor], raw_identifier: SyntaxNode) -> tuple[bool, bool]:
    from ..syntax_queries import is_read_write_assignment_expression

    for ancestor, next_node, left, operand in anchors:
        if left is not None:
            right = getattr(ancestor, "right", None)
            if next_node is right and right is not left:
                continue
            if next_node is left or contains_descendant(left, raw_identifier):
                if _selectors_containing_identifier(left, raw_identifier):
                    return True, False
                if is_read_write_assignment_expression(ancestor):
                    return True, True
                return False, True

        if operand is not None and contains_descendant(operand, raw_identifier):
            return True, True

    return True, False


def _identifier_access_modes_over_ancestors(
    raw_ancestors: list[object], raw_identifier: SyntaxNode
) -> tuple[bool, bool]:
    anchors: list[_WriteAnchor] = []
    for idx, ancestor in enumerate(raw_ancestors):
        left = assignment_left(ancestor)
        operand = unary_write_operand(ancestor)
        if left is not None or operand is not None:
            anchors.append((ancestor, raw_ancestors[idx - 1] if idx > 0 else raw_identifier, left, operand))
    return _access_modes_from_anchors(anchors, raw_identifier)


def _write_anchor(ancestor: "BaseVNode", child: "BaseVNode") -> _WriteAnchor | None:
    """The anchor of an ancestor vnode, or None when it is neither an assignment nor a read-write unary expression."""
    left = assignment_left(ancestor.raw)
    operand = unary_write_operand(ancestor.raw)
    if left is None and operand is None:
        return None
    return ancestor.raw, child.raw, left, operand


def identifier_access_modes(ctx: "Context", raw_identifier: SyntaxNode) -> tuple[bool, bool]:
    """How the identifier is accessed, from the ancestors that can decide it. Each context keeps the anchors above it, so
    an identifier under a long chain of branches looks at the few ancestors that are assignments or unary writes and
    not at every ancestor up to the root."""
    anchors: list[_WriteAnchor] = []
    own = next(ctx.iter_ancestors(), None)
    if own is not None:
        left, operand = assignment_left(own.raw), unary_write_operand(own.raw)
        if left is not None or operand is not None:
            anchors.append((own.raw, raw_identifier, left, operand))
    anchors.extend(ctx.collect_above("write_anchors", _write_anchor))  # type: ignore[arg-type]
    return _access_modes_from_anchors(anchors, raw_identifier)


def syntax_identifier_access_modes(raw_identifier: SyntaxNode) -> tuple[bool, bool]:
    """`(reads, writes)` of an identifier occurrence, from its syntax ancestors alone."""
    ancestors: list[object] = []
    current = getattr(raw_identifier, "parent", None)
    seen = VisitedOnce()
    while current is not None and seen.first_time(current):
        ancestors.append(current)
        current = getattr(current, "parent", None)
    return _identifier_access_modes_over_ancestors(ancestors, raw_identifier)


def is_nonblocking_assignment_node(raw: object) -> bool:
    return getattr(raw, "kind", None) == NONBLOCKING_ASSIGNMENT_KIND


def is_in_for_loop_header(raw: object, ctx: "Context") -> bool:
    """True if `raw` sits in the init/stop/iteration clauses of its nearest
    enclosing `for` loop, not in the loop's body statement."""
    for ancestor in ctx.iter_ancestors():
        if getattr(ancestor.raw, "kind", None) != FOR_LOOP_STATEMENT_KIND:
            continue
        statement = getattr(ancestor.raw, "statement", None)
        if statement is None:
            return False
        s_range = getattr(statement, "sourceRange", None) or getattr(statement, "range", None)
        n_range = getattr(raw, "range", None) or getattr(raw, "sourceRange", None)
        if not (s_range and n_range):
            return False
        return not (
            n_range.start.offset >= s_range.start.offset
            and n_range.end.offset <= s_range.end.offset
        )
    return False


def identifier_is_assignment_lhs(ctx: "Context", raw_identifier: SyntaxNode) -> bool:
    _read, write = identifier_access_modes(ctx, raw_identifier)
    return write


def assignment_right(raw: object) -> SyntaxNode | None:
    from ..syntax_queries import is_assignment_expression

    if not is_assignment_expression(raw):
        return None
    right = getattr(raw, "right", None)
    return right if isinstance(right, SyntaxNode) else None


# Re-exported from .width_estimators for backward compatibility
__all_expressions = [simple_expression_width_and_signed]


def iter_identifier_reads(root: SyntaxNode) -> Iterator[tuple[str, SyntaxNode]]:
    """Yield (name, raw_node) for every read-access identifier under `root`, in document
    order. Does not descend into a nested procedural block."""

    if not isinstance(root, SyntaxNode):
        return

    ancestors: list[object] = []  # the nodes from `root` down to the parent of the one being looked at
    pending: list[tuple[SyntaxNode, int]] = [(root, 0)]
    seen = VisitedOnce()
    while pending:
        node, depth = pending.pop()
        if not seen.first_time(node):
            continue
        del ancestors[depth:]
        if is_identifier_name_node(node):
            name = identifier_name(node)
            if name:
                is_read, _is_write = _identifier_access_modes_over_ancestors(ancestors, node)
                if is_read:
                    yield name, node
        ancestors.append(node)
        children = [child for child in node_syntax_children(node) if not isinstance(child, ProceduralBlockNode)]
        pending.extend((child, depth + 1) for child in reversed(children))
