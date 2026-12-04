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
from ..node_kind_checks import is_unsized_literal


def conditional_arms(expr: object) -> tuple[object, object] | None:
    """The two arms `(when true, when false)` of a conditional expression `c ? a : b`, each with its parentheses
    removed, or None when `expr` is not a conditional expression."""
    expr = unwrap_parentheses(expr)
    if getattr(expr, "kind", None) != CONDITIONAL_EXPRESSION_KIND:
        return None
    return unwrap_parentheses(getattr(expr, "left", None)), unwrap_parentheses(getattr(expr, "right", None))


def unwrap_parentheses(expr: object) -> object:
    """Recursively strip `ParenthesizedExpressionSyntax`, `SimplePropertyExprSyntax`,
    and `SimpleSequenceExprSyntax` wrappers down to the underlying expression."""
    seen = VisitedOnce()
    while expr is not None and seen.first_time(expr):
        kind = getattr(expr, "kind", None)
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
    return getattr(unwrap_parentheses(expr), "kind", None) in CONTEXT_DETERMINED_EXPRESSION_KINDS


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
    return getattr(unwrap_parentheses(expr), "kind", None) in _SELF_DETERMINED_KINDS


def has_only_non_negative_constant_values(expr: object, scope: object = None) -> bool:
    """True when every value `expr` can take is a constant that is not negative: a constant expression whose
    evaluated value is non-negative (`2**31 - 1`, a parameter of known value), or a conditional whose arms all are
    (`c ? 8 : 9`). Such a value reads the same signed or unsigned, so its signedness changes nothing. `~0` is
    -1, so it does not qualify."""
    from .constant_evaluation import evaluate_constant_expression

    pending = [expr]
    seen = VisitedOnce()
    while pending:
        current = unwrap_parentheses(pending.pop())
        if getattr(current, "kind", None) == CONDITIONAL_EXPRESSION_KIND:
            arms = (getattr(current, "left", None), getattr(current, "right", None))
            if any(arm is None for arm in arms):
                return False
            if seen.first_time(current):
                pending.extend(arms)
            continue
        if not _only_fixed_constants(current, scope):
            return False
        value = evaluate_constant_expression(current, scope=scope)
        if not (isinstance(value, int) and value >= 0):
            return False
    return True


def _only_fixed_constants(expr: object, scope: object) -> bool:
    """True when every name in `expr` is a localparam or an enum member, whose value an instance cannot change."""
    from ...syntax_kinds import IDENTIFIER_NAME_KIND
    from ..shared import identifier_name
    from .symbol_resolution import resolve_symbol_in_scope

    pending = [expr]
    seen = VisitedOnce()
    while pending:
        node = pending.pop()
        if not seen.first_time(node):
            continue
        if getattr(node, "kind", None) == IDENTIFIER_NAME_KIND:
            symbol = resolve_symbol_in_scope(scope, identifier_name(node) or "")
            kind = getattr(getattr(symbol, "kind", None), "value", None)
            if symbol is None or not (getattr(symbol, "is_localparam", False) or kind == "enum_member"):
                return False
        if isinstance(node, SyntaxNode):
            pending.extend(child for child in node if isinstance(child, SyntaxNode))
    return True


def has_operand_determined_sign(expr: object) -> bool:
    """True when the signedness slang gives `expr` is the one the language gives it from its operands alone
    (the type of an expression does not depend on its context, only its size does), so
    an operator expression qualifies as well as a name or a select. False for a literal with no width of its
    own, whose sign is compared by the caller's own rule."""
    from ..literals import is_width_adaptive_literal

    return not is_width_adaptive_literal(expr)


def is_width_bounded_operand(expr: object) -> bool:
    """True for a name, select or concatenation: a value limited to its declared width.

    An arithmetic result such as `a + b` is evaluated at the context width, so it can exceed the
    width its operands suggest and is not bounded in this sense.
    """
    kind = getattr(unwrap_parentheses(expr), "kind", None)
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
        if getattr(expr, "kind", None) not in SHIFT_EXPRESSION_KINDS:
            return is_unsized_literal(expr)
        if not seen.first_time(expr):
            return False
        expr = getattr(expr, "left", None)


def signedness_cast(expr: object) -> tuple[object, bool] | None:
    """Recognize the width-preserving signedness casts structurally: the system functions `$signed(x)` and
    `$unsigned(x)` and the keyword forms `signed'(x)` and `unsigned'(x)`. Returns the argument and whether the result
    is signed."""
    if getattr(expr, "kind", None) == SIGNED_CAST_EXPRESSION_KIND:
        argument = getattr(expr, "inner", None)
        signing = getattr(getattr(expr, "signing", None), "valueText", None)
        return (argument, signing == "signed") if isinstance(argument, SyntaxNode) and signing in ("signed", "unsigned") else None
    if getattr(expr, "kind", None) != INVOCATION_EXPRESSION_KIND:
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
        if getattr(expr, "kind", None) not in SHIFT_EXPRESSION_KINDS or not seen.first_time(expr):
            return False
        expr = getattr(expr, "left", None)
