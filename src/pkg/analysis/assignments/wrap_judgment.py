"""Whether a sum or a difference in an assignment can wrap around the range of its target in one instance.

`ARITHMETIC_RESULT_TRUNCATION` asks whether the operands are wider than the target. This module asks the question that rule
leaves out: with a target as wide as the operands or wider, can the result still leave the range the target holds? Every term
of a chain of `+` and `-` has a range of values (a variable, the range its width and signedness give; a constant, its value in
the instance), and the range of the whole chain follows by interval arithmetic. A chain whose range reaches past the largest
value of the target loses a carry; one whose range reaches below the smallest value of an unsigned target (zero) borrows. A chain
of constants only has one value and no wrap to speak of, so a chain needs a term that is not a constant.

A signed chain leaves its range in either direction when it adds or subtracts, so one rule owns it: the carry rule when the
chain adds, the borrow rule when it only subtracts. An unsigned chain carries only upward and borrows only downward, so each
rule reads its own side.

It reads no syntax tree and no scope. A term the instance gives no width or sign makes the answer unknown (no verdict).
"""
from __future__ import annotations

from dataclasses import dataclass

from ..expressions.width_shapes.constants import ConstantLookup, shape_constant
from ..expressions.width_shapes.evaluation import LeafLookup, evaluate_shape
from ..expressions.width_shapes.model import MAX_SHAPE_DEPTH, BinaryShape, BinaryShapeOp, ConditionalShape, ExprShape
from ..transfers.width_capacity import evaluate_capacity

_SUM_OPS = (BinaryShapeOp.ADD, BinaryShapeOp.SUB)


@dataclass(frozen=True)
class WrapVerdict:
    """What one instance says of the sums and differences of one assignment."""

    carries: bool = False  # the result can be larger than the target holds
    borrows: bool = False  # the result can be smaller than the target holds


def judge_wrap(shape: ExprShape | None, target_width: int, widths: LeafLookup, constants: ConstantLookup) -> WrapVerdict:
    """The verdict of the value `shape` assigned to a target of `target_width` bits. `shape` is the value as the instance
    evaluates it (a constant condition has kept only its arm). Each branch of a conditional is judged as a chain of its own."""
    carries = borrows = False
    for chain in _chains(shape):
        verdict = _chain_verdict(chain, target_width, widths, constants)
        carries, borrows = carries or verdict.carries, borrows or verdict.borrows
    return WrapVerdict(carries, borrows)


def _chains(shape: ExprShape | None, depth: int = 0) -> list[BinaryShape]:
    """The outermost sums and differences of `shape`: the shape itself, or the branches of a conditional."""
    if depth >= MAX_SHAPE_DEPTH:
        return []
    if isinstance(shape, ConditionalShape):
        return _chains(shape.then, depth + 1) + _chains(shape.otherwise, depth + 1)
    if isinstance(shape, BinaryShape) and shape.op in _SUM_OPS:
        return [shape]
    return []


def _terms(chain: BinaryShape) -> tuple[list[tuple[bool, ExprShape]], int, int]:
    """The terms of a chain of `+` and `-` written left to right, each with whether it is added, and how many `+` and `-`
    operators the chain holds."""
    terms: list[tuple[bool, ExprShape]] = []
    adds = subtracts = 0
    pending: ExprShape = chain
    while isinstance(pending, BinaryShape) and pending.op in _SUM_OPS:
        added = pending.op is BinaryShapeOp.ADD
        adds, subtracts = adds + added, subtracts + (not added)
        terms.append((added, pending.right))
        pending = pending.left
    terms.append((True, pending))
    terms.reverse()
    return terms, adds, subtracts


def _chain_verdict(chain: BinaryShape, target_width: int, widths: LeafLookup, constants: ConstantLookup) -> WrapVerdict:
    capacity = evaluate_capacity(chain, widths, constants, floor=True)
    if capacity is None or capacity > target_width:
        return WrapVerdict()  # unknown, or wider than the target: `ARITHMETIC_RESULT_TRUNCATION` owns it
    terms, adds, subtracts = _terms(chain)
    low = high = 0
    varies = False
    signed = True
    for added, term in terms:
        shown = evaluate_shape(term, widths)
        if shown is None:
            return WrapVerdict()
        signed = signed and shown.signed
        fixed = shape_constant(term, constants)
        if fixed is not None:
            term_low = term_high = fixed
        else:
            term_width = evaluate_capacity(term, widths, constants, floor=True)
            if term_width is None or term_width <= 0:
                return WrapVerdict()
            varies = True
            term_low, term_high = (-(1 << (term_width - 1)), (1 << (term_width - 1)) - 1) if shown.signed else (0, (1 << term_width) - 1)
        low, high = (low + term_low, high + term_high) if added else (low - term_high, high - term_low)
    if not varies:
        return WrapVerdict()
    if signed:
        out = high > (1 << (target_width - 1)) - 1 or low < -(1 << (target_width - 1))
        return WrapVerdict(carries=out and adds > 0, borrows=out and adds == 0 and subtracts > 0)
    return WrapVerdict(carries=adds > 0 and high > (1 << target_width) - 1, borrows=subtracts > 0 and low < 0)
