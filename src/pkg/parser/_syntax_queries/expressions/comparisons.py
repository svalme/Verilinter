"""Comparison expressions: the operands of a comparison, and the equality test against an explicit `x` or `z` literal."""
from __future__ import annotations

from ..node_kind_checks import is_comparison_expression
from ...syntax_kinds import EQUALITY_EXPRESSION_KIND, INEQUALITY_EXPRESSION_KIND
from ..literals import is_explicit_xz_literal
from ...node_access import kind_of


def comparison_operands(raw: object) -> tuple[object, object, str] | None:
    """If `raw` is a comparison expression, return `(left, right, op_text)`, else `None`."""
    if not is_comparison_expression(raw):
        return None
    left = getattr(raw, "left", None)
    right = getattr(raw, "right", None)
    op_token = getattr(raw, "operatorToken", None)
    op_text = str(op_token).strip() if op_token is not None else ""
    return left, right, op_text


def is_xz_equality_comparison(raw: object) -> bool:
    """True if `raw` is a plain `==`/`!=` (EqualityExpression/InequalityExpression
    -- distinct SyntaxKinds from case-equality `===`/`!==` and wildcard-equality
    `==?`/`!=?`) comparing against an explicit X/Z literal on either side.
    """
    if kind_of(raw) not in (EQUALITY_EXPRESSION_KIND, INEQUALITY_EXPRESSION_KIND):
        return False
    left = getattr(raw, "left", None)
    right = getattr(raw, "right", None)
    return is_explicit_xz_literal(left) or is_explicit_xz_literal(right)
