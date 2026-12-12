"""The syntax parts of a case statement that its rules and views read: the pragmas on its keyword, the keyword and the selector.

A `full_case` pragma asserts that every value of the selector matches some item; a `parallel_case` pragma asserts that no two
items match the same value. Both are judged in each instance (`analysis/case_coverage/case_items_judgment.py`)."""
from __future__ import annotations

from ...parser.syntax import CasePragma, case_pragma_names


def case_statement_pragmas(raw: object, tree: object) -> frozenset[CasePragma]:
    """Which of `full_case` and `parallel_case` the line before the case statement's keyword names."""
    return case_pragma_names(getattr(raw, "caseKeyword", None), tree)  # type: ignore[arg-type]


def case_keyword_token(raw: object) -> object | None:
    """The `case`, `casez` or `casex` keyword token of a case statement."""
    return getattr(raw, "caseKeyword", None)


def case_selector_expression(raw: object) -> object | None:
    """The expression a case statement selects on."""
    return getattr(raw, "expr", None)
