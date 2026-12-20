from ..syntax_kinds import (
    ALWAYS_COMB_BLOCK_KIND,
    ELEMENT_SELECT_KIND,
    FOR_LOOP_STATEMENT_KIND,
    MODULE_DECLARATION_KIND,
    NONBLOCKING_ASSIGNMENT_KIND,
)
from ..traversal.preorder import preorder
from ..traversal.visited_once import VisitedOnce
from ..types import SyntaxNode, ProceduralBlockNode
from ...caching.tags import cache_tag
from .node_chain import chain_value
from .shared import identifier_name
from .node_kind_checks import (
    is_procedural_block,
    is_identifier_name_node,
    is_assignment_expression,
    is_read_write_assignment_expression,
    is_read_write_unary_expression,
)
from collections.abc import Iterable, Iterator
from .procedural.syntax_walks import node_syntax_children, syntax_children
from ..node_access import kind_of


def contains_descendant(root: SyntaxNode, target: SyntaxNode) -> bool:
    return any(node is target for node in preorder(root, syntax_children))


def assignment_left(raw: object) -> SyntaxNode | None:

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

        if kind_of(current) == ELEMENT_SELECT_KIND:
            return contains_descendant(current, raw_identifier)

        # the identifier is in one child at most, so the search continues in that child
        current = next((child for child in syntax_children(current) if contains_descendant(child, raw_identifier)), None)
    return False


# An ancestor that can decide how an identifier is accessed: its raw node, the raw node just below it on the way down to
# the identifier, the left side when it is an assignment, and the operand when it is a read-write unary expression.
_WriteAnchor = tuple[object, object, "SyntaxNode | None", "SyntaxNode | None"]


def _access_modes_from_anchors(anchors: Iterable[_WriteAnchor], raw_identifier: SyntaxNode) -> tuple[bool, bool]:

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


_ANCHORS_ABOVE_TAG = cache_tag("write_anchors_above", __name__)
_PROCEDURAL_BLOCK_ABOVE_TAG = cache_tag("procedural_block_above", __name__)

# The anchors above a node as a linked list, innermost first: `(anchor, rest)` or None when there are none.
_AnchorsAbove = "tuple[_WriteAnchor, object] | None"


def _anchors_above_step(child: object, above: object, anchors: _AnchorsAbove) -> _AnchorsAbove:
    left, operand = assignment_left(above), unary_write_operand(above)
    if left is None and operand is None:
        return anchors
    return (above, child, left, operand), anchors  # type: ignore[return-value]


def syntax_identifier_access_modes(raw_identifier: SyntaxNode, cache: object | None = None) -> tuple[bool, bool]:
    """`(reads, writes)` of an identifier occurrence, from its syntax ancestors alone. With `cache` (the module cache,
    or a context that holds one) each node keeps the anchors above it, so the occurrences of one module look at the few
    ancestors that are assignments or unary writes and share the climb to the root."""
    chain = chain_value(raw_identifier, cache, _ANCHORS_ABOVE_TAG, lambda _last: None, _anchors_above_step)

    def anchors() -> Iterator[_WriteAnchor]:
        link = chain
        while link is not None:
            yield link[0]  # type: ignore[index]
            link = link[1]  # type: ignore[index]

    return _access_modes_from_anchors(anchors(), raw_identifier)


def syntax_enclosing_procedural_block(raw: object, cache: object | None = None) -> object | None:
    """The nearest procedural block above `raw`, or None. With `cache` each node keeps its answer, so a use under a
    deep nest does not climb to the root again."""

    def step(_child: object, above: object, block: object | None) -> object | None:
        return above if is_procedural_block(above) else block

    return chain_value(raw, cache, _PROCEDURAL_BLOCK_ABOVE_TAG, lambda _last: None, step)


_MODULE_ABOVE_TAG = cache_tag("module_above", __name__)


def syntax_enclosing_module(raw: object, cache: object | None = None) -> object | None:
    """The nearest module declaration above `raw`, or None. With `cache` each node keeps its answer, so the blocks of
    one module share the climb."""

    def step(_child: object, above: object, module: object | None) -> object | None:
        return above if kind_of(above) == MODULE_DECLARATION_KIND else module

    return chain_value(raw, cache, _MODULE_ABOVE_TAG, lambda _last: None, step)


def is_nonblocking_assignment_node(raw: object) -> bool:
    return kind_of(raw) == NONBLOCKING_ASSIGNMENT_KIND


_FOR_LOOP_HEADER_TAG = cache_tag("in_for_loop_header", __name__)


def syntax_in_for_loop_header(raw: object, cache: object | None = None) -> bool:
    """True if `raw` sits in the init/stop/iteration clauses of its nearest enclosing `for` loop, not in the loop's
    body statement. The side is told by which child of the loop the node hangs from. With `cache` (the module cache,
    or a context that holds one) each node keeps its answer, so the assignments of a deep nest share the climb."""

    def step(child: object, above: object, in_header: bool) -> bool:
        if kind_of(above) == FOR_LOOP_STATEMENT_KIND:
            return child is not getattr(above, "statement", None)
        return in_header

    return chain_value(raw, cache, _FOR_LOOP_HEADER_TAG, lambda _last: False, step)


def is_in_for_loop_header(raw: object, ctx: "Context") -> bool:
    """True if `raw` sits in the init/stop/iteration clauses of its nearest
    enclosing `for` loop, not in the loop's body statement. A token has no parent link of its own, so it is
    answered from the syntax node that holds it."""
    if isinstance(raw, SyntaxNode):
        return syntax_in_for_loop_header(raw, ctx)
    holder = next((ancestor.raw for ancestor in ctx.iter_ancestors() if isinstance(ancestor.raw, SyntaxNode)), None)
    if holder is None:
        return False
    return kind_of(holder) == FOR_LOOP_STATEMENT_KIND or syntax_in_for_loop_header(holder, ctx)


def identifier_is_assignment_lhs(ctx: "Context", raw_identifier: SyntaxNode) -> bool:
    _read, write = identifier_access_modes(ctx, raw_identifier)
    return write


def assignment_right(raw: object) -> SyntaxNode | None:

    if not is_assignment_expression(raw):
        return None
    right = getattr(raw, "right", None)
    return right if isinstance(right, SyntaxNode) else None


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
