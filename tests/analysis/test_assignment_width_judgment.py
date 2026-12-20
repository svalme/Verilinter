"""Judging an assignment width site in one instance: what each live rule reports, each case with its nearest clean pair."""
from __future__ import annotations

from src.pkg.analysis.assignments.width_judgment import AssignmentJudgment, judge_assignment
from src.pkg.analysis.transfers.leaf_facts import LeafFact
from src.pkg.analysis.assignments.width_sites import AssignmentWidthSite
from src.pkg.analysis.expressions.width_shapes.model import (
    BinaryShape,
    BinaryShapeOp,
    ConditionalShape,
    Leaf,
    UnaryShape,
    UnaryShapeOp,
    WidthlessLiteral,
)
from src.pkg.semantic.models.assignment_record import AssignmentKind
from src.pkg.source_keys.keys import SourcePosition

TARGET = Leaf("f.sv", (0, 1), True)
A = Leaf("f.sv", (10, 11), True)
B = Leaf("f.sv", (20, 21), True)
CONCAT = Leaf("f.sv", (30, 36), False)  # a concatenation: one leaf, its own width


def site(rhs, kind=AssignmentKind.CONTINUOUS, cast=False, neutral=False, lhs=TARGET) -> AssignmentWidthSite:
    return AssignmentWidthSite(SourcePosition("f.sv", 1, 1, 0), None, kind, lhs, rhs, cast, neutral)


def facts(**by_name: tuple) -> object:
    """Facts by leaf: `t`, `a`, `b`, `c` are TARGET, A, B, CONCAT; a tuple is `(width, signed[, constant])`."""
    leaves = {"t": TARGET, "a": A, "b": B, "c": CONCAT}
    table = {leaves[name]: LeafFact(*fact) for name, fact in by_name.items()}
    return table.get


def judged(rhs, target=(8, False), **options) -> AssignmentJudgment | None:
    values = options.pop("values")
    return judge_assignment(site(rhs, **options), facts(t=target, **values))


def test_equal_widths_are_fine() -> None:
    assert judged(A, values={"a": (8, False)}) == AssignmentJudgment()


def test_a_narrower_value_is_a_width_mismatch_and_not_a_truncation() -> None:
    result = judged(A, values={"a": (4, False)})
    assert result.width == (8, 4)
    assert not result.truncates


def test_a_wider_value_is_a_truncation() -> None:
    result = judged(A, values={"a": (12, False)})
    assert result.width == (8, 12)
    assert result.truncates


def test_the_same_value_judges_differently_in_two_instances() -> None:
    narrow, wide = {"a": (4, False)}, {"a": (8, False)}
    assert judged(A, values=narrow).width == (8, 4)
    assert judged(A, values=wide).width is None


def test_a_leaf_the_instance_does_not_know_makes_the_site_unknown() -> None:
    assert judge_assignment(site(A), facts(t=(8, False))) is None
    assert judge_assignment(site(A), facts(a=(8, False))) is None
    assert judge_assignment(site(BinaryShape(BinaryShapeOp.ADD, A, B)), facts(t=(8, False), a=(8, False))) is None


def test_a_site_with_a_side_not_recorded_is_unknown() -> None:
    assert judge_assignment(site(None), facts(t=(8, False))) is None
    assert judge_assignment(site(A, lhs=None), facts(a=(8, False))) is None


def test_an_operator_result_is_sized_by_a_wider_target() -> None:
    values = {"a": (4, False), "b": (4, False)}
    assert judged(BinaryShape(BinaryShapeOp.ADD, A, B), values=values).width is None
    assert judged(BinaryShape(BinaryShapeOp.ADD, A, B), target=(2, False), values=values).width == (2, 4)


def test_a_self_determined_value_of_the_same_width_is_not_sized_by_the_target() -> None:
    assert judged(CONCAT, values={"c": (4, False)}).width == (8, 4)


def test_an_operator_that_does_not_outgrow_its_operands_is_not_sized_by_the_target() -> None:
    values = {"a": (4, False), "b": (4, False)}
    assert judged(BinaryShape(BinaryShapeOp.BIT_AND, A, B), values=values).width == (8, 4)
    assert judged(BinaryShape(BinaryShapeOp.MUL, A, B), values=values).width is None
    assert judged(BinaryShape(BinaryShapeOp.SHIFT_LEFT, A, B), values=values).width is None
    assert judged(BinaryShape(BinaryShapeOp.SHIFT_RIGHT, A, B), values=values).width == (8, 4)


def test_a_compound_assignment_reports_only_a_wider_value() -> None:
    assert judged(A, kind=AssignmentKind.COMPOUND, values={"a": (4, False)}).width is None
    assert judged(A, kind=AssignmentKind.COMPOUND, values={"a": (12, False)}).width == (8, 12)


def test_an_explicit_signedness_cast_excuses_only_a_narrower_value() -> None:
    assert judged(A, cast=True, values={"a": (4, True)}).width is None
    assert judged(A, cast=True, values={"a": (12, True)}).width == (8, 12)


def test_a_conditional_with_an_unsized_arm_reports_when_its_floor_exceeds_the_target() -> None:
    shape = ConditionalShape(A, WidthlessLiteral(0, True))
    assert judged(shape, values={"a": (12, False)}).width == (8, 12)
    assert judged(shape, values={"a": (8, False)}).width is None
    assert judged(shape, values={"a": (4, False)}).width is None


def test_an_unsized_literal_alone_has_no_width_to_judge() -> None:
    assert judged(WidthlessLiteral(5, True), values={}).width is None


def test_signed_into_unsigned_is_a_signedness_mismatch() -> None:
    assert judged(A, values={"a": (8, True)}).signedness == (False, True)
    assert judged(A, values={"a": (8, False)}).signedness is None
    assert judged(A, target=(8, True), values={"a": (8, True)}).signedness is None


def test_a_cast_a_neutral_value_and_a_compound_assignment_have_no_signedness_verdict() -> None:
    values = {"a": (8, True)}
    assert judged(A, cast=True, values=values).signedness is None
    assert judged(A, neutral=True, values=values).signedness is None
    assert judged(A, kind=AssignmentKind.COMPOUND, values=values).signedness is None


def test_a_signed_constant_that_is_not_negative_reads_the_same_unsigned() -> None:
    assert judged(A, values={"a": (8, True, 5)}).signedness is None
    assert judged(A, values={"a": (8, True, 0)}).signedness is None
    assert judged(A, values={"a": (8, True, -1)}).signedness == (False, True)
    assert judged(A, values={"a": (8, True)}).signedness == (False, True)


def test_the_exemption_is_decided_by_the_instance_value() -> None:
    assert judged(A, values={"a": (8, True, 3)}).signedness is None
    assert judged(A, values={"a": (8, True, -3)}).signedness == (False, True)


def test_a_conditional_of_constants_is_exempt_only_when_every_arm_is() -> None:
    shape = ConditionalShape(A, B)
    both = {"a": (8, True, 8), "b": (8, True, 9)}
    assert judged(shape, values=both).signedness is None
    assert judged(shape, values={"a": (8, True, 8), "b": (8, True)}).signedness == (False, True)
    assert judged(shape, values={"a": (8, True, 8), "b": (8, True, -9)}).signedness == (False, True)


def test_a_constant_expression_is_computed_from_its_constants() -> None:
    shape = BinaryShape(BinaryShapeOp.SUB, BinaryShape(BinaryShapeOp.POWER, WidthlessLiteral(2, True), WidthlessLiteral(31, True)), WidthlessLiteral(1, True))
    assert judged(shape, values={}).signedness is None
    assert judged(UnaryShape(UnaryShapeOp.MINUS, A), values={"a": (8, True, 5)}).signedness == (False, True)
    assert judged(UnaryShape(UnaryShapeOp.BIT_NOT, A), values={"a": (8, True, 0)}).signedness == (False, True)


def test_a_runtime_operator_over_constants_is_not_exempt() -> None:
    shape = BinaryShape(BinaryShapeOp.ADD, A, B)
    assert judged(shape, values={"a": (8, True, 1), "b": (8, True)}).signedness == (False, True)
    assert judged(shape, values={"a": (8, True, 1), "b": (8, True, 2)}).signedness is None


def test_a_constant_whose_type_came_from_its_value_has_no_width_of_its_own() -> None:
    from_value = {"a": (32, True, 5, True)}
    assert judged(A, values=from_value).width is None  # a 32-bit untyped parameter into 8 bits: it adapts, as `5` does
    assert judged(A, values={"a": (32, True, 5, False)}).width == (8, 32)  # the same fact with a written type is judged


def test_a_constant_whose_type_came_from_its_value_is_still_judged_for_signedness_by_its_value() -> None:
    assert judged(A, values={"a": (32, True, 5, True)}).signedness is None
    assert judged(A, values={"a": (32, True, -5, True)}).signedness == (False, True)


def test_a_conditional_of_a_value_typed_constant_and_a_sized_value_floors_at_the_sized_one() -> None:
    shape = ConditionalShape(A, B)
    result = judged(shape, values={"a": (32, True, 5, True), "b": (12, False)})
    assert result.width == (8, 12)
