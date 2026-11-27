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
)
from ..parser._syntax_queries.procedural.sensitivity_and_reset import is_combinational_style_always_block, is_sequential_style_procedural_block


def _has_sensitivity_list(raw: object) -> bool:
    """True for an `always` block that waits on an event control (`@*`, `@(a or b)`, `@(posedge clk)`): the code
    writes a sensitivity list. A delay (`always #5 clk = ~clk;`) or no timing control writes none."""
    timing_statement = getattr(raw, "statement", None)
    if getattr(timing_statement, "kind", None) != TIMING_CONTROL_STATEMENT_KIND:
        return False
    event_control = getattr(timing_statement, "timingControl", None)
    return type(event_control).__name__.startswith(("ImplicitEventControl", "EventControlWithExpression"))


def classify_block_kind(raw: object) -> Classification[str]:
    """The kind of driver a block is: `tristate_continuous`, `continuous`, `initial`, `sequential`,
    `combinational` or `always` (an `always_latch`).

    A keyword states the kind: `assign`, `initial`, `always_ff`, `always_comb`, `always_latch`. A plain
    `always` states none; its sensitivity list implies one (an edge: `sequential`; levels or `@*`:
    `combinational`). A plain `always` with no sensitivity list (a delay, no timing control) and any other
    block (`final`) has no kind to state or imply: silent."""
    from ..parser.syntax_queries import is_continuous_assign, is_tristate_continuous_assign

    if is_continuous_assign(raw):
        return Classification.stated("tristate_continuous" if is_tristate_continuous_assign(raw) else "continuous")
    kind = getattr(raw, "kind", None)
    if kind == INITIAL_BLOCK_KIND:
        return Classification.stated("initial")
    if kind == ALWAYS_FF_BLOCK_KIND:
        return Classification.stated("sequential")
    if kind == ALWAYS_COMB_BLOCK_KIND:
        return Classification.stated("combinational")
    if kind == ALWAYS_LATCH_BLOCK_KIND:
        return Classification.stated("always")
    if kind == ALWAYS_BLOCK_KIND and _has_sensitivity_list(raw):
        if is_sequential_style_procedural_block(raw):
            return Classification.implied("sequential")
        if is_combinational_style_always_block(raw):
            return Classification.implied("combinational")
    return Classification.silent()


def is_checked_always_block(raw: object) -> bool:
    """True for an `always_comb`, `always_ff` or `always_latch` block. The keyword states that the block alone
    writes its targets, so the language rules out any other process writing them; a plain `always` states no such
    thing and is not a checked block, whatever its sensitivity list implies."""
    return getattr(raw, "kind", None) in (ALWAYS_COMB_BLOCK_KIND, ALWAYS_FF_BLOCK_KIND, ALWAYS_LATCH_BLOCK_KIND)


def driver_block_category(driver_block: "BaseVNode") -> str:
    """What owns the writes of a driver block: `tristate_continuous` (a continuous assign through a tri-state
    conditional), `continuous` (any other continuous assign), `initial`, `sequential`
    (a clocked block), `combinational` (`always_comb` or a level-sensitive `always`), `always` (any other
    always block, such as `always_latch`, or a plain `always` with no sensitivity list), `task` (a task body,
    whose writes belong to the task) or `other`. The kind
    comes from `classify_block_kind`; a block it is silent about is `always` or `other` by its syntax kind."""
    from ..parser.syntax_kinds import (
        ALWAYS_BLOCK_KIND,
        ALWAYS_COMB_BLOCK_KIND,
        ALWAYS_FF_BLOCK_KIND,
        ALWAYS_LATCH_BLOCK_KIND,
        TASK_DECLARATION_KIND,
    )

    if getattr(driver_block.raw, "kind", None) == TASK_DECLARATION_KIND:
        return "task"
    kind = classify_block_kind(driver_block.raw)
    if kind.has_value and kind.value is not None:
        return kind.value
    if getattr(driver_block.raw, "kind", None) in (
        ALWAYS_BLOCK_KIND,
        ALWAYS_COMB_BLOCK_KIND,
        ALWAYS_FF_BLOCK_KIND,
        ALWAYS_LATCH_BLOCK_KIND,
    ):
        return "always"
    return "other"
