"""Assignment target/RHS resolution: extracting and resolving the LHS and RHS
of continuous assignments, procedural assignments, and declarator
initializers, plus element-select (bit/part-select) decoding."""

from enum import StrEnum

from ..traversal.visited_once import VisitedOnce
from ..syntax_kinds import (
    ASCENDING_RANGE_SELECT_KIND,
    BIT_SELECT_KIND,
    DESCENDING_RANGE_SELECT_KIND,
    RANGE_SELECT_KINDS,
    READ_WRITE_ASSIGNMENT_KINDS,
    SIMPLE_RANGE_SELECT_KIND,
    UNARY_MINUS_EXPRESSION_KIND,
    UNARY_PLUS_EXPRESSION_KIND,
    ELEMENT_SELECT_EXPRESSION_KIND,
    IDENTIFIER_NAME_KIND,
    IDENTIFIER_SELECT_NAME_KIND,
)
from ..types import IdentifierSelectNameNode, SyntaxNode
from .declarators import (
    declarator_has_initializer,
    declarator_initializer_expression,
    declarator_is_parameter,
    declarator_name,
)
from .shared import identifier_name
from ...caching.node_cache import MISSING, node_cache_get, node_cache_put
from .expressions.constant_evaluation import evaluate_constant_expression
from .procedural.syntax_walks import iter_identifier_nodes


def identifier_select_base_and_selectors(raw: object) -> tuple[str, list[SyntaxNode]] | None:
    """Return `(base_name, selectors)` for an `IdentifierSelectNameSyntax`
    (`a[2]`, `a[6:3]`, `a[3+:4]`) -- its base identifier name plus the list of
    `ElementSelectSyntax` selector nodes -- else `None`."""
    if not isinstance(raw, IdentifierSelectNameNode):
        return None
    identifier = getattr(raw, "identifier", None)
    name = getattr(identifier, "value", None)
    if not isinstance(name, str) or not name:
        return None
    selectors = getattr(raw, "selectors", None)
    if selectors is None:
        return None
    return name, [selector for selector in selectors if isinstance(selector, SyntaxNode)]


class SelectShape(StrEnum):
    """How one `[...]` of an element select is written."""

    BIT = "bit"  # `a[N]`
    SIMPLE_RANGE = "simple_range"  # `a[M:L]`
    ASCENDING = "ascending"  # `a[base+:W]`
    DESCENDING = "descending"  # `a[base-:W]`


def element_select_index_or_range(
    selector: object,
) -> tuple[SelectShape, object] | None:
    """Unwrap one `ElementSelectSyntax` selector into a `(shape, payload)` pair: `(SelectShape.BIT, expr)` for
    `a[N]`, or `(SIMPLE_RANGE | ASCENDING | DESCENDING, (left, right))` for the three range forms. Else `None`.
    """
    inner = getattr(selector, "selector", None)
    inner_kind = getattr(inner, "kind", None)
    if inner_kind == BIT_SELECT_KIND:
        expr = getattr(inner, "expr", None)
        return (SelectShape.BIT, expr) if isinstance(expr, SyntaxNode) else None
    if inner_kind in RANGE_SELECT_KINDS:
        left = getattr(inner, "left", None)
        right = getattr(inner, "right", None)
        if not isinstance(left, SyntaxNode) or not isinstance(right, SyntaxNode):
            return None
        if inner_kind == SIMPLE_RANGE_SELECT_KIND:
            shape = SelectShape.SIMPLE_RANGE
        elif inner_kind == ASCENDING_RANGE_SELECT_KIND:
            shape = SelectShape.ASCENDING
        elif inner_kind == DESCENDING_RANGE_SELECT_KIND:
            shape = SelectShape.DESCENDING
        else:
            shape = None
        return (shape, (left, right)) if shape is not None else None
    return None


def is_ascending_range_select(raw: object) -> bool:
    return getattr(raw, "kind", None) == ASCENDING_RANGE_SELECT_KIND


def is_descending_range_select(raw: object) -> bool:
    return getattr(raw, "kind", None) == DESCENDING_RANGE_SELECT_KIND


def is_indexed_part_select(raw: object) -> bool:
    return getattr(raw, "kind", None) in (ASCENDING_RANGE_SELECT_KIND, DESCENDING_RANGE_SELECT_KIND)


def indexed_part_select_width_expression(raw: object) -> SyntaxNode | None:
    if not is_indexed_part_select(raw):
        return None
    width_node = getattr(raw, "right", None)
    return width_node if isinstance(width_node, SyntaxNode) else None


def is_reversed_indexed_part_select(raw: object) -> bool:
    """True if `raw` is a SimpleRangeSelect syntax node where `: +` or `: -`
    was typed with `: ` immediately followed by `+` or `-` without intervening whitespace
    (e.g. `r[2 :+ 1]` or `r[2 :- 1]`), which is almost certainly a typo for
    `+:` or `-:`."""
    if getattr(raw, "kind", None) != SIMPLE_RANGE_SELECT_KIND:
        return False
    right = getattr(raw, "right", None)
    if right is None:
        return False
    rk = getattr(right, "kind", None)
    if rk not in (UNARY_PLUS_EXPRESSION_KIND, UNARY_MINUS_EXPRESSION_KIND):
        return False
    colon_tok = getattr(raw, "range", None)
    op_tok = getattr(right, "operatorToken", None)
    if colon_tok is None or op_tok is None:
        return False
    colon_range = getattr(colon_tok, "range", None)
    op_range = getattr(op_tok, "range", None)
    if colon_range is None or op_range is None:
        return False
    return getattr(colon_range, "end", None) == getattr(op_range, "start", None)


def is_illegal_indexed_part_select_width(raw: object, scope: object = None) -> bool:
    """True if `raw` is an indexed part-select (`+:` or `-:`) whose width
    expression violates IEEE 1800-2023:
    - Width expression must evaluate to a positive constant integer expression (> 0).
    - Width expression cannot be non-constant (variable, wire, reg, logic, etc.)."""
    if not is_indexed_part_select(raw):
        return False
    width_node = getattr(raw, "right", None)
    if width_node is None:
        return True

    val = evaluate_constant_expression(width_node, scope=scope)
    if val is not None:
        return val <= 0

    idents = list(iter_identifier_nodes(width_node))
    if not idents:
        return True

    if scope is not None:
        for name, _ident_node in idents:
            if not name:
                continue
            sym = scope.lookup_hierarchical(name)
            if sym is not None:
                if not getattr(sym, "is_compile_time_constant", False):
                    return True
            else:
                return True
    else:
        return True
    return False


def extract_assignment_target_and_selectors(
    raw: object,
) -> tuple[str | None, list[SyntaxNode]]:
    """Extract `(base_name, selectors)` from an assignment target node.
    Handles `IdentifierName`, `IdentifierSelectName`, and `ElementSelectExpression`.
    """
    if raw is None:
        return None, []

    nested_selectors: list[SyntaxNode] = []
    curr = raw
    seen = VisitedOnce()
    while getattr(curr, "kind", None) == ELEMENT_SELECT_EXPRESSION_KIND and seen.first_time(curr):
        sel = getattr(curr, "select", None)
        if isinstance(sel, SyntaxNode):
            nested_selectors.append(sel)
        curr = getattr(curr, "left", None)
    base_name, base_selectors = _base_name_and_selectors(curr)
    return base_name, base_selectors + list(reversed(nested_selectors))


def _base_name_and_selectors(raw: object) -> tuple[str | None, list[SyntaxNode]]:
    """The name and own selectors of what an element-select chain ends in."""

    kind = getattr(raw, "kind", None)
    if kind in (IDENTIFIER_NAME_KIND, IDENTIFIER_SELECT_NAME_KIND):
        name = getattr(getattr(raw, "identifier", None), "value", None)
        selectors = getattr(raw, "selectors", None) if kind == IDENTIFIER_SELECT_NAME_KIND else None
        sels = [s for s in selectors if isinstance(s, SyntaxNode)] if selectors else []
        return (name if isinstance(name, str) and name else None), sels
    name = identifier_name(raw)
    return (name if isinstance(name, str) and name else None), []


