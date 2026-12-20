"""The shape evaluation gives the same operator width and signedness as the compiler, for every sized operator."""
from __future__ import annotations

import itertools

import pyslang as sl
import pytest

from src.pkg.analysis.expressions.width_shapes.evaluation import evaluate_shape
from src.pkg.analysis.expressions.width_shapes.model import (
    BinaryShape,
    BinaryShapeOp,
    ConditionalShape,
    Leaf,
    UnaryShape,
    UnaryShapeOp,
)

_OPERANDS = {  # name -> (width, signed)
    "a": (8, False),
    "b": (4, False),
    "sa": (8, True),
    "sb": (4, True),
}
_DECLARATIONS = (
    "logic [7:0] a; logic [3:0] b; logic signed [7:0] sa; logic signed [3:0] sb; logic c;"
)
_EXPRESSION_KINDS = (sl.ExpressionKind.BinaryOp, sl.ExpressionKind.UnaryOp, sl.ExpressionKind.ConditionalOp)


def _leaf(name: str) -> Leaf:
    # The span stands for the operand's position; the lookup below is keyed by the same pair.
    index = list(_OPERANDS).index(name)
    return Leaf("f.sv", (index, index + 1), True)


def _lookup(span: tuple[int, int], is_name: bool) -> tuple[int, bool] | None:
    return list(_OPERANDS.values())[span[0]]


def _compiler_view(expression_text: str) -> tuple[int, bool]:
    """The compiler's width (ignoring the surrounding context) and signedness for the one operator in the text."""
    source = f"module m; {_DECLARATIONS} logic [31:0] o; assign o = {expression_text}; endmodule"
    compilation = sl.Compilation()
    compilation.addSyntaxTree(sl.SyntaxTree.fromText(source))
    assert not [d for d in compilation.getAllDiagnostics() if d.isError()]
    found: list[sl.Expression] = []

    def visit(node: object) -> None:
        if isinstance(node, sl.Expression) and node.kind in _EXPRESSION_KINDS:
            found.append(node)

    compilation.getRoot().visit(visit)
    assert len(found) == 1, expression_text
    return found[0].effectiveWidth, found[0].type.isSigned


_PAIRS = list(itertools.product(_OPERANDS, repeat=2))


@pytest.mark.parametrize("op", list(BinaryShapeOp))
@pytest.mark.parametrize("left,right", _PAIRS)
def test_binary_operator_matches_the_compiler(op: BinaryShapeOp, left: str, right: str) -> None:
    shape = BinaryShape(op, _leaf(left), _leaf(right))
    result = evaluate_shape(shape, lambda leaf: _lookup(leaf.span, leaf.is_name))
    assert result is not None
    assert (result.width, result.signed) == _compiler_view(f"{left} {op} {right}")


@pytest.mark.parametrize("op", list(UnaryShapeOp))
@pytest.mark.parametrize("operand", list(_OPERANDS))
def test_unary_operator_matches_the_compiler(op: UnaryShapeOp, operand: str) -> None:
    result = evaluate_shape(UnaryShape(op, _leaf(operand)), lambda leaf: _lookup(leaf.span, leaf.is_name))
    assert result is not None
    assert (result.width, result.signed) == _compiler_view(f"{op}{operand}")


@pytest.mark.parametrize("then,otherwise", _PAIRS)
def test_conditional_matches_the_compiler(then: str, otherwise: str) -> None:
    result = evaluate_shape(ConditionalShape(_leaf(then), _leaf(otherwise)), lambda leaf: _lookup(leaf.span, leaf.is_name))
    assert result is not None
    assert (result.width, result.signed) == _compiler_view(f"c ? {then} : {otherwise}")
