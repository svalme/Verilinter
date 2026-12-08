"""Answers the width of an expression and says where the answer came from.

Four sources, asked in this order: the elaboration limit, when the walk skipped bodies that could have given the
expression another width (the answer is then unresolved, whatever the walked bodies said and whatever the estimator
would say); slang's elaborated width when every instance of the enclosing module agrees; the set of widths when they
do not; and the estimator (which evaluates with the parameter values the module declares) when slang has no entry
for the expression. A reader that cares how sure the width is reads `source`; one that only needs a number reads
`width`. The resolver reads; it never changes the symbol table or the record."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from ..elaboration.elaborated_widths import ElaboratedWidths
from ..parser.syntax import unwrap_parentheses
from ..analysis.expressions.width_estimators import natural_expression_width_and_signed
from ..elaboration.type_origin import TypeOrigin

Estimator = Callable[[object, object, object], tuple[int | None, bool | None]]


class WidthSource(StrEnum):
    LIMITED = "limited"  # the walk stopped at its cap before every body that could change this width was walked
    ELABORATED = "elaborated"  # slang computed it, and every instance gave the same width
    INSTANCES_DISAGREE = "instances_disagree"  # slang computed it per instance and the instances differ
    ESTIMATOR_DEFAULTS = "estimator_defaults"  # slang has no entry; the estimator used the declared parameter values
    UNKNOWN = "unknown"  # neither source knows


@dataclass(frozen=True)
class ResolvedWidth:
    source: WidthSource
    width: int | None  # the one width, or None for LIMITED, INSTANCES_DISAGREE and UNKNOWN
    signed: bool | None
    elaborated_widths: frozenset[int]  # every width slang gave (for LIMITED, those of the bodies walked); empty when it has no entry
    estimator_width: int | None  # the estimator's answer, kept so a comparison can see both
    estimator_signed: bool | None = None
    origin: TypeOrigin | None = None  # how the type of a named constant came about, when slang had an entry


class WidthSourceResolver:
    def __init__(self, record: ElaboratedWidths | None, estimator: Estimator = natural_expression_width_and_signed) -> None:
        self._record = record
        self._estimator = estimator

    def resolve(self, scope: object, expr: object, tree: object, *, need_estimator: bool = True) -> ResolvedWidth:
        found = None
        # slang has no node for the parentheses, so the record is asked about the expression inside them
        inner = unwrap_parentheses(expr)
        if self._record is not None and not self._record.is_macro_expansion(inner, tree):
            found = self._record.widths_for(inner, tree)
            if self._record.is_limit_affected(inner, tree):
                # what was walked stays in `elaborated_widths`; no single width and no estimate stands in for the rest
                return ResolvedWidth(
                    WidthSource.LIMITED,
                    None,
                    found.is_signed if found is not None else None,
                    found.widths if found is not None else frozenset(),
                    None,
                    None,
                    found.origin if found is not None else None,
                )
        # a constant whose type came from its value has no width of its own: an override changes it
        if found is not None and found.origin is TypeOrigin.FROM_VALUE:
            found = None
        if found is None:
            estimator_width, estimator_signed = self._estimator(scope, expr, tree)
            source = WidthSource.ESTIMATOR_DEFAULTS if estimator_width is not None else WidthSource.UNKNOWN
            return ResolvedWidth(source, estimator_width, estimator_signed, frozenset(), estimator_width, estimator_signed)
        estimator_width, estimator_signed = self._estimator(scope, expr, tree) if need_estimator else (None, None)
        if found.width is None:
            return ResolvedWidth(WidthSource.INSTANCES_DISAGREE, None, found.is_signed, found.widths, estimator_width, estimator_signed, found.origin)
        return ResolvedWidth(WidthSource.ELABORATED, found.width, found.is_signed, found.widths, estimator_width, estimator_signed, found.origin)
