"""What owns the writes of a driver block: a continuous assign or a kind of procedural block."""
from __future__ import annotations

from .classification import Classification
from ..parser.syntax_kinds import (
    ALWAYS_BLOCK_KIND,
    ALWAYS_COMB_BLOCK_KIND,
    ALWAYS_FF_BLOCK_KIND,
    ALWAYS_LATCH_BLOCK_KIND,
    INITIAL_BLOCK_KIND,
    TIMING_CONTROL_STATEMENT_KIND,
    TASK_DECLARATION_KIND,
)
from ..parser._syntax_queries.procedural.sensitivity_and_reset import is_combinational_style_always_block, is_sequential_style_procedural_block
from ..parser.syntax import is_continuous_assign, is_tristate_continuous_assign
from ..semantic.driver_kind import DriverKind


def _has_sensitivity_list(raw: object) -> bool:
    """True for an `always` block that waits on an event control (`@*`, `@(a or b)`, `@(posedge clk)`): the code
    writes a sensitivity list. A delay (`always #5 clk = ~clk;`) or no timing control writes none."""
    timing_statement = getattr(raw, "statement", None)
    if getattr(timing_statement, "kind", None) != TIMING_CONTROL_STATEMENT_KIND:
        return False
    event_control = getattr(timing_statement, "timingControl", None)
    return type(event_control).__name__.startswith(("ImplicitEventControl", "EventControlWithExpression"))


def classify_block_kind(raw: object) -> Classification[DriverKind]:
    """The kind of driver a block is: `TRISTATE_CONTINUOUS`, `CONTINUOUS`, `INITIAL`, `SEQUENTIAL`,
    `COMBINATIONAL` or `ALWAYS` (an `always_latch`).

    A keyword states the kind: `assign`, `initial`, `always_ff`, `always_comb`, `always_latch`. A plain
    `always` states none; its sensitivity list implies one (an edge: `sequential`; levels or `@*`:
    `combinational`). A plain `always` with no sensitivity list (a delay, no timing control) and any other
    block (`final`) has no kind to state or imply: silent."""

    if is_continuous_assign(raw):
        return Classification.stated(
            DriverKind.TRISTATE_CONTINUOUS if is_tristate_continuous_assign(raw) else DriverKind.CONTINUOUS
        )
    kind = getattr(raw, "kind", None)
    if kind == INITIAL_BLOCK_KIND:
        return Classification.stated(DriverKind.INITIAL)
    if kind == ALWAYS_FF_BLOCK_KIND:
        return Classification.stated(DriverKind.SEQUENTIAL)
    if kind == ALWAYS_COMB_BLOCK_KIND:
        return Classification.stated(DriverKind.COMBINATIONAL)
    if kind == ALWAYS_LATCH_BLOCK_KIND:
        return Classification.stated(DriverKind.ALWAYS)
    if kind == ALWAYS_BLOCK_KIND and _has_sensitivity_list(raw):
        if is_sequential_style_procedural_block(raw):
            return Classification.implied(DriverKind.SEQUENTIAL)
        if is_combinational_style_always_block(raw):
            return Classification.implied(DriverKind.COMBINATIONAL)
    return Classification.silent()


def is_checked_always_block(raw: object) -> bool:
    """True for an `always_comb`, `always_ff` or `always_latch` block. The keyword states that the block alone
    writes its targets, so the language rules out any other process writing them; a plain `always` states no such
    thing and is not a checked block, whatever its sensitivity list implies."""
    return getattr(raw, "kind", None) in (ALWAYS_COMB_BLOCK_KIND, ALWAYS_FF_BLOCK_KIND, ALWAYS_LATCH_BLOCK_KIND)


def driver_block_category(driver_block: "BaseVNode") -> DriverKind:
    """What owns the writes of a driver block, as a `DriverKind`: a continuous assign (`TRISTATE_CONTINUOUS` through a
    tri-state conditional, `CONTINUOUS` otherwise), `INITIAL`, `SEQUENTIAL` (a clocked block), `COMBINATIONAL`
    (`always_comb` or a level-sensitive `always`), `ALWAYS` (any other always block, such as `always_latch`, or a
    plain `always` with no sensitivity list), `TASK` (a task body, whose writes belong to the task) or `OTHER`. The
    kind comes from `classify_block_kind`; a block it is silent about is `ALWAYS` or `OTHER` by its syntax kind."""

    if getattr(driver_block.raw, "kind", None) == TASK_DECLARATION_KIND:
        return DriverKind.TASK
    kind = classify_block_kind(driver_block.raw)
    if kind.has_value and kind.value is not None:
        return kind.value
    if getattr(driver_block.raw, "kind", None) in (
        ALWAYS_BLOCK_KIND,
        ALWAYS_COMB_BLOCK_KIND,
        ALWAYS_FF_BLOCK_KIND,
        ALWAYS_LATCH_BLOCK_KIND,
    ):
        return DriverKind.ALWAYS
    return DriverKind.OTHER
