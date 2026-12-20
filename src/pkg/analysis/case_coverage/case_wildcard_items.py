"""The wildcard items of `casex` and `casez`: an item made only of that style's wildcard characters, which matches every value.

The comparison of items (duplicates, overlaps, coverage) is judged in each instance by `analysis/case_coverage/`."""
from __future__ import annotations

from ...parser.syntax import case_item_expressions, case_statement_items, is_all_wildcard_text, is_case_statement
from ...parser.syntax_kinds import CASEX_KEYWORD_TOKEN_KIND, CASEZ_KEYWORD_TOKEN_KIND
from ...parser.node_access import kind_of


def has_casex_casez_wildcard_case_item(raw: object) -> bool:
    """True if `raw` is a `casex`/`casez` CaseStatementSyntax containing a case
    item whose every expression is composed entirely of that case style's
    wildcard characters -- `x`/`z`/`?` for `casex`, but only `z`/`?` for
    `casez` (`x` is not a wildcard there) -- meaning the item silently matches
    every possible value.
    """
    if not is_case_statement(raw):
        return False

    style_kind = kind_of(getattr(raw, "caseKeyword", None))
    if style_kind == CASEX_KEYWORD_TOKEN_KIND:
        wildcard_chars = "xz?"
    elif style_kind == CASEZ_KEYWORD_TOKEN_KIND:
        wildcard_chars = "z?"
    else:
        return False

    for item in case_statement_items(raw):
        expressions = case_item_expressions(item)
        if expressions and all(is_all_wildcard_text(expression, wildcard_chars) for expression in expressions):
            return True
    return False
