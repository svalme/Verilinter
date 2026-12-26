"""What an expression node is, without evaluating it: unwrapping parentheses, the operators whose width the context decides, width-bounded operands, and signedness casts."""
from __future__ import annotations

from ...traversal.visited_once import VisitedOnce
from ...syntax_kinds import (
    CONDITIONAL_EXPRESSION_KIND,
    SIGNED_CAST_EXPRESSION_KIND,
    CAST_EXPRESSION_KIND,
    CONCATENATION_EXPRESSION_KIND,
    CONTEXT_DETERMINED_EXPRESSION_KINDS,
    ELEMENT_SELECT_EXPRESSION_KIND,
    IDENTIFIER_NAME_KIND,
    IDENTIFIER_SELECT_NAME_KIND,
    SCOPED_NAME_KIND,
    INVOCATION_EXPRESSION_KIND,
    MULTIPLE_CONCATENATION_EXPRESSION_KIND,
    PARENTHESIZED_EXPRESSION_KIND,
    SHIFT_EXPRESSION_KINDS,
    SIMPLE_PROPERTY_EXPR_KIND,
    SIMPLE_SEQUENCE_EXPR_KIND,
)
from ...types import SyntaxNode
from ..node_kind_checks import is_unsized_literal, is_width_adaptive_literal
from ...node_access import kind_of


def conditional_arms(expr: object) -> tuple[object, object] | None:
    """The two arms `(when true, when false)` of a conditional expression `c ? a : b`, each with its parentheses
    removed, or None when `expr` is not a conditional expression."""
    expr = unwrap_parentheses(expr)
    if kind_of(expr) != CONDITIONAL_EXPRESSION_KIND:
        return None
    return unwrap_parentheses(getattr(expr, "left", None)), unwrap_parentheses(getattr(expr, "right", None))


_WRAPPER_KINDS = frozenset({PARENTHESIZED_EXPRESSION_KIND, SIMPLE_PROPERTY_EXPR_KIND, SIMPLE_SEQUENCE_EXPR_KIND})


def unwrap_parentheses(expr: object) -> object:
    """Recursively strip `ParenthesizedExpressionSyntax`, `SimplePropertyExprSyntax`,
    and `SimpleSequenceExprSyntax` wrappers down to the underlying expression. An expression that is not wrapped, nearly
    every one asked about, is returned after one kind read, with no record of visited nodes built."""
    if expr is None or kind_of(expr) not in _WRAPPER_KINDS:
        return expr
    seen = VisitedOnce()
    while expr is not None and seen.first_time(expr):
        kind = kind_of(expr)
        if kind == PARENTHESIZED_EXPRESSION_KIND:
            inner = getattr(expr, "expression", None)
            if inner is None:
                break
            expr = inner
        elif kind in (SIMPLE_PROPERTY_EXPR_KIND, SIMPLE_SEQUENCE_EXPR_KIND):
            inner = getattr(expr, "expr", None)
            if inner is None:
                break
            expr = inner
        else:
            break
    return expr


def is_context_determined_expression(expr: object) -> bool:
    """True when the outermost operator is `+`, `-`, `*` or a left shift.

    Such a result can need more bits than its operands, and its operands are evaluated at the width of the
    target, so a target wider than the estimated operand width is sized on purpose and is not a mismatch.
    """
    return kind_of(unwrap_parentheses(expr)) in CONTEXT_DETERMINED_EXPRESSION_KINDS


# Expressions whose type slang fixes from the expression itself. An operator expression (`+`, `|`, `?:`, a shift)
# is typed at the width its context wants, and an unsized literal has the width of its context, so a width slang
# gives them says nothing of the width they have of their own.
_SELF_DETERMINED_KINDS = frozenset(
    {
        IDENTIFIER_NAME_KIND,
        IDENTIFIER_SELECT_NAME_KIND,
        SCOPED_NAME_KIND,
        ELEMENT_SELECT_EXPRESSION_KIND,
        CONCATENATION_EXPRESSION_KIND,
        MULTIPLE_CONCATENATION_EXPRESSION_KIND,
        CAST_EXPRESSION_KIND,
        SIGNED_CAST_EXPRESSION_KIND,
        INVOCATION_EXPRESSION_KIND,
    }
)


def has_self_determined_type(expr: object) -> bool:
    """True when the type slang gives `expr` is the type the expression has of its own: a name, select,
    concatenation, cast or call. False for an operator expression and an unsized literal, which take their width
    from the context."""
    return kind_of(unwrap_parentheses(expr)) in _SELF_DETERMINED_KINDS


def has_operand_determined_sign(expr: object) -> bool:
    """True when the signedness slang gives `expr` is the one the language gives it from its operands alone
    (the type of an expression does not depend on its context, only its size does), so
    an operator expression qualifies as well as a name or a select. False for a literal with no width of its
    own, whose sign is compared by the caller's own rule."""
    return not is_width_adaptive_operand(expr)


def is_width_adaptive_operand(expr: object) -> bool:
    """True when `expr`, with its parentheses removed, is a literal with no width of its own (`'0`, `'1`, `0`).
    The width of what it is connected or assigned to decides how many bits it fills."""
    return is_width_adaptive_literal(unwrap_parentheses(expr))


def is_width_bounded_operand(expr: object) -> bool:
    """True for a name, select or concatenation: a value limited to its declared width.

    An arithmetic result such as `a + b` is evaluated at the context width, so it can exceed the
    width its operands suggest and is not bounded in this sense.
    """
    kind = kind_of(unwrap_parentheses(expr))
    return kind in (
        IDENTIFIER_NAME_KIND,
        IDENTIFIER_SELECT_NAME_KIND,
        SCOPED_NAME_KIND,
        ELEMENT_SELECT_EXPRESSION_KIND,
        CONCATENATION_EXPRESSION_KIND,
    )


def is_sign_neutral_expression(expr: object) -> bool:
    """True when the signedness of `expr` cannot change what it means: an unsized decimal literal, which is
    signed by the language but reads the same value in a signed or an unsigned context. Signedness-mismatch
    rules ask this before comparing signedness, so each of them need not decide it again. A shift takes
    its signedness from the shifted operand, so `1 << n` is neutral too."""
    seen = VisitedOnce()
    while True:
        expr = unwrap_parentheses(expr)
        if kind_of(expr) not in SHIFT_EXPRESSION_KINDS:
            return is_unsized_literal(expr)
        if not seen.first_time(expr):
            return False
        expr = getattr(expr, "left", None)


def signedness_cast(expr: object) -> tuple[object, bool] | None:
    """Recognize the width-preserving signedness casts structurally: the system functions `$signed(x)` and
    `$unsigned(x)` and the keyword forms `signed'(x)` and `unsigned'(x)`. Returns the argument and whether the result
    is signed."""
    if kind_of(expr) == SIGNED_CAST_EXPRESSION_KIND:
        argument = getattr(expr, "inner", None)
        signing = getattr(getattr(expr, "signing", None), "valueText", None)
        return (argument, signing == "signed") if isinstance(argument, SyntaxNode) and signing in ("signed", "unsigned") else None
    if kind_of(expr) != INVOCATION_EXPRESSION_KIND:
        return None
    token = getattr(getattr(expr, "left", None), "systemIdentifier", None)
    name = getattr(token, "valueText", None)
    if name not in ("$signed", "$unsigned"):
        return None
    parameters = getattr(getattr(expr, "arguments", None), "parameters", ())
    if len(parameters) != 1:
        return None
    argument = getattr(parameters[0], "expr", None)
    return (argument, name == "$signed") if isinstance(argument, SyntaxNode) else None


def has_explicit_signedness_cast(expr: object) -> bool:
    """Whether a cast explicitly sets result signedness, including a shift LHS."""
    seen = VisitedOnce()
    while True:
        expr = unwrap_parentheses(expr)
        if signedness_cast(expr) is not None:
            return True
        if kind_of(expr) not in SHIFT_EXPRESSION_KINDS or not seen.first_time(expr):
            return False
        expr = getattr(expr, "left", None)
