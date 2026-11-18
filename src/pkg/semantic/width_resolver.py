"""Answers the width of an expression and says where the answer came from.

Three sources, asked in this order: slang's elaborated width when every instance of the enclosing module
agrees, the set of widths when they do not, and the estimator (which evaluates with the parameter values
the module declares) when slang has no entry for the expression. A reader that cares how sure the width is
reads `source`; one that only needs a number reads `width`. The resolver reads; it never changes the symbol
table or the record."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from ..parser.elaborated_widths import ElaboratedWidths
from ..parser.syntax import (
    has_operand_determined_sign,
    has_self_determined_type,
    natural_expression_width_and_signed,
    unwrap_parentheses,
)
from .scope import width_record_of

Estimator = Callable[[object, object, object], tuple[int | None, bool | None]]


class WidthSource(StrEnum):
    ELABORATED = "elaborated"  # slang computed it, and every instance gave the same width
    INSTANCES_DISAGREE = "instances_disagree"  # slang computed it per instance and the instances differ
    ESTIMATOR_DEFAULTS = "estimator_defaults"  # slang has no entry; the estimator used the declared parameter values
    UNKNOWN = "unknown"  # neither source knows


@dataclass(frozen=True)
class ResolvedWidth:
    source: WidthSource
    width: int | None  # the one width, or None for INSTANCES_DISAGREE and UNKNOWN
    signed: bool | None
    elaborated_widths: frozenset[int]  # every width slang gave; empty when it has no entry
    estimator_width: int | None  # the estimator's answer, kept so a comparison can see both
    estimator_signed: bool | None = None


class WidthResolver:
    def __init__(self, record: ElaboratedWidths | None, estimator: Estimator = natural_expression_width_and_signed) -> None:
        self._record = record
        self._estimator = estimator

    def resolve(self, scope: object, expr: object, tree: object) -> ResolvedWidth:
        estimator_width, estimator_signed = self._estimator(scope, expr, tree)
        found = None
        # slang has no node for the parentheses, so the record is asked about the expression inside them
        inner = unwrap_parentheses(expr)
        if self._record is not None and not self._record.is_macro_expansion(inner, tree):
            found = self._record.widths_for(inner, tree)
        if found is None:
            source = WidthSource.ESTIMATOR_DEFAULTS if estimator_width is not None else WidthSource.UNKNOWN
            return ResolvedWidth(source, estimator_width, estimator_signed, frozenset(), estimator_width, estimator_signed)
        if found.width is None:
            return ResolvedWidth(WidthSource.INSTANCES_DISAGREE, None, found.is_signed, found.widths, estimator_width, estimator_signed)
        return ResolvedWidth(WidthSource.ELABORATED, found.width, found.is_signed, found.widths, estimator_width, estimator_signed)


def file_width_and_signed(
    scope: object, expr: object, tree: object, estimator: Estimator = natural_expression_width_and_signed
) -> tuple[int | None, bool | None]:
    """The width and signedness of `expr` for a walk rule: slang's answer from the file's width record when the
    expression is self-determined and every instance in the file agrees, otherwise `estimator`'s."""
    record = width_record_of(scope)
    if record is None or not has_self_determined_type(expr):
        return estimator(scope, expr, tree)
    resolved = WidthResolver(record, estimator).resolve(scope, expr, tree)
    if resolved.source is WidthSource.ELABORATED:
        return resolved.width, resolved.signed if resolved.signed is not None else resolved.estimator_signed
    return resolved.estimator_width, resolved.estimator_signed


def file_signed(
    scope: object, expr: object, tree: object, estimator: Estimator = natural_expression_width_and_signed
) -> bool | None:
    """The signedness of `expr` for a walk rule: slang's answer from the file's width record when every instance
    in the file agrees, otherwise `estimator`'s. Unlike the width, the sign of an operator expression does not
    depend on its context, so the record answers for those too."""
    estimated = estimator(scope, expr, tree)[1]
    record = width_record_of(scope)
    inner = unwrap_parentheses(expr)
    if record is None or not has_operand_determined_sign(inner) or record.is_macro_expansion(inner, tree):
        return estimated
    found = record.widths_for(inner, tree)
    if found is None or found.is_signed is None:
        return estimated
    return found.is_signed
