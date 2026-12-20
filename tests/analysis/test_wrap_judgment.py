"""Whether a sum or a difference can leave the range of its target in one instance: each case with its nearest pair."""
from __future__ import annotations

from src.pkg.analysis.assignments.width_judgment import AssignmentJudgment, judge_assignment
from src.pkg.analysis.transfers.leaf_facts import LeafFact
from src.pkg.analysis.assignments.width_sites import AssignmentWidthSite
from src.pkg.analysis.expressions.width_shapes.model import BinaryShape, BinaryShapeOp, ConditionalShape, Leaf, WidthlessLiteral
from src.pkg.semantic.models.assignment_record import AssignmentKind
from src.pkg.source_keys.keys import SourcePosition

TARGET = Leaf("f.sv", (0, 1), True)
A = Leaf("f.sv", (10, 11), True)
B = Leaf("f.sv", (20, 21), True)
C = Leaf("f.sv", (30, 31), True)
N = Leaf("f.sv", (40, 41), True)  # a named constant
ADD, SUB = BinaryShapeOp.ADD, BinaryShapeOp.SUB
ONE = WidthlessLiteral(1, True)


def _facts(**by_name: tuple) -> object:
    leaves = {"t": TARGET, "a": A, "b": B, "c": C, "n": N}
    return {leaves[name]: LeafFact(*fact) for name, fact in by_name.items()}.get


def _wrap(rhs, target=(4, False), kind=AssignmentKind.CONTINUOUS, op=None, **values) -> tuple[bool, bool]:
    site = AssignmentWidthSite(SourcePosition("f.sv", 1, 1, 0), None, kind, TARGET, rhs, False, False, compound_op=op)
    judged = judge_assignment(site, _facts(t=target, **values))
    assert isinstance(judged, AssignmentJudgment)
    return judged.carries, judged.borrows


U4 = (4, False)
S4 = (4, True)


def test_a_sum_into_the_width_of_its_operands_carries() -> None:
    assert _wrap(BinaryShape(ADD, A, B), a=U4, b=U4) == (True, False)


def test_a_sum_into_one_bit_more_holds_the_carry() -> None:
    assert _wrap(BinaryShape(ADD, A, B), target=(5, False), a=U4, b=U4) == (False, False)


def test_three_terms_need_two_more_bits_not_one() -> None:
    chain = BinaryShape(ADD, BinaryShape(ADD, A, B), C)
    assert _wrap(chain, target=(5, False), a=U4, b=U4, c=U4) == (True, False)
    assert _wrap(chain, target=(6, False), a=U4, b=U4, c=U4) == (False, False)


def test_an_operand_wider_than_the_target_is_left_to_the_truncation_rule() -> None:
    assert _wrap(BinaryShape(ADD, A, B), a=(8, False), b=U4) == (False, False)


def test_a_counter_increment_carries_and_adding_zero_does_not() -> None:
    assert _wrap(BinaryShape(ADD, A, ONE), a=U4) == (True, False)
    assert _wrap(BinaryShape(ADD, A, WidthlessLiteral(0, True)), a=U4) == (False, False)


def test_an_unsigned_difference_borrows_whatever_the_target_width() -> None:
    assert _wrap(BinaryShape(SUB, A, B), a=U4, b=U4) == (False, True)
    assert _wrap(BinaryShape(SUB, A, B), target=(8, False), a=U4, b=U4) == (False, True)


def test_a_difference_of_constants_that_is_not_negative_cannot_borrow_and_needs_no_variable() -> None:
    assert _wrap(BinaryShape(SUB, N, ONE), n=(32, True, 8)) == (False, False)
    assert _wrap(BinaryShape(SUB, N, ONE), n=(32, True, 0)) == (False, False)  # one value: no variable term that can wrap


def test_a_chain_of_constants_has_one_value_and_is_not_judged_even_when_it_leaves_the_range() -> None:
    assert _wrap(BinaryShape(SUB, N, WidthlessLiteral(5, False)), n=(4, False, 2)) == (False, False)
    assert _wrap(BinaryShape(ADD, N, N), n=(4, False, 12)) == (False, False)
    assert _wrap(BinaryShape(SUB, A, WidthlessLiteral(5, False)), a=U4) == (False, True)  # with a variable the same chain borrows


def test_a_variable_plus_a_negative_constant_difference_borrows() -> None:
    chain = BinaryShape(SUB, BinaryShape(ADD, A, N), ONE)
    assert _wrap(chain, a=U4, n=(32, True, 0)) == (False, True)
    assert _wrap(chain, a=U4, n=(32, True, 1)) == (False, False)  # a + 1 - 1 stays inside the range of `a`


def test_a_signed_sum_is_owned_by_the_carry_rule_and_a_signed_difference_by_the_borrow_rule() -> None:
    assert _wrap(BinaryShape(ADD, A, B), target=S4, a=S4, b=S4) == (True, False)
    assert _wrap(BinaryShape(SUB, A, B), target=S4, a=S4, b=S4) == (False, True)
    mixed = BinaryShape(SUB, BinaryShape(ADD, A, B), C)
    assert _wrap(mixed, target=S4, a=S4, b=S4, c=S4) == (True, False)


def test_a_signed_target_one_bit_wider_holds_every_sum_and_difference() -> None:
    assert _wrap(BinaryShape(ADD, A, B), target=(5, True), a=S4, b=S4) == (False, False)
    assert _wrap(BinaryShape(SUB, A, B), target=(5, True), a=S4, b=S4) == (False, False)


def test_a_compound_assignment_is_the_sum_of_the_target_and_the_right_side() -> None:
    assert _wrap(ONE, kind=AssignmentKind.COMPOUND, op=ADD) == (True, False)
    assert _wrap(ONE, kind=AssignmentKind.COMPOUND, op=SUB) == (False, True)
    assert _wrap(ONE, kind=AssignmentKind.COMPOUND, op=None) == (False, False)


def test_each_branch_of_a_conditional_is_judged_and_a_constant_condition_keeps_only_its_arm() -> None:
    cond = Leaf("f.sv", (50, 51), True)
    shape = ConditionalShape(BinaryShape(ADD, A, B), A, cond)
    site = AssignmentWidthSite(SourcePosition("f.sv", 1, 1, 0), None, AssignmentKind.CONTINUOUS, TARGET, shape, False, False)

    def judged(condition: int | None):
        table = {TARGET: LeafFact(4, False), A: LeafFact(4, False), B: LeafFact(4, False)}
        if condition is not None:
            table[cond] = LeafFact(1, False, condition)
        return judge_assignment(site, table.get)

    assert judged(None).carries and judged(1).carries
    assert not judged(0).carries
