"""A `case`, `casez`, `casex` or `case inside` statement: its selector, items, default, qualifier, pragmas and coverage."""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

from ..parser.syntax import CasePragma, case_statement_style, StatementQualifier, case_item_expressions, case_statement_items, case_statement_unique_or_priority, has_default_case_item, is_case_statement
from ..analysis.structures.case_coverage import case_item_coverage, case_keyword_token, case_selector_expression, case_statement_pragmas
from ..analysis.structures.case_patterns import has_case_overlapping_items, has_casex_casez_wildcard_case_item
from ..parser.types import SyntaxNode, SyntaxTree
from ..vocabulary.expressions.case_style import CaseStyle


@dataclass(frozen=True)
class CaseStatementView:
    """The facts about one case statement. Each is read when first asked and kept for the life of the view."""

    node: SyntaxNode

    @cached_property
    def selector(self) -> object | None:
        """The expression the statement selects on (`state` in `case (state)`)."""
        return case_selector_expression(self.node)

    @cached_property
    def items(self) -> tuple[SyntaxNode, ...]:
        """The case items in source order, a `default` item included."""
        return tuple(case_statement_items(self.node))

    @cached_property
    def style(self) -> CaseStyle | None:
        """How the statement compares an item with the selector, or None for a `case ... matches` statement (its items are patterns)."""
        return case_statement_style(self.node)

    @cached_property
    def has_default(self) -> bool:
        return has_default_case_item(self.node)

    @cached_property
    def qualifier(self) -> StatementQualifier | None:
        """The `unique`, `unique0` or `priority` the statement is written with, else None."""
        return case_statement_unique_or_priority(self.node)

    @cached_property
    def has_overlapping_items(self) -> bool:
        """True when two items match the same value (exact duplicates, and wildcard overlaps in `casez`/`casex`)."""
        return has_case_overlapping_items(self.node)

    @cached_property
    def has_wildcard_only_item(self) -> bool:
        """True when a `casex`/`casez` item is made only of that style's wildcard characters, so it matches every value."""
        return has_casex_casez_wildcard_case_item(self.node)

    def expressions_of(self, item: SyntaxNode) -> tuple[SyntaxNode, ...]:
        """The expressions one item lists; empty for a `default` item."""
        return tuple(case_item_expressions(item))

    def pragmas(self, tree: SyntaxTree) -> frozenset[CasePragma]:
        """Which of `full_case` and `parallel_case` the line before the case keyword names (a tool pragma)."""
        return case_statement_pragmas(self.node, tree)

    @cached_property
    def keyword_location(self) -> object | None:
        """Where the `case`, `casez` or `casex` keyword is written (it tells two cases one macro writes apart)."""
        token = case_keyword_token(self.node)
        return None if token is None else token.location

    @cached_property
    def item_coverage(self) -> tuple[int, int] | None:
        """`(covered, widest)` of the constant items, or None when there is a `default` or a non-constant item."""
        return case_item_coverage(self.node)


def case_statement_view(raw: object) -> CaseStatementView | None:
    """The view of a case statement node, or None for any other node."""
    return CaseStatementView(raw) if is_case_statement(raw) else None  # type: ignore[arg-type]
