"""What a block's reset classification means for the code around it: whether a node sits inside a reset test,
whether a read of a reset is a data read, and whether a register is assigned in the branch that asserts the reset.

These are derived from `classify_reset` and so live with the classifiers, not in the syntax queries below them."""
from __future__ import annotations

from typing import TYPE_CHECKING

from ..parser.syntax_kinds import EVENT_CONTROL_OR_EXPRESSION_KINDS, INVOCATION_EXPRESSION_KIND
from ..parser.syntax_queries import (
    contains_descendant,
    enclosing_port_connection,
    enclosing_procedural_block,
    identifier_is_assignment_lhs,
    identifier_name,
    is_concurrent_assertion_node,
    is_conditional_statement,
    is_identifier_name_node,
    is_immediate_assertion_node,
    statement_assigns_register,
    system_task_name,
)
from ..parser._syntax_queries.procedural.blocks import enclosing_qualified_reference, referenced_signal_names
from .reset import ResetClassification, classify_reset

if TYPE_CHECKING:
    from ..vnodes.base_vnode import BaseVNode
    from ..walk.context import Context


def _conditional_references_any_name(raw: object, names: set[str] | frozenset[str]) -> bool:
    predicate = getattr(raw, "predicate", None)
    conditions = getattr(predicate, "conditions", None) or []
    for condition in conditions:
        expr = getattr(condition, "expr", None)
        if expr is None:
            continue
        if referenced_signal_names(expr) & set(names):
            return True
    return False


def is_within_async_reset_conditional(ctx: "Context") -> bool:
    """True if the current traversal position is inside a conditional whose
    predicate references one of the enclosing procedural block's async-reset
    signals (`classify_reset`: the reset signals, never the clock) -- e.g. inside the `if (rst)`/`else` of
    `always @(posedge clk or posedge rst) if (rst) ...`. Used by
    `ASYNC_RESET_XZ_VALUE`; deliberately does not distinguish the
    reset-asserted branch from the other one (avoids guessing at polarity
    conventions like `if(rst)` vs `if(!rst_n)` vs `if(rst_n==0)`), and
    deliberately does not attempt a sync-reset block at all, since a
    sync-reset signal has no structural marker to find it by.
    """
    block = enclosing_procedural_block(ctx)
    if block is None:
        return False
    block_frame = getattr(ctx, "block_frame", None)
    if block_frame is not None and block_frame.block_raw is block.raw:
        reset_names = block_frame.async_reset_names
    else:
        ctx_data = getattr(ctx, "data", None)
        cached_resets = ctx_data.get("block_async_reset_names") if isinstance(ctx_data, dict) else None
        if isinstance(cached_resets, tuple) and len(cached_resets) == 2 and cached_resets[0] is block.raw:
            reset_names = cached_resets[1]
        else:
            reset = classify_reset(block.raw)
            reset_names = reset.evidence if reset.is_async else frozenset()
    if not reset_names:
        return False

    for ancestor in ctx.iter_ancestors():
        if ancestor is block:
            break
        if is_conditional_statement(ancestor.raw) and _conditional_references_any_name(ancestor.raw, reset_names):
            return True
    return False


def is_async_reset_read_as_data(vnode: "BaseVNode", ctx: "Context") -> bool:
    """True if `vnode` is an identifier reference reading an asynchronous reset
    signal as a data operand rather than in an event list, port connection,
    assertion, system task, or the top-level reset control predicate.
    """
    if not is_identifier_name_node(vnode.raw):
        return False

    name = identifier_name(vnode.raw)
    if not name:
        return False

    # A name inside a qualified reference is judged as the whole reference, on its last name only: `bus.rst_n`
    # is not the plain `rst_n`, and `bus` alone is not a reset.
    qualified = enclosing_qualified_reference(vnode.raw)
    if qualified is not None:
        name, is_last_name = qualified
        if name is None or not is_last_name:
            return False

    module_frame = getattr(ctx, "module_frame", None)
    if module_frame is not None:
        async_resets = module_frame.async_reset_signals
    else:
        async_resets = ctx.data.get("module_async_resets") if hasattr(ctx, "data") else None
    if not async_resets or name not in async_resets:
        return False

    # 1. Not flagged if it is a write (assignment LHS, e.g. assign rst_n = ~rst_in;)
    if identifier_is_assignment_lhs(ctx, vnode.raw):
        return False

    # 2. Not flagged if in a submodule port connection (passing reset down hierarchy)
    if enclosing_port_connection(ctx) is not None:
        return False

    # 3. Not flagged if in an event control or sensitivity list
    for ancestor in ctx.iter_ancestors():
        raw = ancestor.raw
        if getattr(raw, "kind", None) in EVENT_CONTROL_OR_EXPRESSION_KINDS:
            return False

    # 4. Not flagged if in an assertion statement or diagnostic system task
    for ancestor in ctx.iter_ancestors():
        if is_immediate_assertion_node(ancestor.raw) or is_concurrent_assertion_node(ancestor.raw):
            return False
        if getattr(ancestor.raw, "kind", None) == INVOCATION_EXPRESSION_KIND:
            callee = getattr(ancestor.raw, "left", None)
            sys_name = system_task_name(callee) or identifier_name(callee) or ""
            if sys_name.startswith(("$display", "$monitor", "$strobe", "$write", "$info", "$warning", "$error", "$fatal")):
                return False

    # 5. Not flagged if in a predicate through which the block states its reset
    block = enclosing_procedural_block(ctx)
    if block is not None:
        frame = getattr(ctx, "block_frame", None)
        reset = frame.reset if frame is not None and frame.block_raw is block.raw else None
        if not isinstance(reset, ResetClassification):
            reset = classify_reset(block.raw)
        if any(contains_descendant(pred, vnode.raw) for pred in reset.stating_predicates):
            return False

    return True


def reset_covers_register(reset: ResetClassification, register_name: str) -> bool:
    """True when the block `reset` classifies drives `register_name` in the branch where its reset is asserted,
    or cannot be shown not to: a nonblocking assignment to the register sits in the asserted branch of a
    conditional that tests a reset signal, or some such conditional has a condition whose asserted branch the
    code does not say (`reset_polarity`). Used by `MISSING_STATE_REGISTER_RESET`.

    The asserted branch is the one the reset's edge names, so `if (rst_n) ... else state <= 0` with
    `negedge rst_n` covers the register. Checking both branches would treat `if (rst) other <= 0; else case (state)
    ...` as covering `state`, and the rule would almost never fire; a condition that does not say which branch
    asserts the reset is a gap (the rule stays silent), never a guess. A block that has no asynchronous reset the
    tool found has no reset branch, so it is not covered."""
    if not reset.is_async:
        return False
    unknown = False
    for test in reset.tests:
        if test.asserted is None:
            unknown = True
        elif statement_assigns_register(test.asserted_statement, register_name):
            return True
    return unknown


def is_state_register_reset_covered(block_raw: object, register_name: str) -> bool:
    """`reset_covers_register` for the reset `classify_reset` finds in the procedural block `block_raw`."""
    return reset_covers_register(classify_reset(block_raw), register_name)
