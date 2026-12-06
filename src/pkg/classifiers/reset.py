"""The reset a clocked procedural block states, and everything a rule needs to know about it.

A reset is a convention, not a language construct: the language knows signals, events and `if`. This module is the
one place that decides what the tool takes a reset to be (`Docs/Design/RESET_MODEL.md` lists the decisions); a rule
reads the `ResetClassification` and never the edge list, the first statement or a signal's name itself."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from ..semantic.models import ResetStyle
from .classification import Classification, Statedness
from ..parser.syntax_kinds import (
    ALWAYS_BLOCK_KIND,
    ALWAYS_FF_BLOCK_KIND,
    CONDITIONAL_STATEMENT_KIND,
)
from ..parser.types import ProceduralBlockNode, SyntaxNode, SyntaxTree
from ..parser._syntax_queries.procedural.blocks import referenced_signal_names
from ..parser.syntax import node_syntax_children
from ..parser._syntax_queries.procedural.sensitivity_and_reset import (
    EdgeCountClass,
    EdgeKind,
    edge_count_class,
    procedural_block_async_reset_signals,
    procedural_block_edge_events,
    procedural_block_reset_predicates,
    procedural_block_top_level_reset_names,
)
from ..parser.syntax import node_location
from ..parser.traversal.preorder import preorder
from .reset_polarity import ResetBranch, asserted_branch

if TYPE_CHECKING:
    from ..vnodes.base_vnode import BaseVNode
    from ..walk.context import Context


@dataclass(frozen=True)
class ResetSignal:
    """A signal the block takes as its reset, and the edge the sensitivity list gives it (an
    `EdgeKind`); `None` for a synchronous reset, which is not in the list."""

    path: str
    edge: EdgeKind | None


@dataclass(frozen=True)
class ResetTest:
    """A conditional statement of the block that tests a reset signal.

    `asserted` is the branch where the reset is asserted (a `ResetBranch`), read from the edge the signal is
    listed with (`reset_polarity`), or `None` when the condition or the edge does not say. `stated` is true when
    the block's first statement makes the test."""

    conditional: SyntaxNode
    predicate: object
    signal: str
    asserted: ResetBranch | None
    stated: bool

    @property
    def asserted_statement(self) -> object | None:
        """The statement of the branch where the reset is asserted, or `None` when that is not known or absent."""
        if self.asserted is ResetBranch.THEN:
            return getattr(self.conditional, "statement", None)
        if self.asserted is ResetBranch.ELSE:
            return getattr(getattr(self.conditional, "elseClause", None), "clause", None)
        return None


@dataclass(frozen=True)
class ResetClassification(Classification[ResetStyle]):
    """`Classification` of the reset a block states, with the facts a rule reads.

    `value` is a `ResetStyle`; `evidence` is the reset signals' paths. `signals` carries each reset signal
    with its edge, `tests` the conditionals that test a reset signal, `edges` every edge event of the sensitivity
    list in order (the clock and the resets), whatever the status. `stating_predicates` are the predicates through
    which the block's first statement could state a reset (the conditions of its top-level `if` and `else if` chain,
    or the condition of a ternary that is the whole right-hand side of the first assignment), whatever the status."""

    signals: tuple[ResetSignal, ...] = ()
    tests: tuple[ResetTest, ...] = ()
    edges: tuple[tuple[EdgeKind, str], ...] = ()
    stating_predicates: tuple[SyntaxNode, ...] = ()

    @property
    def is_async(self) -> bool:
        """The block has an asynchronous reset the tool found, stated or implied."""
        return self.has_value and self.value is ResetStyle.ASYNC


def _stating_expansion(raw: object, evidence: frozenset[str], tree: SyntaxTree) -> dict[str, object] | None:
    """Where a macro body holds the predicate that states the reset, or `None` when it is written at the place
    the block is."""
    for predicate in procedural_block_reset_predicates(raw):
        if referenced_signal_names(predicate) & evidence:
            location = node_location(predicate, tree)
            return location.get("expansion") if location else None  # type: ignore[return-value]
    return None


def _block_children(node: object) -> list[object]:
    return [child for child in node_syntax_children(node) if not isinstance(child, ProceduralBlockNode)]


def _conditionals(raw: object, kind: object) -> list[SyntaxNode]:
    return [node for node in preorder(raw, _block_children) if getattr(node, "kind", None) == kind]


def _conditions(conditional: object) -> list[object]:
    """The expressions a conditional statement or expression tests."""
    predicate = getattr(conditional, "predicate", None)
    return [expr for expr in (getattr(c, "expr", None) for c in (getattr(predicate, "conditions", None) or [])) if expr is not None]


def _tested_signals(raw: object) -> set[str]:
    """Every signal an `if` or `else if` of the block tests. A conditional expression is not counted: it is the
    reset form only as the whole right-hand side of the first assignment, which is the stated case."""
    tested: set[str] = set()
    for conditional in _conditionals(raw, CONDITIONAL_STATEMENT_KIND):
        for expr in _conditions(conditional):
            tested |= referenced_signal_names(expr)
    return tested


def _reset_tests(raw: object, resets: frozenset[str], edge_of: dict[str, str]) -> tuple[ResetTest, ...]:
    top_level = procedural_block_reset_predicates(raw)
    tests: list[ResetTest] = []
    for conditional in _conditionals(raw, CONDITIONAL_STATEMENT_KIND):
        stated = getattr(conditional, "predicate", None) in top_level
        for expr in _conditions(conditional):
            for signal in sorted(referenced_signal_names(expr) & resets):
                tests.append(ResetTest(conditional, expr, signal, asserted_branch(expr, signal, edge_of.get(signal)), stated))
    return tuple(tests)


def _classification(
    raw: object,
    status: Statedness,
    value: ResetStyle,
    resets: frozenset[str],
    edges: tuple[tuple[str, str], ...],
    expansion: dict[str, object] | None = None,
) -> ResetClassification:
    edge_of = {path: edge for edge, path in edges} if value is ResetStyle.ASYNC else {}
    return ResetClassification(
        status,
        value,
        resets,
        expansion,  # type: ignore[arg-type]
        tuple(ResetSignal(path, edge_of.get(path)) for path in sorted(resets)),
        _reset_tests(raw, resets, edge_of),
        edges,
        tuple(procedural_block_reset_predicates(raw)),
    )


def _stated(raw: object, value: ResetStyle, resets: frozenset[str], edges: tuple[tuple[str, str], ...], tree: SyntaxTree | None) -> ResetClassification:
    expansion = _stating_expansion(raw, resets, tree) if tree is not None else None
    status = Statedness.EXPANDED if expansion is not None else Statedness.STATED
    return _classification(raw, status, value, resets, edges, expansion)


def _resets_tested_elsewhere(raw: object, edges: tuple[tuple[str, str], ...]) -> frozenset[str]:
    """The edge signals other than the clock that a conditional of the block tests, when exactly one edge signal is
    left over as the clock. The reset is then not tested where the block's first statement would state it."""
    paths = [path for _edge, path in edges]
    signals = set(paths)
    if len(paths) != len(signals) or len(signals) < 2:
        return frozenset()
    resets = signals & _tested_signals(raw)
    return frozenset(resets) if resets and len(signals - resets) == 1 else frozenset()


def classify_reset(raw: object, tree: SyntaxTree | None = None) -> ResetClassification:
    """The reset a clocked block has.

    - `STATED`, `"async"`: two or more edges, one edge signal the clock, the others tested by the block's first
      statement (`procedural_block_async_reset_signals`); the evidence is those signals.
    - `IMPLIED`, `"async"`: the same edge list, but the reset is tested somewhere else in the block (after another
      statement, inside a `case`): the list and the test together fix it, the first statement does not state it.
    - `STATED`, `"sync"`: one edge, and the first statement tests a signal; the evidence is the signals tested,
      which are candidates: the caller decides, from the module, which of them are resets.
    - `SILENT`: anything else. An edge count alone states no reset, and a second edge signal that no condition
      tests may be a reset or a second clock, so it is not taken for either.

    With `tree` given, a stated reset whose stating predicate is written in a macro body is `EXPANDED`, carrying the
    macro and the place in its body; without it the result is `STATED`. Both count as stated (`is_stated`)."""
    edges = tuple(procedural_block_edge_events(raw))
    edge_class = edge_count_class(raw)
    if edge_class is EdgeCountClass.SYNC:
        tested = procedural_block_top_level_reset_names(raw)
        if tested:
            return _stated(raw, ResetStyle.SYNC, frozenset(tested), edges, tree)
    elif edge_class is EdgeCountClass.ASYNC:
        resets = procedural_block_async_reset_signals(raw)
        if resets:
            return _stated(raw, ResetStyle.ASYNC, frozenset(resets), edges, tree)
        implied = _resets_tested_elsewhere(raw, edges)
        if implied:
            return _classification(raw, Statedness.IMPLIED, ResetStyle.ASYNC, implied, edges)
    return ResetClassification(
        Statedness.SILENT, edges=edges, stating_predicates=tuple(procedural_block_reset_predicates(raw))
    )


def block_reset(ctx: "Context", vnode: "BaseVNode") -> ResetClassification:
    """The reset of the procedural block `vnode`: the one the walk classified for the block's frame, else classified
    now. A rule that targets a procedural block reads it here, so the block is classified once."""
    frame = getattr(ctx, "block_frame", None)
    if frame is not None and frame.block_raw is vnode.raw and isinstance(frame.reset, ResetClassification):
        return frame.reset
    return classify_reset(vnode.raw, getattr(vnode, "tree", None))


def module_async_reset_signals(module_raw: object) -> frozenset[str]:
    """The asynchronous resets the always blocks of a module state (`STATED` or `EXPANDED`): the signals a read of
    which, outside a reset test, `ASYNC_RESET_AS_DATA` reports. A reset only implied by the edge list is not here."""
    resets: set[str] = set()
    for member in getattr(module_raw, "members", None) or ():
        if getattr(member, "kind", None) in (ALWAYS_BLOCK_KIND, ALWAYS_FF_BLOCK_KIND):
            reset = classify_reset(member)
            if reset.is_stated and reset.is_async:
                resets |= reset.evidence
    return frozenset(resets)
