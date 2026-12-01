from ..syntax_kinds import (
    ALWAYS_COMB_BLOCK_KIND,
    ELEMENT_SELECT_KIND,
    FOR_LOOP_STATEMENT_KIND,
    NONBLOCKING_ASSIGNMENT_KIND,
    PRIMITIVE_INSTANTIATION_KIND,
)
from ..traversal.preorder import preorder
from ..traversal.visited_once import VisitedOnce
from ..types import ProceduralBlockNode, SyntaxNode
from .expressions.width_estimators import simple_expression_width_and_signed
from .shared import raw_node_children


def _syntax_children(node: object) -> list[SyntaxNode]:
    return [child for child in raw_node_children(node) if isinstance(child, SyntaxNode)]


def contains_descendant(root: SyntaxNode, target: SyntaxNode) -> bool:
    return any(node is target for node in preorder(root, _syntax_children))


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
        current = next((child for child in _syntax_children(current) if contains_descendant(child, raw_identifier)), None)
    return False


def _identifier_access_modes_over_ancestors(
    raw_ancestors: list[object], raw_identifier: SyntaxNode
) -> tuple[bool, bool]:
    from ..syntax_queries import is_read_write_assignment_expression

    for idx in range(len(raw_ancestors)):
        ancestor = raw_ancestors[idx]
        left = assignment_left(ancestor)
        if left is not None:
            next_node = raw_ancestors[idx - 1] if idx > 0 else raw_identifier
            right = getattr(ancestor, "right", None)
            if next_node is right and right is not left:
                continue
            if next_node is left or contains_descendant(left, raw_identifier):
                if _selectors_containing_identifier(left, raw_identifier):
                    return True, False
                if is_read_write_assignment_expression(ancestor):
                    return True, True
                return False, True

        operand = unary_write_operand(ancestor)
        if operand is not None and contains_descendant(operand, raw_identifier):
            return True, True

    return True, False


def identifier_access_modes(ctx: "Context", raw_identifier: SyntaxNode) -> tuple[bool, bool]:
    return _identifier_access_modes_over_ancestors([a.raw for a in ctx.iter_ancestors()], raw_identifier)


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

    for ancestor in ctx.iter_ancestors():
        if is_procedural_block(ancestor.raw):
            return ancestor
    return None


def enclosing_primitive_instantiation(ctx: "Context") -> "BaseVNode | None":
    for ancestor in ctx.iter_ancestors():
        if getattr(ancestor.raw, "kind", None) == PRIMITIVE_INSTANTIATION_KIND:
            return ancestor
    return None


def enclosing_continuous_assign(ctx: "Context") -> "BaseVNode | None":
    from ..syntax_queries import is_continuous_assign

    for ancestor in ctx.iter_ancestors():
        if is_continuous_assign(ancestor.raw):
            return ancestor
    return None


def enclosing_task_declaration(ctx: "Context") -> "BaseVNode | None":
    """The nearest task declaration around the current position, or `None`. Writes inside a task body belong to
    the task, whichever process calls it."""
    from ..syntax_kinds import TASK_DECLARATION_KIND

    for ancestor in ctx.iter_ancestors():
        if getattr(ancestor.raw, "kind", None) == TASK_DECLARATION_KIND:
            return ancestor
    return None


def enclosing_subroutine_declaration(ctx: "Context") -> "BaseVNode | None":
    from ..syntax_kinds import FUNCTION_DECLARATION_KIND, TASK_DECLARATION_KIND

    for ancestor in ctx.iter_ancestors():
        kind = getattr(ancestor.raw, "kind", None)
        if kind in (TASK_DECLARATION_KIND, FUNCTION_DECLARATION_KIND):
            return ancestor
    return None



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

    for ancestor in ctx.iter_ancestors():
        if is_port_connection_node(ancestor.raw):
            return ancestor
    return None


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
    ids: list[str] = []
    for ancestor in ctx.iter_ancestors():
        if getattr(ancestor.raw, "kind", None) == FOR_LOOP_STATEMENT_KIND:
            loc = ancestor.location
            ids.append(f"loop:{loc.get('file', '')}:{loc['line']}:{loc['col']}")
    return tuple(ids)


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

    for ancestor in ctx.iter_ancestors():
        if is_assignment_expression(ancestor.raw):
            return ancestor
    return None


def enclosing_case_statement(ctx: "Context") -> "BaseVNode | None":
    from ..syntax_queries import is_case_statement

    for ancestor in ctx.iter_ancestors():
        if is_case_statement(ancestor.raw):
            return ancestor
    return None


def _same_block_children(node: object) -> list[SyntaxNode]:
    """The syntax children of `node` that belong to the procedural block it is in."""
    return [child for child in _syntax_children(node) if not isinstance(child, ProceduralBlockNode)]


def statement_assigns_register(raw: object, register_name: str) -> bool:
    from ..syntax_queries import assignment_target_names

    if raw is None:
        return False
    return any(
        getattr(node, "kind", None) == NONBLOCKING_ASSIGNMENT_KIND and register_name in assignment_target_names(node)
        for node in preorder(raw, _same_block_children)
    )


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

