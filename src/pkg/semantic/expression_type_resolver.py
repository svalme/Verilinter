"""The one place a walk rule asks what type an expression has.

A rule used to choose between the estimator and the file's width record itself, and each rule carried its own
policy for the cases that need one. The type resolver holds that policy once:

- a name, select, concatenation, cast or call has the width slang gives it; an operator expression is typed at the
  width its context wants, so its width stays the estimator's (IEEE 1800-2017 11.6.1);
- the signedness of an expression other than a literal with no width of its own is the one slang gives it, because
  the language fixes it from the operands alone (11.8.1). That holds for the right-hand side of an assignment. An
  operator expression that is itself an operand of another operator (an operand of a comparison, say) is typed with
  the type propagated from its sibling (11.8.2: if any operand is unsigned, all are), so only a name, select,
  concatenation, cast or call has its own sign there; a caller says so with `operand_of_operator`;
- a name whose type came from its value (`parameter N = 5`) has no width of its own (the resolver drops the entry);
  a name whose type was written, or filled in by the language (an enum with no base type is `int`, 6.19), has the width
  slang gives it;
- where slang has no entry (no record, a macro expansion, a branch no instance takes) the estimator answers.

A rule that needs a different fallback passes its own estimator."""
from __future__ import annotations

from dataclasses import dataclass

from ..parser.syntax import (
    evaluate_constant_expression,
    is_constant_symbol_operand,
    has_operand_determined_sign,
    has_self_determined_type,
    is_width_adaptive_literal,
    natural_expression_width_and_signed,
)
from ..parser.type_origin import TypeOrigin
from .expr_type import ExprType, WidthDetermination
from .scope import width_record_of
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
        resolved = WidthSourceResolver(self._record, estimator).resolve(scope, expr, tree)
        width = resolved.estimator_width
        source = WidthSource.ESTIMATOR_DEFAULTS if width is not None else WidthSource.UNKNOWN
        if resolved.source is WidthSource.ELABORATED and has_self_determined_type(expr):
            width, source = resolved.width, WidthSource.ELABORATED
        signed = resolved.estimator_signed
        own_sign = has_self_determined_type(expr) if operand_of_operator else has_operand_determined_sign(expr)
        if resolved.source is not WidthSource.UNKNOWN and resolved.elaborated_widths and own_sign:
            signed = resolved.signed if resolved.signed is not None else signed
        return TypedExpression(ExprType(width, signed, _determination(expr)), source, resolved.origin)

    def natural_width_and_signed(self, scope: object, expr: object, tree: object) -> tuple[int | None, bool | None]:
        """The arithmetic capacity of `expr` (full-product width for a product), with the width of each operand that
        is not itself arithmetic taken from `type_of`."""

        def leaf(leaf_scope: object, leaf_expr: object, leaf_tree: object, estimated: tuple[int | None, bool | None]):
            typed = self.type_of(
                leaf_scope, leaf_expr, leaf_tree, lambda _scope, _expr, _tree: estimated, operand_of_operator=True
            )
            if is_constant_symbol_operand(leaf_scope, leaf_expr):
                return self._constant_width(leaf_scope, leaf_expr, typed)
            return typed.width_and_signed

        return natural_expression_width_and_signed(scope, expr, tree, leaf)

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
