"""Sensitivity lists, edge events, clocks and resets of a procedural block, and the combinational or sequential style they decide."""
from __future__ import annotations

from collections.abc import Iterator
from enum import StrEnum

from ...traversal.visited_once import VisitedOnce
from ...syntax_kinds import (
    ALWAYS_BLOCK_KIND,
    ALWAYS_FF_BLOCK_KIND,
    BLOCK_ITEM_SKIP_KINDS,
    EVENT_CONTROL_OR_EXPRESSION_KINDS,
    EXPRESSION_STATEMENT_KIND,
    INVOCATION_EXPRESSION_KIND,
    SIMPLE_ASSIGNMENT_KINDS,
    TIMING_CONTROL_STATEMENT_KIND,
)
from ...traversal.preorder import preorder
from ...types import (
    BinaryEventExpressionNode,
    ImplicitEventControlNode,
    ParenthesizedEventExpressionNode,
    SignalEventExpressionNode,
    SyntaxNode,
)
from ..expressions.operand_shapes import unwrap_parentheses
from ..shared import identifier_name
from .blocks import (
    enclosing_qualified_reference,
    reference_path,
    referenced_signal_names,
)
from ..access import iter_identifier_reads
from .syntax_walks import iter_identifier_nodes
from ..keywords_and_tokens import is_any_edge_event, is_negedge_event, is_posedge_event
from ..node_kind_checks import is_block_statement, is_conditional_statement
from ..conditional_shapes import procedural_block_statement
from ..enclosing_constructs import enclosing_procedural_block
from ...node_access import kind_of


def _event_expression_parts(node: object) -> list[object]:
    if isinstance(node, ParenthesizedEventExpressionNode):
        return [getattr(node, "expr", None)]
    if isinstance(node, BinaryEventExpressionNode):
        return [getattr(node, "left", None), getattr(node, "right", None)]
    return []


def _event_expressions(node: object) -> Iterator[object]:
    """The events of an event expression, left to right, looking through parentheses and `or`/`,`."""
    return (current for current in preorder(node, _event_expression_parts) if current is not None)


def _collect_sensitivity_events(node: object) -> tuple[set[str], bool]:

    names: set[str] = set()
    has_edge = False

    for current in _event_expressions(node):
        if isinstance(current, SignalEventExpressionNode):
            if is_posedge_event(current) or is_negedge_event(current) or is_any_edge_event(current):
                has_edge = True
            expr = getattr(current, "expr", None)
            if isinstance(expr, SyntaxNode):
                for name, _identifier in iter_identifier_nodes(expr):
                    names.add(name)
    return names, has_edge


def procedural_block_sensitivity_names(raw: object) -> set[str] | None:
    if kind_of(raw) != ALWAYS_BLOCK_KIND:
        return None

    timing_statement = getattr(raw, "statement", None)
    if kind_of(timing_statement) != TIMING_CONTROL_STATEMENT_KIND:
        return None

    event_control = getattr(timing_statement, "timingControl", None)
    if isinstance(event_control, ImplicitEventControlNode):
        return None

    names, has_edge = _collect_sensitivity_events(getattr(event_control, "expr", None))
    if has_edge:
        return None
    return names


def is_combinational_style_always_block(raw: object) -> bool:
    if kind_of(raw) != ALWAYS_BLOCK_KIND:
        return False

    timing_statement = getattr(raw, "statement", None)
    if kind_of(timing_statement) != TIMING_CONTROL_STATEMENT_KIND:
        return False

    event_control = getattr(timing_statement, "timingControl", None)
    if isinstance(event_control, ImplicitEventControlNode):
        return True

    _names, has_edge = _collect_sensitivity_events(getattr(event_control, "expr", None))
    return not has_edge


def is_sequential_style_procedural_block(raw: object) -> bool:
    if kind_of(raw) == ALWAYS_FF_BLOCK_KIND:
        return True
    if kind_of(raw) != ALWAYS_BLOCK_KIND:
        return False

    timing_statement = getattr(raw, "statement", None)
    if kind_of(timing_statement) != TIMING_CONTROL_STATEMENT_KIND:
        return False

    event_control = getattr(timing_statement, "timingControl", None)
    if isinstance(event_control, ImplicitEventControlNode):
        return False

    _names, has_edge = _collect_sensitivity_events(getattr(event_control, "expr", None))
    return has_edge


def _inspect_edge_events(raw: object) -> tuple[int, list[tuple[EdgeKind, str]]]:
    """Walk `raw`'s sensitivity-list event expression once, returning
    `(edge_clause_count, [(edge_kind, signal_path), ...])`. The kind is an `EdgeKind` (`ANY` is an
    `edge` event); the path is the reference as written without its selects (`reference_path`).
    """

    if kind_of(raw) not in (ALWAYS_BLOCK_KIND, ALWAYS_FF_BLOCK_KIND):
        return 0, []

    timing_statement = getattr(raw, "statement", None)
    if kind_of(timing_statement) != TIMING_CONTROL_STATEMENT_KIND:
        return 0, []

    event_control = getattr(timing_statement, "timingControl", None)
    if isinstance(event_control, ImplicitEventControlNode):
        return 0, []

    edge_count = 0
    events: list[tuple[EdgeKind, str]] = []

    for current in _event_expressions(getattr(event_control, "expr", None)):
        if isinstance(current, SignalEventExpressionNode):
            if is_posedge_event(current):
                edge = EdgeKind.POSEDGE
            elif is_negedge_event(current):
                edge = EdgeKind.NEGEDGE
            elif is_any_edge_event(current):
                edge = EdgeKind.ANY
            else:
                edge = None
            if edge is not None:
                edge_count += 1
                expr = getattr(current, "expr", None)
                if isinstance(expr, SyntaxNode):
                    # The event is on the signal the expression names: `bus.clk` and `pkg::clk` as written, and
                    # not an index inside a select (`posedge clks_i[i]` is an edge of `clks_i`, and `i` is not a
                    # second event).
                    path = reference_path(expr) or next((name for name, _identifier in iter_identifier_nodes(expr)), None)
                    if path is not None:
                        events.append((edge, path))

    return edge_count, events


class EdgeKind(StrEnum):
    """The edge a sensitivity-list event names. `ANY` is an `edge` event (either direction)."""

    POSEDGE = "posedge"
    NEGEDGE = "negedge"
    ANY = "any"


class EdgeCountClass(StrEnum):
    """How many edge-qualified signals a sensitivity list names. It counts edges and says nothing about a reset."""

    SYNC = "sync"  # one edge signal
    ASYNC = "async"  # two or more edge signals


def edge_count_class(raw: object) -> EdgeCountClass | None:
    """How many edge-qualified signals a block's sensitivity list names: one is `SYNC`, two or more `ASYNC`, none
    `None`. It counts edges and says nothing about a reset: `always_ff @(posedge clk)` with no reset is `SYNC`. The
    reset a block states is `classify_reset`."""
    edge_count, _events = _inspect_edge_events(raw)
    if edge_count == 1:
        return EdgeCountClass.SYNC
    if edge_count >= 2:
        return EdgeCountClass.ASYNC
    return None


def procedural_block_edge_events(raw: object) -> list[tuple[EdgeKind, str]]:
    """Return all (edge_kind, signal_name) tuples for edge-qualified events
    in `raw`'s sensitivity list in document order.
    """
    _edge_count, events = _inspect_edge_events(raw)
    return events


def _first_statement(raw: object) -> object:
    """The first statement of procedural block `raw`'s body, past its timing control and any leading declarations."""

    timing_statement = getattr(raw, "statement", None)
    if kind_of(timing_statement) == TIMING_CONTROL_STATEMENT_KIND:
        stmt = getattr(timing_statement, "statement", None)
    else:
        stmt = timing_statement
    if not is_block_statement(stmt):
        return stmt
    for item in getattr(stmt, "items", None) or ():
        if kind_of(item) not in BLOCK_ITEM_SKIP_KINDS:
            return item
    return None


def procedural_block_reset_predicates(raw: object) -> list[SyntaxNode]:
    """The predicates through which procedural block `raw` states a reset, in source order.

    A reset is stated by the condition of the block's first statement: each condition of a top-level `if` (and
    chained `else if`), or the condition of a conditional expression that is the whole right-hand side of a
    first-statement assignment (`q <= rst ? 1'b0 : d;`). A condition that follows another statement, sits in
    a `case`, or sits inside a larger expression (`q <= d + (rst ? 1 : 0)`) states none."""

    if kind_of(raw) not in (ALWAYS_BLOCK_KIND, ALWAYS_FF_BLOCK_KIND):
        return []

    first_stmt = _first_statement(raw)
    predicates: list[SyntaxNode] = []
    if kind_of(first_stmt) == EXPRESSION_STATEMENT_KIND:
        assignment = getattr(first_stmt, "expr", None)
        if kind_of(assignment) in SIMPLE_ASSIGNMENT_KINDS:
            predicate = getattr(unwrap_parentheses(getattr(assignment, "right", None)), "predicate", None)
            if isinstance(predicate, SyntaxNode):
                predicates.append(predicate)
        return predicates

    curr = first_stmt
    seen = VisitedOnce()
    while is_conditional_statement(curr) and seen.first_time(curr):
        pred = getattr(curr, "predicate", None)
        if isinstance(pred, SyntaxNode):
            predicates.append(pred)
        else_clause = getattr(curr, "elseClause", None)
        if else_clause is None:
            break
        clause_stmt = getattr(else_clause, "clause", None)
        if is_conditional_statement(clause_stmt):
            curr = clause_stmt
        else:
            break
    return predicates


def procedural_block_top_level_reset_names(raw: object) -> set[str]:
    """Return the set of signal names tested in the reset predicates of procedural block `raw`
    (`procedural_block_reset_predicates`)."""
    reset_names: set[str] = set()
    for pred in procedural_block_reset_predicates(raw):
        reset_names.update(referenced_signal_names(pred))
    return reset_names


def procedural_block_async_reset_signals(raw: object) -> set[str]:
    """Return the set of signal names that serve as verified asynchronous resets
    in `raw` (an edge-qualified sequential block where 2+ edges exist, 1 is the clock,
    and the remaining edge-qualified signals are tested in the top-level reset condition).
    """
    events = procedural_block_edge_events(raw)
    if len(events) < 2:
        return set()

    edge_signals = [name for _edge, name in events]
    unique_signals = set(edge_signals)
    if len(edge_signals) != len(unique_signals):
        return set()

    reset_names = procedural_block_top_level_reset_names(raw)
    resets_in_edges = unique_signals & reset_names
    clocks = unique_signals - resets_in_edges
    if len(clocks) == 1 and len(resets_in_edges) >= 1:
        return resets_in_edges
    return set()


def enclosing_combinational_style_always_block(ctx: "Context") -> "BaseVNode | None":
    block_frame = getattr(ctx, "block_frame", None)
    ctx_data = getattr(ctx, "data", None)
    cached = ctx_data.get("comb_always_block") if isinstance(ctx_data, dict) else None
    # procedural blocks do not nest, so the nearest block is the only one above the position; its answer is kept in
    # the context, so a use under a deep nest does not climb to the root again
    ancestor = enclosing_procedural_block(ctx)
    if ancestor is None:
        return None
    if block_frame is not None and block_frame.block_raw is ancestor.raw:
        return ancestor if block_frame.is_comb else None
    if isinstance(cached, tuple) and len(cached) == 2 and cached[0] is ancestor.raw:
        return ancestor if cached[1] else None
    return ancestor if is_combinational_style_always_block(ancestor.raw) else None


def _names_subroutine_call(node: object) -> bool:
    """True when `node` is the name of a task or function being called: the callee of a call with arguments, or a
    task call written as a statement on its own (`task_name;`). Such a name is not a signal."""
    parent = getattr(node, "parent", None)
    kind = kind_of(parent)
    if kind == EXPRESSION_STATEMENT_KIND:
        return True
    return kind == INVOCATION_EXPRESSION_KIND and getattr(parent, "left", None) is node


def missing_sensitivity_trigger_nodes(block_raw: object) -> dict[str, SyntaxNode]:

    sensitivity_names = procedural_block_sensitivity_names(block_raw)
    if sensitivity_names is None:
        return {}

    timing_statement = procedural_block_statement(block_raw)
    body = procedural_block_statement(timing_statement) if timing_statement is not None else None
    if body is None:
        return {}

    missing: dict[str, SyntaxNode] = {}
    for name, node in iter_identifier_reads(body):
        if name not in sensitivity_names and name not in missing and not _names_subroutine_call(node):
            missing[name] = node
    return missing
