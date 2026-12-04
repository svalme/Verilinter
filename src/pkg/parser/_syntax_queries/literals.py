from ..syntax_kinds import (
    ASSIGNMENT_STATEMENT_PARENT_KINDS,
    CASEX_KEYWORD_TOKEN_KIND,
    CASEZ_KEYWORD_TOKEN_KIND,
    CONDITIONAL_EXPRESSION_KIND,
    FOR_LOOP_STATEMENT_KIND,
    INSIDE_EXPRESSION_KIND,
    INTEGER_LITERAL_EXPRESSION_KIND,
    INTEGER_VECTOR_EXPRESSION_KIND,
    LOOP_GENERATE_KIND,
    PARAMETER_DECLARATION_KINDS,
    ENUM_TYPE_KIND,
    SIMPLE_ASSIGNMENT_KINDS,
    STANDARD_CASE_ITEM_KIND,
    UNARY_MINUS_EXPRESSION_KIND,
    UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND,
    WILDCARD_EQUALITY_EXPRESSION_KIND,
    WILDCARD_INEQUALITY_EXPRESSION_KIND,
)
from ..types import DeclaratorNode
from ..traversal.visited_once import VisitedOnce
from .node_kind_checks import is_assignment_expression, is_unsized_literal


def is_loop_control_assignment(raw: object) -> bool:
    """True for an assignment in the header of a `for` loop or a loop generate (`i = 0`, `i = i + 1`,
    `i++`, `j += 1`): it counts the iterations, and the loop body writes the data. The cause is the parent
    construct: a header expression hangs off the loop statement, a body statement off an expression statement."""
    return is_assignment_expression(raw) and getattr(getattr(raw, "parent", None), "kind", None) in (
        FOR_LOOP_STATEMENT_KIND,
        LOOP_GENERATE_KIND,
    )


def is_assignment_inside_expression(raw: object) -> bool:
    """True for an assignment operator nested in a larger expression, e.g. `(a = b) ? x : y`."""
    if not is_assignment_expression(raw) or is_loop_control_assignment(raw):
        return False
    parent = getattr(raw, "parent", None)
    return parent is not None and getattr(parent, "kind", None) not in ASSIGNMENT_STATEMENT_PARENT_KINDS


def is_width_adaptive_literal(raw: object) -> bool:
    """True for a literal with no width of its own: an unbased unsized fill (`'0`, `'1`, `'x`, `'z`) or an
    unsized decimal (`0`). The width of what it is connected or assigned to decides how many bits it fills."""
    from .expressions.operand_shapes import unwrap_parentheses

    return getattr(unwrap_parentheses(raw), "kind", None) in (
        INTEGER_LITERAL_EXPRESSION_KIND,
        UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND,
    )


def is_unsized_literal_in_flagged_value_context(raw: object) -> bool:
    """True if `raw` is a plain, unsized, unbased decimal literal (`5`, not
    `8'd5`/`'hFF`/`'0` -- those are different SyntaxKinds entirely) that is the
    direct right-hand side of a blocking (`=`) or non-blocking (`<=`) assignment.
    A continuous `assign x = 5;` shares the identical AssignmentExpression node
    shape, so this one check covers both procedural and continuous assignment.

    Also covers variable/net initializers and port defaults. Parameter and
    enum-definition values are excluded: they define constants, rather than
    transferring an unsized value to a signal.

    Excludes a classic `for (i = 0; ...; i = i + 1)` loop header: its init/step
    clauses are ordinary AssignmentExpression/NonblockingAssignmentExpression
    nodes parented directly by ForLoopStatementSyntax, the same shape as an
    ordinary assignment statement. A `generate for` header needs no such
    exclusion -- LoopGenerateSyntax models its init/step via dedicated fields,
    never as a nested assignment expression, so it never reaches this check.
    """
    if not is_unsized_literal(raw):
        return False
    assignment = getattr(raw, "parent", None)
    declarator = getattr(assignment, "parent", None)
    if isinstance(declarator, DeclaratorNode) and getattr(assignment, "expr", None) is raw:
        ancestor = declarator.parent
        seen = VisitedOnce()
        while ancestor is not None and seen.first_time(ancestor):
            if getattr(ancestor, "kind", None) in (*PARAMETER_DECLARATION_KINDS, ENUM_TYPE_KIND, FOR_LOOP_STATEMENT_KIND):
                return False
            ancestor = getattr(ancestor, "parent", None)
        return ancestor is None
    if getattr(assignment, "kind", None) not in SIMPLE_ASSIGNMENT_KINDS:
        return False
    if getattr(assignment, "right", None) is not raw:
        return False
    if getattr(getattr(assignment, "parent", None), "kind", None) == FOR_LOOP_STATEMENT_KIND:
        return False
    return True


def sized_literal_overflow(raw: object) -> tuple[int, int] | None:
    """Return `(declared_width, minimum_required_width)` if `raw` is a
    fully-numeric (no `x`/`z`/`?`), unsigned sized literal (`4'hFF`) whose
    value needs more bits than its declared width, else `None`.

    First pass only covers unsigned literals -- a signed sized literal's
    (`4'shF`) two's-complement minimum-width math is a separate, more careful
    calculation not attempted here.
    """
    if getattr(raw, "kind", None) != INTEGER_VECTOR_EXPRESSION_KIND:
        return None

    size_token = getattr(raw, "size", None)
    base_token = getattr(raw, "base", None)
    value_token = getattr(raw, "value", None)
    if size_token is None or base_token is None or value_token is None:
        return None

    size_text = str(size_token).strip()
    base_text = str(base_token).strip().lstrip("'")
    value_text = str(value_token).strip().replace("_", "")
    if not size_text.isdigit() or not base_text:
        return None
    declared_width = int(size_text)

    if base_text[:1].lower() == "s":
        return None
    radix = {"b": 2, "o": 8, "d": 10, "h": 16}.get(base_text[-1:].lower())
    if radix is None or any(ch in "xz?" for ch in value_text.lower()):
        return None

    try:
        numeric_value = int(value_text, radix)
    except ValueError:
        return None

    minimum_width = max(numeric_value.bit_length(), 1)
    if minimum_width > declared_width:
        return declared_width, minimum_width
    return None


def _xz_literal_bit_text(raw: object) -> str | None:
    """Return the lowercase literal-value text for `raw` if it is an
    unbased-unsized literal (`'x`) or a sized vector literal (`4'bx01z`),
    else `None`. Shared text-extraction step for `is_explicit_xz_literal` and
    `has_casex_casez_wildcard_case_item`.
    """
    kind = getattr(raw, "kind", None)
    if kind == UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND:
        literal_token = getattr(raw, "literal", None)
        if literal_token is None:
            return None
        return str(literal_token).strip().lstrip("'").lower()
    if kind == INTEGER_VECTOR_EXPRESSION_KIND:
        value_token = getattr(raw, "value", None)
        if value_token is None:
            return None
        return str(value_token).strip().replace("_", "").lower()
    return None


def is_explicit_xz_literal(raw: object) -> bool:
    """True if `raw` is an unbased-unsized `'x`/`'z` literal, or a sized
    literal (`4'bx01z`) whose value contains an explicit x/z/? bit -- a value
    that can never occur on real synthesized hardware and defeats
    reset/comparison determinism if written directly into RTL as a value.
    """
    text = _xz_literal_bit_text(raw)
    if text is None:
        return False
    if getattr(raw, "kind", None) == UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND:
        return text in ("x", "z")
    return any(ch in "xz?" for ch in text)


def _is_wildcard_match_operand(raw: object) -> bool:
    """True if `raw` is part of a pattern that matches by wildcard: a `casez`/`casex` item
    expression, an operand of `==?`/`!=?`, or the right-hand set of `inside`."""
    child = raw
    parent = getattr(raw, "parent", None)
    seen = VisitedOnce()
    while parent is not None and seen.first_time(parent):
        kind = getattr(parent, "kind", None)
        if kind in (WILDCARD_EQUALITY_EXPRESSION_KIND, WILDCARD_INEQUALITY_EXPRESSION_KIND):
            return True
        if kind == INSIDE_EXPRESSION_KIND:
            return child is not getattr(parent, "expr", None)
        if kind == STANDARD_CASE_ITEM_KIND:
            statement = getattr(parent, "parent", None)
            style = getattr(getattr(statement, "caseKeyword", None), "kind", None)
            in_expressions = any(child is item for item in (getattr(parent, "expressions", None) or ()))
            return in_expressions and style in (CASEX_KEYWORD_TOKEN_KIND, CASEZ_KEYWORD_TOKEN_KIND)
        child, parent = parent, getattr(parent, "parent", None)
    return False


def is_explicit_xz_value_literal(raw: object) -> bool:
    """True if `raw` is an explicit x/z literal written as a value. Literals made only of `?`
    digits are wildcard notation, and x/z digits inside a wildcard-match pattern are the
    pattern itself, so neither counts."""
    if not is_explicit_xz_literal(raw):
        return False
    text = _xz_literal_bit_text(raw) or ""
    if not any(ch in "xz" for ch in text):
        return False
    return not _is_wildcard_match_operand(raw)


def is_all_wildcard_text(raw: object, wildcard_chars: str) -> bool:
    text = _xz_literal_bit_text(raw)
    return bool(text) and all(ch in wildcard_chars for ch in text)


def _unsigned_literal_integer_value(raw: object) -> int | None:
    """Return the numeric value of a plain unsized decimal literal or a
    fully-numeric unsigned sized literal, else `None`. Shared constant-folding
    step for `constant_integer_value`; a signed sized literal (`4'shF`) is
    skipped, the same conservative scope `sized_literal_overflow` uses."""
    if getattr(raw, "kind", None) == INTEGER_LITERAL_EXPRESSION_KIND:
        literal_token = getattr(raw, "literal", None)
        text = str(literal_token).strip().replace("_", "") if literal_token is not None else ""
        return int(text) if text.isdigit() else None

    if getattr(raw, "kind", None) == INTEGER_VECTOR_EXPRESSION_KIND:
        base_token = getattr(raw, "base", None)
        value_token = getattr(raw, "value", None)
        if base_token is None or value_token is None:
            return None
        base_text = str(base_token).strip().lstrip("'")
        value_text = str(value_token).strip().replace("_", "")
        if not base_text or base_text[:1].lower() == "s":
            return None
        radix = {"b": 2, "o": 8, "d": 10, "h": 16}.get(base_text[-1:].lower())
        if radix is None or any(ch in "xz?" for ch in value_text.lower()):
            return None
        try:
            return int(value_text, radix)
        except ValueError:
            return None

    return None


def constant_integer_value(raw: object) -> int | None:
    """Best-effort constant-fold a simple literal expression -- a plain
    unsized decimal, a fully-numeric unsigned sized literal, or a unary minus
    wrapping either -- to a Python `int`, else `None`. Deliberately narrow:
    variables, richer expressions, and any x/z/?-valued literal are not
    folded -- the shared "is this operand a compile-time constant we can
    reason about" primitive for `SHIFT_AMOUNT_OUT_OF_RANGE`,
    `DIVISION_BY_ZERO_CONSTANT`, and `CONSTANT_INDEX_OUT_OF_RANGE`.
    """
    if getattr(raw, "kind", None) == UNARY_MINUS_EXPRESSION_KIND:
        operand = getattr(raw, "operand", None)
        value = _unsigned_literal_integer_value(operand)
        return -value if value is not None else None

    return _unsigned_literal_integer_value(raw)


def is_tristate_continuous_assign(raw: object) -> bool:
    """True if `raw` (a ContinuousAssignSyntax, the same node
    `enclosing_continuous_assign`/`is_continuous_assign` return/check) contains
    a sub-assignment whose right-hand side is a ternary with a fully
    high-impedance (`z`-only) branch -- the classic tri-state driver-enable
    pattern (`assign bus = enable ? value : 'bz;`, or the reversed form).
    """
    assignments = getattr(raw, "assignments", None)
    if not assignments:
        return False

    for assignment in assignments:
        rhs = getattr(assignment, "right", None)
        if getattr(rhs, "kind", None) != CONDITIONAL_EXPRESSION_KIND:
            continue
        left = getattr(rhs, "left", None)
        right = getattr(rhs, "right", None)
        if is_all_wildcard_text(left, "z") or is_all_wildcard_text(right, "z"):
            return True
    return False


# IEEE 1800: an unsized decimal number such as `5` is a signed integer of at least 32 bits.
UNSIZED_DECIMAL_LITERAL_WIDTH = 32


def literal_width_and_signed(raw: object) -> tuple[int | None, bool | None] | None:
    """Self-determined `(width, signed)` of a numeric literal, or `None` when `raw` is not one.

    A plain decimal (`5`) has no declared width and is signed. An unbased unsized literal (`'0`) has no
    width and is unsigned. A based literal has the width written before the base (`8'hFF`, unknown when
    omitted) and is signed only when the base carries `s` (`4'sd3`).
    """
    kind = getattr(raw, "kind", None)
    if kind == INTEGER_LITERAL_EXPRESSION_KIND:
        return None, True
    if kind == UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND:
        return None, False
    if kind != INTEGER_VECTOR_EXPRESSION_KIND:
        return None
    base_text = (getattr(getattr(raw, "base", None), "rawText", None) or "").lower()
    signed = "'s" in base_text
    size_value = getattr(getattr(raw, "size", None), "value", None)
    if size_value is not None:
        try:
            return int(size_value), signed
        except (ValueError, TypeError):
            pass
    return None, signed
