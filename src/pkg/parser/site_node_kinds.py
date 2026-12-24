"""The syntax kinds of the nodes at which a Stage 2 check site can start, one set for each construct a site is made of.

The site collector reads the kind of a node once and asks only the families that list it (`pipeline/site_families.py`). Each
set is the kinds the construct's own test accepts: the test of a family and its set are one fact, so a set that is narrower
than its test loses sites. `tests/pipeline/test_site_collector_kinds.py` compares the collector with one that asks every family
at every node."""
from __future__ import annotations

from .syntax_kinds import (
    ASCENDING_RANGE_SELECT_KIND,
    ASSIGNMENT_KINDS,
    CASE_GENERATE_KIND,
    CASE_STATEMENT_KIND,
    COMPARISON_EXPRESSION_KINDS,
    DESCENDING_RANGE_SELECT_KIND,
    DIVIDE_EXPRESSION_KIND,
    HIERARCHY_INSTANTIATION_KIND,
    IDENTIFIER_SELECT_NAME_KIND,
    INITIALIZER_CARRIER_KINDS,
    INVOCATION_EXPRESSION_KIND,
    MOD_EXPRESSION_KIND,
    SHIFT_EXPRESSION_KINDS,
)

# A node the assignment record is built for: an assignment, or anything with an initializer (declarators, and the other syntax
# that has an `initializer` member, which the record reads as one too).
ASSIGNMENT_RECORD_KINDS = frozenset(ASSIGNMENT_KINDS | INITIALIZER_CARRIER_KINDS)
COMPARISON_KINDS = frozenset(COMPARISON_EXPRESSION_KINDS)
SHIFT_KINDS = frozenset(SHIFT_EXPRESSION_KINDS)
SELECT_OF_NAME_KINDS = frozenset({IDENTIFIER_SELECT_NAME_KIND})
INDEXED_PART_SELECT_KINDS = frozenset({ASCENDING_RANGE_SELECT_KIND, DESCENDING_RANGE_SELECT_KIND})
DIVIDE_OR_MOD_KINDS = frozenset({DIVIDE_EXPRESSION_KIND, MOD_EXPRESSION_KIND})
CASE_STATEMENT_KINDS = frozenset({CASE_STATEMENT_KIND})
CASE_GENERATE_KINDS = frozenset({CASE_GENERATE_KIND})
HIERARCHY_INSTANTIATION_KINDS = frozenset({HIERARCHY_INSTANTIATION_KIND})
INVOCATION_KINDS = frozenset({INVOCATION_EXPRESSION_KIND})
