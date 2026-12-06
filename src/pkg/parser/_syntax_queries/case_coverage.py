"""Whether a case statement provably leaves a selector value unmatched.

A `full_case` pragma asserts that every value of the selector matches some item; a `parallel_case` pragma asserts that
no two items match the same value. The second is decided by `has_case_overlapping_items`. The first is decided here
for constant items: the values the items cover are at most the sum of their sizes (a wildcard bit doubles an item), so
a sum smaller than the number of selector values proves a value is unmatched. Anything the code does not settle (a
non-constant item, an item wider than the selector, an unknown selector width) is not claimed."""
from __future__ import annotations

from ..syntax_kinds import CASEX_KEYWORD_TOKEN_KIND, CASEZ_KEYWORD_TOKEN_KIND, DEFAULT_CASE_ITEM_KIND
from .case_shapes import case_item_expressions, case_statement_items
from .conditional_shapes import CasePragma, case_pragma_names
from .case_patterns import extract_case_pattern


def _wildcards(raw: object) -> str:
    style = getattr(getattr(raw, "caseKeyword", None), "kind", None)
    if style == CASEX_KEYWORD_TOKEN_KIND:
        return "xz?"
    if style == CASEZ_KEYWORD_TOKEN_KIND:
        return "z?"
    return ""


def case_is_provably_not_full(raw: object, selector_width: int | None) -> bool:
    """True when the case has no `default` item, every item is a constant no wider than the selector, and the items
    cover fewer values than the selector can take."""
    if not isinstance(selector_width, int) or selector_width <= 0:
        return False
    wildcards = _wildcards(raw)
    covered = 0
    for item in case_statement_items(raw):
        if getattr(item, "kind", None) == DEFAULT_CASE_ITEM_KIND:
            return False
        for expression in case_item_expressions(item):
            pattern = extract_case_pattern(expression, wildcards)
            if pattern is None:
                return False  # an item that is not a constant: the code does not settle the coverage
            width, bits = pattern
            if width > selector_width:
                return False
            covered += 2 ** sum(1 for bit in bits if bit in wildcards)
    return covered < 2**selector_width


def case_statement_pragmas(raw: object, tree: object) -> frozenset[CasePragma]:
    """Which of `full_case` and `parallel_case` the line before the case statement's keyword names."""
    return case_pragma_names(getattr(raw, "caseKeyword", None), tree)  # type: ignore[arg-type]


def case_selector_expression(raw: object) -> object | None:
    """The expression a case statement selects on."""
    return getattr(raw, "expr", None)
