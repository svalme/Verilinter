"""The pattern of a case item: the digits of a constant item, the wildcard items of `casex` and `casez`, and whether two items overlap.

It needs the digit facts of a literal and the constant value of an item, so it sits above `literals.py`."""
from __future__ import annotations

from ...parser.syntax import (
    case_item_expressions,
    case_statement_items,
    constant_integer_value,
    is_all_wildcard_text,
    is_case_statement,
    unwrap_parentheses,
)
from ...parser.syntax_kinds import (
    CASEX_KEYWORD_TOKEN_KIND,
    CASEZ_KEYWORD_TOKEN_KIND,
    INTEGER_VECTOR_EXPRESSION_KIND,
    UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND,
)
from ..case_coverage.case_bit_patterns import literal_pattern, pattern_of_value, patterns_overlap
from ..expressions.constant_evaluation import evaluate_constant_expression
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


def extract_case_pattern(expr: object, wildcards: str) -> tuple[int, str] | None:
    unwrapped = unwrap_parentheses(expr)
    pattern = literal_pattern(unwrapped)
    if pattern is not None:
        return pattern
    val = evaluate_constant_expression(unwrapped)
    return None if val is None else pattern_of_value(val)


def has_case_overlapping_items(raw: object) -> bool:
    """True if `raw` is a `CaseStatementSyntax` containing duplicate or overlapping
    case item expressions, including exact numeric duplicates (4'd2 vs 4'b0010)
    in standard `case` or wildcard overlaps (3'b00? vs 3'b001) in `casez`/`casex`."""

    if not is_case_statement(raw):
        return False

    style_kind = kind_of(getattr(raw, "caseKeyword", None))
    if style_kind == CASEX_KEYWORD_TOKEN_KIND:
        wildcards = "xz?"
    elif style_kind == CASEZ_KEYWORD_TOKEN_KIND:
        wildcards = "z?"
    else:
        wildcards = ""

    seen_patterns: list[tuple[int, str]] = []
    seen_values: set[int] = set()

    for item in case_statement_items(raw):
        expressions = case_item_expressions(item)
        for expr in expressions:
            unwrapped = unwrap_parentheses(expr)
            # 1. Exact numeric value check for standard case (fast path)
            val = constant_integer_value(unwrapped)
            if val is None:
                val = evaluate_constant_expression(unwrapped)

            if not wildcards and val is not None:
                if val in seen_values:
                    return True
                seen_values.add(val)

            # 2. Pattern overlap check for wildcard cases or duplicate patterns
            pat = extract_case_pattern(unwrapped, wildcards)
            if pat is not None:
                if wildcards:
                    for prev_pat in seen_patterns:
                        if patterns_overlap(prev_pat, pat, wildcards):
                            return True
                else:
                    for prev_pat in seen_patterns:
                        if prev_pat == pat:
                            return True
                seen_patterns.append(pat)

    return False
