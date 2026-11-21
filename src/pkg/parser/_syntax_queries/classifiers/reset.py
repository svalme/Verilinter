"""The reset a clocked procedural block states."""
from __future__ import annotations

from ....semantic.classification import Classification
from ..procedural.sensitivity_and_reset import (
    edge_count_class,
    procedural_block_async_reset_signals,
    procedural_block_top_level_reset_names,
)


def classify_reset(raw: object) -> Classification[str]:
    """The reset a clocked block states: stated as `"async"` or `"sync"` with the signals it rests on, else silent.

    An edge count alone states no reset: `always_ff @(posedge clk)` with no reset is silent. A block with two or
    more edges states an asynchronous reset when an edge signal other than the clock is tested in its top-level
    condition (`procedural_block_async_reset_signals`); the evidence is those signals. A block with one edge
    states `"sync"` when its top-level condition tests a signal; the evidence is the signals tested, which are
    candidates: the caller decides, from the module, which of them are resets (a signal the module also uses as an
    asynchronous reset)."""
    edge_class = edge_count_class(raw)
    if edge_class == "sync":
        tested = procedural_block_top_level_reset_names(raw)
        if tested:
            return Classification.stated("sync", frozenset(tested))
    elif edge_class == "async":
        resets = procedural_block_async_reset_signals(raw)
        if resets:
            return Classification.stated("async", frozenset(resets))
    return Classification.silent()
