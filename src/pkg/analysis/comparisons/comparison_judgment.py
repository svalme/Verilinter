"""The judgment of a comparison site in one instance: the three facts the comparison rules report.

For each operand the instance gives a width and a signedness (`evaluate_shape` over the recorded shape, with the width of a
named constant whose type came from its own value left out) and, for a named constant, its value. From those and the facts the
syntax and the declarations gave (`ComparisonOperand`) the judgment says whether the operand widths differ or a literal is
outside the range of the other operand, whether the operands mix signed and unsigned in a way that changes the result, and
whether an unsigned operand is compared with the limit of its range. Nothing here reads a syntax tree or a scope.
"""
from __future__ import annotations

from dataclasses import dataclass

from ...vocabulary.expressions.operand_kind import OperandKind
from ..transfers.leaf_facts import LeafFacts
from ..expressions.width_shapes.constants import shape_constant
from ..expressions.width_shapes.evaluation import evaluate_shape
from ..expressions.width_shapes.model import Leaf
from .comparison_sites import ComparisonOperand, ComparisonOperator, ComparisonWidthSite

# the operator as seen with the variable on the left -> the operator when it is on the right
_MIRRORED = {
    ComparisonOperator.LESS: ComparisonOperator.GREATER,
    ComparisonOperator.LESS_EQUAL: ComparisonOperator.GREATER_EQUAL,
    ComparisonOperator.GREATER: ComparisonOperator.LESS,
    ComparisonOperator.GREATER_EQUAL: ComparisonOperator.LESS_EQUAL,
}


@dataclass(frozen=True)
class ComparisonJudgment:
    """What one instance says of one comparison site."""

    width_mismatch: bool  # the operand widths differ, or a literal is outside the range of the other operand
    signedness_mismatch: bool  # a signed and an unsigned operand are compared where it changes the result
    always_constant: bool  # an unsigned operand is compared with the limit of its range, so the result never changes


@dataclass(frozen=True)
class _Side:
    """One operand in one instance."""

    operand: ComparisonOperand
    width: int | None
    signed: bool | None
    is_checkable_constant: bool  # a named constant whose type was written or supplied by the language
    is_from_value: bool  # a named constant whose type came from its own value
    non_negative_fixed: bool  # a constant no instance can override, with a value that is not negative
    non_negative_signed: bool  # a signed operand whose compile-time value in this instance is not negative

    @property
    def is_literal(self) -> bool:
        return self.operand.kind is OperandKind.LITERAL

    @property
    def is_constant_symbol(self) -> bool:
        return self.operand.kind is OperandKind.CONSTANT_SYMBOL


def judge_comparison(site: ComparisonWidthSite, facts: LeafFacts, width_known: bool = True) -> ComparisonJudgment:
    """The judgment of `site` in the instance behind `facts`. An operand the instance gives no width or sign is unknown, and
    an unknown operand supports no finding. With `width_known` false (the walk's cap left the widths of the module
    incomplete) no operand has a width, and the sign, which the language fixes whatever the parameters are, still counts."""
    left, right = _side(site.left, facts, width_known), _side(site.right, facts, width_known)
    return ComparisonJudgment(
        _width_mismatch(left, right),
        _signedness_mismatch(site, left, right),
        _always_constant(site.operator, left, right),
    )


def _side(operand: ComparisonOperand, facts: LeafFacts, width_known: bool) -> _Side:
    def width_of(leaf: Leaf) -> tuple[int | None, bool] | None:
        fact = facts(leaf)
        return None if fact is None else (None if fact.from_value else fact.width, fact.signed)

    def constant_of(leaf: Leaf) -> int | None:
        fact = facts(leaf)
        return None if fact is None else fact.constant

    shape = operand.shape
    typed = None if shape is None else evaluate_shape(shape, width_of)
    from_value = False
    if shape is not None and isinstance(shape, Leaf) and operand.kind is OperandKind.CONSTANT_SYMBOL:
        fact = facts(shape)
        from_value = fact is not None and fact.from_value
    value = None if shape is None else shape_constant(shape, constant_of)
    constant = value if operand.is_fixed_constant else None
    # the value of an operand that is not fixed (a parameter, an expression of parameters) is the instance's: it counts only when
    # the walk gave the module's constants completely
    signed_value = typed is not None and typed.signed is True and value is not None and value >= 0 and width_known
    return _Side(
        operand,
        None if typed is None or not width_known else typed.width,
        None if typed is None else typed.signed,
        operand.kind is OperandKind.CONSTANT_SYMBOL and not from_value,
        from_value,
        constant is not None and constant >= 0,
        signed_value,
    )


def _out_of_range(width: int, signed: bool, value: int) -> bool:
    if not signed:
        return value < 0 or value.bit_length() > width
    return value < -(1 << (width - 1)) or value > (1 << (width - 1)) - 1


def _width_mismatch(left: _Side, right: _Side) -> bool:
    if left.width is not None and right.width is not None:
        return left.width != right.width
    for known, other in ((left, right), (right, left)):
        if known.width is not None and known.width > 0 and other.is_literal and other.operand.value is not None:
            return _out_of_range(known.width, bool(known.signed), other.operand.value)
    return False


def _signedness_mismatch(site: ComparisonWidthSite, left: _Side, right: _Side) -> bool:
    # a literal that is not negative reads the same signed or unsigned, unless it is written unsigned (`4'd5`)
    if any(s.is_literal and (s.operand.value or 0) >= 0 and s.signed is not False for s in (left, right)):
        return False
    # a negative literal has no sign for this rule: against an unsigned operand it is out of range, which the width rule
    # reports, so this rule does not report it a second time
    if any(s.is_literal and (s.operand.value or 0) < 0 for s in (left, right)):
        return False
    # a constant whose type came from its value has no declared sign; a written or language-supplied type does
    if any(s.is_constant_symbol and not s.is_checkable_constant for s in (left, right)):
        return False
    if left.non_negative_fixed or right.non_negative_fixed:
        return False
    # a signed value that is not negative in this instance reads the same converted to unsigned, so the mix changes no result
    if left.non_negative_signed or right.non_negative_signed:
        return False
    if left.operand.is_non_negative_loop_variable or right.operand.is_non_negative_loop_variable:
        return False
    if left.signed is None or right.signed is None or left.signed == right.signed:
        return False
    if site.operator.is_relational:
        return True
    # equal-width operands compare identically as signed or unsigned bit patterns
    return left.width is not None and right.width is not None and left.width != right.width


def _always_constant(operator: ComparisonOperator, left: _Side, right: _Side) -> bool:
    if operator not in _MIRRORED:
        return False
    for variable, limit, effective in ((left, right, operator), (right, left, _MIRRORED[operator])):
        if not limit.is_literal or limit.operand.value is None:
            continue
        if variable.is_constant_symbol and not variable.is_checkable_constant:
            continue
        width = variable.width
        if width is None or width <= 0 or variable.signed is None:
            continue
        constant = limit.operand.value
        bounded = variable.operand.kind is OperandKind.WIDTH_BOUNDED or variable.is_checkable_constant
        if variable.signed:
            # a signed literal against a signed operand is a signed comparison; an unsigned literal (`4'd7`) makes it unsigned
            if limit.signed is False or not bounded:
                continue
            low, high = -(1 << (width - 1)), (1 << (width - 1)) - 1
            if low <= constant <= high and _is_signed_limit(effective, constant, low, high):
                return True
            continue
        high = (1 << width) - 1
        if 0 <= constant <= high and _is_limit(effective, constant, high, bounded):
            return True
    return False


def _is_signed_limit(operator: ComparisonOperator, constant: int, low: int, high: int) -> bool:
    """True when `variable <operator> constant` has one outcome for every value in `[low, high]`, the range of a signed
    operand whose width bounds it."""
    if operator in (ComparisonOperator.LESS, ComparisonOperator.GREATER_EQUAL):
        return constant == low
    return constant == high


def _is_limit(operator: ComparisonOperator, constant: int, high: int, bounded: bool) -> bool:
    """True when `variable <operator> constant` has one outcome for every value in `[0, high]`. The lower bound of an
    unsigned operand always holds; the upper bound needs a `bounded` operand."""
    if operator in (ComparisonOperator.LESS, ComparisonOperator.GREATER_EQUAL):
        return constant == 0
    if not bounded:
        return False
    return operator in (ComparisonOperator.LESS_EQUAL, ComparisonOperator.GREATER) and constant == high
