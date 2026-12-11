"""The one place a walk rule asks what type an expression has.

A rule used to choose between the estimator and a width record itself, and each rule carried its own policy for the
cases that need one. The type resolver holds that policy once:

- the width and sign of an expression are the estimator's, and a caller that has a better answer for a kind of
  expression passes its own estimator;
- how the expression's width is decided (`WidthDetermination`) is read from its syntax: a literal with no width of its
  own adapts to its context, an operator expression takes the width its context wants, and a name, select,
  concatenation, cast or call has a width of its own;
- an expression with no width that is a conditional with a widthless literal arm has the widest other arm as a lower
  bound.

The widths of the elaborated instances are judged in Stage 2 from the combinations, not here."""
from __future__ import annotations

from dataclasses import dataclass

from collections.abc import Callable
from enum import StrEnum

from ..parser.syntax import conditional_arms, has_self_determined_type, is_width_adaptive_operand, literal_width_and_signed
from ..analysis.expressions.width_estimators import natural_expression_width_and_signed
from ..caching.node_cache import MISSING, extract_module_cache, node_cache_get, node_cache_put
from ..caching.tags import cache_tag
from ..parser.traversal.iterative_recursion import iterative
from ..semantic.expr_type import ExprType, WidthDetermination

Estimator = Callable[[object, object, object], tuple[int | None, bool | None]]

_EXPR_TYPE_CACHE_TAG = cache_tag("expression_type", __name__)


class WidthSource(StrEnum):
    ESTIMATOR_DEFAULTS = "estimator_defaults"  # the estimator used the parameter values the module declares
    UNKNOWN = "unknown"  # the estimator has no answer


@dataclass(frozen=True)
class FixedEstimate:
    """Hashable constant estimator `(width, signed)` so repeated callers share cached `type_of` results."""

    width: int | None
    signed: bool | None

    def __call__(self, _scope: object, _expr: object, _tree: object) -> tuple[int | None, bool | None]:
        return self.width, self.signed


@dataclass(frozen=True)
class TypedExpression:
    """The type of one expression and where it came from."""

    type: ExprType
    source: WidthSource  # whether the estimator gave a width

    @property
    def width(self) -> int | None:
        return self.type.width

    @property
    def signed(self) -> bool | None:
        return self.type.signed

    @property
    def width_and_signed(self) -> tuple[int | None, bool | None]:
        return self.type.width, self.type.signed


class ExpressionTypeResolver:
    def __init__(self, cache: object | None = None) -> None:
        self._cache = extract_module_cache(cache) if cache is not None else None

    def type_of(
        self,
        scope: object,
        expr: object,
        tree: object,
        estimator: Estimator = natural_expression_width_and_signed,
        operand_of_operator: bool = False,
    ) -> TypedExpression:
        bucket: list[tuple[object, object, Estimator, bool, TypedExpression]] | None = None
        if self._cache is not None:
            cached = node_cache_get(self._cache, _EXPR_TYPE_CACHE_TAG, expr)
            if cached is MISSING:
                bucket = []
                node_cache_put(self._cache, _EXPR_TYPE_CACHE_TAG, expr, bucket)
            else:
                bucket = cached  # type: ignore[assignment]
                for sc, tr, est, op, value in bucket:
                    if sc is scope and tr is tree and est == estimator and op == operand_of_operator:
                        return value
        result = self._typed(scope, expr, tree, estimator, operand_of_operator)
        if bucket is not None:
            bucket.append((scope, tree, estimator, operand_of_operator, result))
        return result

    @iterative(node_arg="expr", default=lambda expr: TypedExpression(ExprType(None, None, _determination(expr)), WidthSource.UNKNOWN))
    def _typed(self, scope: object, expr: object, tree: object, estimator: Estimator, operand_of_operator: bool):
        width, signed = estimator(scope, expr, tree)
        source = WidthSource.ESTIMATOR_DEFAULTS if width is not None else WidthSource.UNKNOWN
        bound = None
        if width is None:
            bound = yield ExpressionTypeResolver._lower_bound.descend(self, scope, expr, tree, estimator, operand_of_operator)
        return TypedExpression(ExprType(width, signed, _determination(expr), bound), source)

    @iterative(node_arg="expr", default=None)
    def _lower_bound(self, scope: object, expr: object, tree: object, estimator: Estimator, operand_of_operator: bool) -> int | None:
        """For an expression with no width, how many bits it is known to have at least, or None.

        A conditional with an arm that is a numeric literal with no width of its own (`0`, `'0`) has no width, but
        when each other arm has a width or a bound, the widest of them is a floor for the value transferred: the
        literal takes the width the context gives it, and the other arm hands over all its bits when selected. An
        arm that has neither a width nor a bound (an unresolved name) leaves the conditional without one."""
        arms = conditional_arms(expr)
        if arms is None:
            return None
        floors: list[int] = []
        saw_widthless_literal = False
        for arm in arms:
            literal = literal_width_and_signed(arm)
            if literal is not None and literal[0] is None:
                saw_widthless_literal = True
                continue
            arm_type = (yield ExpressionTypeResolver._typed.descend(self, scope, arm, tree, estimator, operand_of_operator)).type
            known = arm_type.width if arm_type.is_width_known else arm_type.lower_bound
            if known is None:
                return None
            saw_widthless_literal = saw_widthless_literal or not arm_type.is_width_known
            floors.append(known)
        return max(floors) if saw_widthless_literal and floors else None

    def width_and_signed(
        self,
        scope: object,
        expr: object,
        tree: object,
        estimator: Estimator = natural_expression_width_and_signed,
        operand_of_operator: bool = False,
    ) -> tuple[int | None, bool | None]:
        typed = self.type_of(scope, expr, tree, estimator, operand_of_operator)
        return typed.width, typed.signed


def _determination(expr: object) -> WidthDetermination:
    if is_width_adaptive_operand(expr):
        return WidthDetermination.ADAPTS
    return WidthDetermination.SELF if has_self_determined_type(expr) else WidthDetermination.CONTEXT


def expression_type_resolver_of(scope: object, cache: object | None = None) -> ExpressionTypeResolver:
    """The type resolver for the expressions of `scope`."""
    return ExpressionTypeResolver(cache=cache)
