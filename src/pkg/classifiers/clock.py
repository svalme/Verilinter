"""The clock a clocked procedural block states."""
from __future__ import annotations

from .classification import Classification
from ..parser._syntax_queries.procedural.blocks import signal_leaf
from ..parser._syntax_queries.procedural.sensitivity_and_reset import procedural_block_edge_events


def classify_clock(raw: object) -> Classification[str]:
    """The clock a block states: its one edge-qualified signal, else silent.

    A block with exactly one edge in its sensitivity list (`posedge`, `negedge` or `edge`) states that signal as
    its clock. The value is the signal's own name, the last name of a qualified reference (`clk` for `bus.clk`
    and `pkg::clk`); the evidence is the reference as written (`bus.clk`). A block with no edge
    states none, and a block with several edges does not say which one is the clock (the rest may be resets), so
    both are silent: the classifier does not guess."""
    events = procedural_block_edge_events(raw)
    names = {name for _edge, name in events}
    if len(events) == 1 and len(names) == 1:
        path = next(iter(names))
        return Classification.stated(signal_leaf(path), frozenset(names))
    return Classification.silent()
