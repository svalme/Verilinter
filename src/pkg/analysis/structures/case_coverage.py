"""Whether a case statement provably leaves a selector value unmatched.

A `full_case` pragma asserts that every value of the selector matches some item; a `parallel_case` pragma asserts that
no two items match the same value. The second is decided by `has_case_overlapping_items`. The first is decided from the
item coverage recorded here for constant items (the values the items cover are at most the sum of their sizes, and a wildcard
bit doubles an item) and the selector width of an instance (`analysis/case_coverage/case_judgment.py`). Anything the code does not settle (a
non-constant item, an item wider than the selector, an unknown selector width) is not claimed."""
from __future__ import annotations

from ...parser.syntax import CasePragma, case_item_expressions, case_pragma_names, case_statement_items
from ...parser.syntax_kinds import CASEX_KEYWORD_TOKEN_KIND, CASEZ_KEYWORD_TOKEN_KIND, DEFAULT_CASE_ITEM_KIND
from .case_patterns import extract_case_pattern
from ...parser.node_access import kind_of


def _wildcards(raw: object) -> str:
    style = kind_of(getattr(raw, "caseKeyword", None))
    if style == CASEX_KEYWORD_TOKEN_KIND:
        return "xz?"
    if style == CASEZ_KEYWORD_TOKEN_KIND:
        return "z?"
    return ""


def case_item_coverage(raw: object) -> tuple[int, int] | None:
    """`(covered, widest)` of the items of a case: the sum of the sizes of the items (a wildcard bit doubles an item) and the
    widest item in bits. None when the case has a `default` item or an item that is not a constant, which the code does not
    settle."""
    wildcards = _wildcards(raw)
    covered = widest = 0
    for item in case_statement_items(raw):
        if kind_of(item) == DEFAULT_CASE_ITEM_KIND:
            return None
        for expression in case_item_expressions(item):
            pattern = extract_case_pattern(expression, wildcards)
            if pattern is None:
                return None
            width, bits = pattern
            widest = max(widest, width)
            covered += 2 ** sum(1 for bit in bits if bit in wildcards)
    return covered, widest


def case_statement_pragmas(raw: object, tree: object) -> frozenset[CasePragma]:
    """Which of `full_case` and `parallel_case` the line before the case statement's keyword names."""
    return case_pragma_names(getattr(raw, "caseKeyword", None), tree)  # type: ignore[arg-type]


def case_keyword_token(raw: object) -> object | None:
    """The `case`, `casez` or `casex` keyword token of a case statement."""
    return getattr(raw, "caseKeyword", None)


def case_selector_expression(raw: object) -> object | None:
    """The expression a case statement selects on."""
    return getattr(raw, "expr", None)
