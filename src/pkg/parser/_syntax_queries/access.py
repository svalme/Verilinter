from ..syntax_kinds import (
    ALWAYS_COMB_BLOCK_KIND,
    ELEMENT_SELECT_KIND,
    FOR_LOOP_STATEMENT_KIND,
    NONBLOCKING_ASSIGNMENT_KIND,
    PRIMITIVE_INSTANTIATION_KIND,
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


def enclosing_procedural_block(ctx: "Context") -> "BaseVNode | None":
    from ..syntax_queries import is_procedural_block

    return ctx.nearest("procedural_block", lambda ancestor: is_procedural_block(ancestor.raw))


def enclosing_primitive_instantiation(ctx: "Context") -> "BaseVNode | None":
    return ctx.nearest("primitive_instantiation", lambda ancestor: getattr(ancestor.raw, "kind", None) == PRIMITIVE_INSTANTIATION_KIND)


def enclosing_continuous_assign(ctx: "Context") -> "BaseVNode | None":
    from ..syntax_queries import is_continuous_assign

    return ctx.nearest("continuous_assign", lambda ancestor: is_continuous_assign(ancestor.raw))


def enclosing_task_declaration(ctx: "Context") -> "BaseVNode | None":
    """The nearest task declaration around the current position, or `None`. Writes inside a task body belong to
    the task, whichever process calls it."""
    from ..syntax_kinds import TASK_DECLARATION_KIND

    return ctx.nearest("task_declaration", lambda ancestor: getattr(ancestor.raw, "kind", None) == TASK_DECLARATION_KIND)


def enclosing_subroutine_declaration(ctx: "Context") -> "BaseVNode | None":
    from ..syntax_kinds import FUNCTION_DECLARATION_KIND, TASK_DECLARATION_KIND

    return ctx.nearest(
        "subroutine_declaration",
        lambda ancestor: getattr(ancestor.raw, "kind", None) in (TASK_DECLARATION_KIND, FUNCTION_DECLARATION_KIND),
    )



def enclosing_port_connection(ctx: "Context") -> "BaseVNode | None":
    """Return the nearest ancestor that is an instance port-connection node
    (see `is_port_connection_node`), or `None`. READ_BEFORE_WRITE and
    NO_UNDRIVEN_SIGNAL use this to recognize an identifier wired into an
    instance port and exclude it from their read/write bookkeeping: such an
    identifier is always recorded as a plain read regardless of which side of
    the connection actually drives the net (see `is_port_connection_node`'s
    docstring for why direction can't be resolved here), so treating that read
    as meaningful would misreport a net genuinely driven by the instance's
    output port as never written.
    """
    from ..syntax_queries import is_port_connection_node

    return ctx.nearest("port_connection", lambda ancestor: is_port_connection_node(ancestor.raw))


def enclosing_for_loop_ids(ctx: "Context") -> tuple[str, ...]:
    """Return a location-based id for *every* enclosing `for` loop
    (`ForLoopStatementSyntax`), innermost first, or `()` if none.

    `COMBINATIONAL_LOOP` uses this to recognize a cycle entirely contained
    within one `for` loop's iteration structure -- the standard unrolled
    accumulator idiom (`for (i=0;...) begin acc = acc ^ x[i]; end`, or a
    nested carry-save accumulator where `next_rdt`/`next_rd` are
    updated directly in the outer loop and `next_rdt`'s low bits in an
    inner loop nested inside it) reuses one variable name for both
    "previous" and "new" value across iterations, which a static,
    non-unrolled read/write graph cannot distinguish from genuine
    simultaneous feedback without this hint. Returning every enclosing loop
    (not just the nearest) lets two edges at *different* nesting depths
    still be recognized as part of the same overall unrolled computation
    when they share an outer loop in common, via a shared-id check rather
    than requiring the exact same nearest loop.
    """
    def loop_id(ancestor: "BaseVNode") -> str | None:
        if getattr(ancestor.raw, "kind", None) != FOR_LOOP_STATEMENT_KIND:
            return None
        loc = ancestor.location
        return f"loop:{loc.get('file', '')}:{loc['line']}:{loc['col']}"

    return ctx.collect("for_loop_ids", loop_id)  # type: ignore[return-value]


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


def enclosing_assignment_expression(ctx: "Context") -> "BaseVNode | None":
    """Return the nearest ancestor that is itself an assignment expression
    (`a = b`, `a <= b`, or a compound form like `a += b`) -- the single
    statement whose own left/right-hand sides an identifier occurrence
    belongs to.

    Unlike `enclosing_procedural_block` (one id per *entire* `always` block,
    however many assignment statements it contains), this identifies one
    specific statement -- used by `COMBINATIONAL_LOOP` so a read only links to
    a write when that write's own expression actually reads it, not merely
    because both sit somewhere in the same block (block-level granularity
    fabricates false dependency cycles).
    """
    from ..syntax_queries import is_assignment_expression

    return ctx.nearest("assignment_expression", lambda ancestor: is_assignment_expression(ancestor.raw))


def enclosing_case_statement(ctx: "Context") -> "BaseVNode | None":
    from ..syntax_queries import is_case_statement

    return ctx.nearest("case_statement", lambda ancestor: is_case_statement(ancestor.raw))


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
