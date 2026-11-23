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
