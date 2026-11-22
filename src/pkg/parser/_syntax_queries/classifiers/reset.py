"""The reset a clocked procedural block states."""
from __future__ import annotations

from ....semantic.classification import Classification
from ...types import SyntaxTree
from ..procedural.blocks import referenced_signal_names
from ..procedural.sensitivity_and_reset import (
    edge_count_class,
    procedural_block_async_reset_signals,
    procedural_block_reset_predicates,
    procedural_block_top_level_reset_names,
)
from ..shared import node_location


def _stating_expansion(raw: object, evidence: frozenset[str], tree: SyntaxTree) -> dict[str, object] | None:
    """Where a macro body holds the predicate that states the reset, or `None` when it is written at the place
    the block is."""
    for predicate in procedural_block_reset_predicates(raw):
        if referenced_signal_names(predicate) & evidence:
            location = node_location(predicate, tree)
            return location.get("expansion") if location else None  # type: ignore[return-value]
    return None


def _stated(raw: object, value: str, evidence: frozenset[str], tree: SyntaxTree | None) -> Classification[str]:
    expansion = _stating_expansion(raw, evidence, tree) if tree is not None else None
    if expansion is not None:
        return Classification.expanded(value, evidence, expansion)  # type: ignore[arg-type]
    return Classification.stated(value, evidence)


def classify_reset(raw: object, tree: SyntaxTree | None = None) -> Classification[str]:
    """The reset a clocked block states: stated as `"async"` or `"sync"` with the signals it rests on, else silent.

    An edge count alone states no reset: `always_ff @(posedge clk)` with no reset is silent. A block with two or
    more edges states an asynchronous reset when an edge signal other than the clock is tested in its top-level
    condition (`procedural_block_async_reset_signals`); the evidence is those signals. A block with one edge
    states `"sync"` when its top-level condition tests a signal; the evidence is the signals tested, which are
    candidates: the caller decides, from the module, which of them are resets (a signal the module also uses as an
    asynchronous reset).

    With `tree` given, a reset whose stating predicate is written in a macro body is `EXPANDED`, carrying the
    macro and the place in its body; without it the result is `STATED`. Both count as stated (`is_stated`)."""
    edge_class = edge_count_class(raw)
    if edge_class == "sync":
        tested = procedural_block_top_level_reset_names(raw)
        if tested:
            return _stated(raw, "sync", frozenset(tested), tree)
    elif edge_class == "async":
        resets = procedural_block_async_reset_signals(raw)
        if resets:
            return _stated(raw, "async", frozenset(resets), tree)
    return Classification.silent()
