"""What encloses the current position: the nearest enclosing construct of the walk context.

Each query takes the walk context by duck typing and asks only for node kinds."""
from __future__ import annotations
from ...caching.tags import query_key
from .node_kind_checks import (
    is_assignment_expression,
    is_case_statement,
    is_conditional_statement,
    is_continuous_assign,
    is_procedural_block,
)
from ..syntax_kinds import (
    FOR_LOOP_STATEMENT_KIND,
    FUNCTION_DECLARATION_KIND,
    PRIMITIVE_INSTANTIATION_KIND,
    TASK_DECLARATION_KIND,
)
from .instantiation import is_port_connection_node
from .syntax_ancestry import syntax_in_for_loop_header
from ..node_access import kind_of
from ..types import SyntaxNode


_PROCEDURAL_BLOCK_QUERY = query_key("procedural_block", __name__)
_PRIMITIVE_INSTANTIATION_QUERY = query_key("primitive_instantiation", __name__)
_CONTINUOUS_ASSIGN_QUERY = query_key("continuous_assign", __name__)
_TASK_DECLARATION_QUERY = query_key("task_declaration", __name__)
_SUBROUTINE_DECLARATION_QUERY = query_key("subroutine_declaration", __name__)
_PORT_CONNECTION_QUERY = query_key("port_connection", __name__)
_FOR_LOOP_IDS_QUERY = query_key("for_loop_ids", __name__)
_ASSIGNMENT_EXPRESSION_QUERY = query_key("assignment_expression", __name__)
_CASE_STATEMENT_QUERY = query_key("case_statement", __name__)
_CONDITIONAL_STATEMENT_QUERY = query_key("conditional_statement", __name__)


def enclosing_procedural_block(ctx: "Context") -> "BaseVNode | None":
    return ctx.nearest(_PROCEDURAL_BLOCK_QUERY, lambda ancestor: is_procedural_block(ancestor.raw))


def enclosing_primitive_instantiation(ctx: "Context") -> "BaseVNode | None":
    return ctx.nearest(_PRIMITIVE_INSTANTIATION_QUERY, lambda ancestor: kind_of(ancestor.raw) == PRIMITIVE_INSTANTIATION_KIND)


def enclosing_continuous_assign(ctx: "Context") -> "BaseVNode | None":
    return ctx.nearest(_CONTINUOUS_ASSIGN_QUERY, lambda ancestor: is_continuous_assign(ancestor.raw))


def enclosing_task_declaration(ctx: "Context") -> "BaseVNode | None":
    """The nearest task declaration around the current position, or `None`. Writes inside a task body belong to
    the task, whichever process calls it."""
    return ctx.nearest(_TASK_DECLARATION_QUERY, lambda ancestor: kind_of(ancestor.raw) == TASK_DECLARATION_KIND)


def enclosing_subroutine_declaration(ctx: "Context") -> "BaseVNode | None":
    return ctx.nearest(
        _SUBROUTINE_DECLARATION_QUERY,
        lambda ancestor: kind_of(ancestor.raw) in (TASK_DECLARATION_KIND, FUNCTION_DECLARATION_KIND),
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
    return ctx.nearest(_PORT_CONNECTION_QUERY, lambda ancestor: is_port_connection_node(ancestor.raw))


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
        if kind_of(ancestor.raw) != FOR_LOOP_STATEMENT_KIND:
            return None
        loc = ancestor.location
        return f"loop:{loc.get('file', '')}:{loc['line']}:{loc['col']}"

    return ctx.collect(_FOR_LOOP_IDS_QUERY, loop_id)  # type: ignore[return-value]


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
    return ctx.nearest(_ASSIGNMENT_EXPRESSION_QUERY, lambda ancestor: is_assignment_expression(ancestor.raw))


def enclosing_case_statement(ctx: "Context") -> "BaseVNode | None":
    return ctx.nearest(_CASE_STATEMENT_QUERY, lambda ancestor: is_case_statement(ancestor.raw))


def enclosing_conditional_statement(ctx: "Context") -> "BaseVNode | None":
    return ctx.nearest(_CONDITIONAL_STATEMENT_QUERY, lambda ancestor: is_conditional_statement(ancestor.raw))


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
