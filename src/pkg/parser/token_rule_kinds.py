"""The token kinds each token-level rule can say yes at, one named set for each token test.

A rule that targets tokens is asked about every token of a walk unless it names the token kinds it can answer for. Each set here
is the kinds the rule's own token test accepts first (the test then looks at the context for what the kind does not decide), so
the runner asks the rule only at those tokens (`rules/rule_runner.py`). A set that is narrower than its test loses findings:
`tests/rules/test_token_rule_kinds.py` runs the rules at every token and fails when one says yes at a kind it does not name."""
from __future__ import annotations

from .syntax_kinds import (
    ASSIGN_DEASSIGN_TOKEN_KINDS,
    CASE_STYLE_TOKEN_KINDS,
    CASE_TOKEN_KINDS,
    DEFPARAM_TOKEN_KIND,
    DISABLE_TOKEN_KIND,
    DO_TOKEN_KIND,
    ENDCASE_TOKEN_KIND,
    EQUALS_TOKEN_KIND,
    EVENT_TRIGGER_TOKEN_KINDS,
    FORCE_RELEASE_TOKEN_KINDS,
    FOREACH_TOKEN_KIND,
    FOREVER_TOKEN_KIND,
    FOR_TOKEN_KIND,
    GATE_PRIMITIVE_TOKEN_KINDS,
    INSIDE_TOKEN_KIND,
    LESS_THAN_EQUALS_TOKEN_KIND,
    PRIORITY_KEYWORD_TOKEN_KIND,
    REPEAT_TOKEN_KIND,
    SUPPLY0_SUPPLY1_TOKEN_KINDS,
    SWITCH_PRIMITIVE_TOKEN_KINDS,
    TRANIF_RTRANIF_TOKEN_KINDS,
    TRAN_RTRAN_TOKEN_KINDS,
    TRIREG_TOKEN_KIND,
    UNIQUE0_TOKEN_KIND,
    UNIQUE_KEYWORD_TOKEN_KIND,
    UNIQUE_PRIORITY_TOKEN_KINDS,
    UWIRE_TOKEN_KIND,
    WAIT_TOKEN_KIND,
    WAND_WOR_TOKEN_KINDS,
    WHILE_TOKEN_KIND,
)


def _kinds(*items: object) -> frozenset[object]:
    """The kinds in `items` (a kind, or a set of kinds); a kind this release of the parser library does not name is left out."""
    found: set[object] = set()
    for item in items:
        if item is None:
            continue
        found.update(item) if isinstance(item, (set, frozenset, tuple, list)) else found.add(item)
    return frozenset(found)


ASSIGN_DEASSIGN = _kinds(ASSIGN_DEASSIGN_TOKEN_KINDS)
BLOCKING_ASSIGNMENT = _kinds(EQUALS_TOKEN_KIND)
CASE_KEYWORD = _kinds(CASE_TOKEN_KINDS)
CASE_STYLE = _kinds(CASE_STYLE_TOKEN_KINDS)
DEFPARAM = _kinds(DEFPARAM_TOKEN_KIND)
DISABLE = _kinds(DISABLE_TOKEN_KIND)
DO = _kinds(DO_TOKEN_KIND)
ENDCASE = _kinds(ENDCASE_TOKEN_KIND)
EVENT_TRIGGER = _kinds(EVENT_TRIGGER_TOKEN_KINDS)
FOR = _kinds(FOR_TOKEN_KIND)
FOREACH = _kinds(FOREACH_TOKEN_KIND)
FOREVER = _kinds(FOREVER_TOKEN_KIND)
FORCE_RELEASE = _kinds(FORCE_RELEASE_TOKEN_KINDS)
GATE_PRIMITIVE = _kinds(GATE_PRIMITIVE_TOKEN_KINDS)
INSIDE = _kinds(INSIDE_TOKEN_KIND)
NONBLOCKING_ASSIGNMENT = _kinds(LESS_THAN_EQUALS_TOKEN_KIND)
PRIORITY = _kinds(PRIORITY_KEYWORD_TOKEN_KIND)
REPEAT = _kinds(REPEAT_TOKEN_KIND)
SUPPLY0_SUPPLY1 = _kinds(SUPPLY0_SUPPLY1_TOKEN_KINDS)
SWITCH_PRIMITIVE = _kinds(SWITCH_PRIMITIVE_TOKEN_KINDS)
TRANIF_RTRANIF = _kinds(TRANIF_RTRANIF_TOKEN_KINDS)
TRAN_RTRAN = _kinds(TRAN_RTRAN_TOKEN_KINDS)
TRIREG = _kinds(TRIREG_TOKEN_KIND)
UNIQUE = _kinds(UNIQUE_KEYWORD_TOKEN_KIND)
UNIQUE0 = _kinds(UNIQUE0_TOKEN_KIND)
UNIQUE_PRIORITY = _kinds(UNIQUE_PRIORITY_TOKEN_KINDS)
UWIRE = _kinds(UWIRE_TOKEN_KIND)
WAIT = _kinds(WAIT_TOKEN_KIND)
WAND_WOR = _kinds(WAND_WOR_TOKEN_KINDS)
WHILE = _kinds(WHILE_TOKEN_KIND)
