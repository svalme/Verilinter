"""The one place a walk rule asks what type an expression has.

A rule used to choose between the estimator and the file's width record itself, and each rule carried its own
policy for the cases that need one. The type resolver holds that policy once:

- a name, select, concatenation, cast or call has the width slang gives it; an operator expression is typed at the
  width its context wants, so its width stays the estimator's;
- the signedness of an expression other than a literal with no width of its own is the one slang gives it, because
  the language fixes it from the operands alone. That holds for the right-hand side of an assignment. An
  operator expression that is itself an operand of another operator (an operand of a comparison, say) is typed with
  the type propagated from its sibling (if any operand is unsigned, all are), so only a name, select,
  concatenation, cast or call has its own sign there; a caller says so with `operand_of_operator`;
- a name whose type came from its value (`parameter N = 5`) has no width of its own (the resolver drops the entry);
  a name whose type was written, or filled in by the language (an enum with no base type is `int`), has the width
  slang gives it;
- where slang has no entry (no record, a macro expansion, a branch no instance takes) the estimator answers.

A rule that needs a different fallback passes its own estimator."""
from __future__ import annotations

from dataclasses import dataclass

from ..parser.syntax import (
    conditional_arms,
    evaluate_constant_expression,
    is_constant_symbol_operand,
    has_operand_determined_sign,
    has_self_determined_type,
    is_width_adaptive_literal,
    literal_width_and_signed,
    natural_expression_width_and_signed,
)
from ..parser.traversal.iterative_recursion import iterative
from ..parser.elaboration.type_origin import TypeOrigin
from ..semantic.expr_type import ExprType, WidthDetermination
from ..semantic.scope import width_record_of
from .width_source_resolver import Estimator, ResolvedWidth, WidthSourceResolver, WidthSource


@dataclass(frozen=True)
class TypedExpression:
    """The type of one expression and where it came from."""

    type: ExprType
    source: WidthSource  # which source gave the width
    origin: TypeOrigin | None  # for a named constant: how its type came about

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
    def __init__(self, record: object | None) -> None:
        self._record = record

    @property
    def has_record(self) -> bool:
        return self._record is not None

    def type_of(
        self,
        scope: object,
        expr: object,
        tree: object,
        estimator: Estimator = natural_expression_width_and_signed,
        operand_of_operator: bool = False,
    ) -> TypedExpression:
        return self._typed(scope, expr, tree, estimator, operand_of_operator)

    @iterative(node_arg="expr", default=lambda expr: TypedExpression(ExprType(None, None, _determination(expr)), WidthSource.UNKNOWN, None))
    def _typed(self, scope: object, expr: object, tree: object, estimator: Estimator, operand_of_operator: bool):
        resolved = WidthSourceResolver(self._record, estimator).resolve(scope, expr, tree)
        width = resolved.estimator_width
        source = WidthSource.ESTIMATOR_DEFAULTS if width is not None else WidthSource.UNKNOWN
        if resolved.source is WidthSource.ELABORATED and has_self_determined_type(expr):
            width, source = resolved.width, WidthSource.ELABORATED
        signed = resolved.estimator_signed
        own_sign = has_self_determined_type(expr) if operand_of_operator else has_operand_determined_sign(expr)
        if resolved.source is not WidthSource.UNKNOWN and resolved.elaborated_widths and own_sign:
            signed = resolved.signed if resolved.signed is not None else signed
        bound = None
        if width is None:
            bound = yield ExpressionTypeResolver._lower_bound.descend(self, scope, expr, tree, estimator, operand_of_operator)
        return TypedExpression(ExprType(width, signed, _determination(expr), bound), source, resolved.origin)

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

    def natural_width_and_signed(
        self, scope: object, expr: object, tree: object, floor: bool = False
    ) -> tuple[int | None, bool | None]:
        """The arithmetic capacity of `expr` (full-product width for a product), with the width of each operand that
        is not itself arithmetic taken from `type_of`. With `floor`, an operand that is a numeric literal with no width
        of its own adds nothing, so the answer is a lower bound on the capacity (`a8 + 1` has at least 8 bits)."""

        def leaf(leaf_scope: object, leaf_expr: object, leaf_tree: object, estimated: tuple[int | None, bool | None]):
            typed = self.type_of(
                leaf_scope, leaf_expr, leaf_tree, lambda _scope, _expr, _tree: estimated, operand_of_operator=True
            )
            if is_constant_symbol_operand(leaf_scope, leaf_expr):
                return self._constant_width(leaf_scope, leaf_expr, typed)
            return typed.width_and_signed

        return natural_expression_width_and_signed(scope, expr, tree, leaf, floor)

    def _constant_width(self, scope: object, expr: object, typed: TypedExpression) -> tuple[int | None, bool | None]:
        """The width a constant operand adds to an arithmetic result: the bits its value takes (`N = 2` takes two bits,
        whatever its declared type), because the question is whether bits can be lost. A value that is not known (an
        instance overrides it) falls back to the width of its type, which bounds it, so nothing is skipped."""
        value = evaluate_constant_expression(expr, scope=scope)
        if isinstance(value, int):
            bits = value.bit_length() if value >= 0 else (-value - 1).bit_length() + 1
            return max(1, bits), typed.signed
        return typed.width_and_signed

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
    if is_width_adaptive_literal(expr):
        return WidthDetermination.ADAPTS
    return WidthDetermination.SELF if has_self_determined_type(expr) else WidthDetermination.CONTEXT


def expression_type_resolver_of(scope: object) -> ExpressionTypeResolver:
    """The type resolver of the file `scope` belongs to: slang's widths when the file has a record, else the estimator."""
    return ExpressionTypeResolver(width_record_of(scope))
