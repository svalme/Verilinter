"""Predicates on the kind of a token: the assignment operators, the case, loop, wait and event keywords, and the like."""
from ..node_access import kind_of
from ..syntax_kinds import (
    ASSIGN_DEASSIGN_TOKEN_KINDS,
    CASE_KEYWORD_TOKEN_KIND,
    CASE_STYLE_TOKEN_KINDS,
    CASE_TOKEN_KINDS,
    DEFPARAM_TOKEN_KIND,
    DISABLE_IFF_KIND,
    DISABLE_TOKEN_KIND,
    DO_TOKEN_KIND,
    ENDCASE_KEYWORD_TOKEN_KIND,
    ENDCASE_TOKEN_KIND,
    EQUALS_TOKEN_KIND,
    EVENT_TRIGGER_STATEMENT_KINDS,
    EVENT_TRIGGER_TOKEN_KINDS,
    FORCE_RELEASE_TOKEN_KINDS,
    FOREACH_TOKEN_KIND,
    FOREVER_TOKEN_KIND,
    FOR_TOKEN_KIND,
    GATE_PRIMITIVE_TOKEN_KINDS,
    INOUT_KEYWORD_TOKEN_KIND,
    INSIDE_TOKEN_KIND,
    LESS_THAN_EQUALS_TOKEN_KIND,
    NONBLOCKING_ASSIGNMENT_KIND,
    EDGE_KEYWORD_TOKEN_KIND,
    NEGEDGE_KEYWORD_TOKEN_KIND,
    POSEDGE_KEYWORD_TOKEN_KIND,
    REPEAT_TOKEN_KIND,
    SUPPLY0_SUPPLY1_TOKEN_KINDS,
    SWITCH_PRIMITIVE_TOKEN_KINDS,
    TRANIF_RTRANIF_TOKEN_KINDS,
    TRAN_RTRAN_TOKEN_KINDS,
    TRIREG_TOKEN_KIND,
    UWIRE_TOKEN_KIND,
    WAIT_TOKEN_KIND,
    WAND_WOR_TOKEN_KINDS,
    WHILE_TOKEN_KIND,
)
from ..types import PortDeclarationNode
from .node_kind_checks import is_case_statement, is_do_while_statement, is_loop_generate_node
from .enclosing_constructs import enclosing_continuous_assign, enclosing_primitive_instantiation


def is_blocking_assignment_token(raw: object) -> bool:
    return kind_of(raw) == EQUALS_TOKEN_KIND


def is_nonblocking_assignment_token(raw: object) -> bool:
    return kind_of(raw) == LESS_THAN_EQUALS_TOKEN_KIND


def is_nonblocking_assignment_operator(token: object, parent: object) -> bool:
    """True when `token` is the `<=` of a non-blocking assignment, not the less-than-or-equal comparison that is
    spelled the same. `parent` is the syntax node that holds the token."""
    return is_nonblocking_assignment_token(token) and kind_of(parent) == NONBLOCKING_ASSIGNMENT_KIND


def is_casex_casez_token(raw: object) -> bool:
    return kind_of(raw) in CASE_STYLE_TOKEN_KINDS


def is_case_keyword_token(raw: object) -> bool:
    return kind_of(raw) in CASE_TOKEN_KINDS


def is_disable_token(raw: object, ctx: "Context") -> bool:
    if kind_of(raw) != DISABLE_TOKEN_KIND:
        return False
    # `disable iff (...)` (a property's clock/reset qualifier) reuses the same
    # DisableKeyword token as an ordinary `disable <label>;` statement, but is a
    # completely different grammatical construct (DisableIffSyntax, not
    # DisableStatementSyntax) -- not a disable statement at all.
    for ancestor in ctx.iter_ancestors():
        if kind_of(ancestor.raw) == DISABLE_IFF_KIND:
            return False
    return True


def is_do_token(raw: object) -> bool:
    return kind_of(raw) == DO_TOKEN_KIND


def is_event_trigger_token(raw: object, ctx: "Context") -> bool:
    if kind_of(raw) not in EVENT_TRIGGER_TOKEN_KINDS:
        return False
    # `->` is also SystemVerilog's ordinary logical-implication operator, usable in
    # any expression (`a -> b`), not just an event-trigger statement (`-> done;`).
    # Both share TokenKind.MinusArrow; only the statement form is an event trigger.
    for ancestor in ctx.iter_ancestors():
        if kind_of(ancestor.raw) in EVENT_TRIGGER_STATEMENT_KINDS:
            return True
    return False


def is_for_token(raw: object) -> bool:
    return kind_of(raw) == FOR_TOKEN_KIND


def is_foreach_token(raw: object) -> bool:
    return kind_of(raw) == FOREACH_TOKEN_KIND


def is_forever_token(raw: object) -> bool:
    return kind_of(raw) == FOREVER_TOKEN_KIND


def is_repeat_token(raw: object) -> bool:
    return kind_of(raw) == REPEAT_TOKEN_KIND


def is_wait_token(raw: object) -> bool:
    return kind_of(raw) == WAIT_TOKEN_KIND


def is_while_token(raw: object) -> bool:
    return kind_of(raw) == WHILE_TOKEN_KIND


def is_plain_for_token(raw: object, ctx: "Context") -> bool:

    if not is_for_token(raw):
        return False

    return not any(is_loop_generate_node(ancestor.raw) for ancestor in ctx.iter_ancestors())


def is_plain_while_token(raw: object, ctx: "Context") -> bool:
    if not is_while_token(raw):
        return False

    return not any(is_do_while_statement(ancestor.raw) for ancestor in ctx.iter_ancestors())


def is_case_inside_token(raw: object, ctx: "Context") -> bool:
    if kind_of(raw) != INSIDE_TOKEN_KIND:
        return False

    # `case (expr) inside ... endcase` is the only form
    # where `inside` is the case statement's own `matchesOrInside` token, rather
    # than an ordinary `inside` operator used somewhere in an expression.
    for ancestor in ctx.iter_ancestors():
        if is_case_statement(ancestor.raw):
            return ancestor.raw.matchesOrInside == raw
    return False


def is_inside_operator_token(raw: object, ctx: "Context") -> bool:
    return kind_of(raw) == INSIDE_TOKEN_KIND and not is_case_inside_token(raw, ctx)


def is_defparam_token(raw: object) -> bool:
    return kind_of(raw) == DEFPARAM_TOKEN_KIND


def is_force_release_token(raw: object) -> bool:
    return kind_of(raw) in FORCE_RELEASE_TOKEN_KINDS


def is_assign_deassign_token(raw: object, ctx: "Context") -> bool:

    if kind_of(raw) not in ASSIGN_DEASSIGN_TOKEN_KINDS:
        return False
    # `assign` also begins an ordinary continuous assignment (`assign x = y;`), which is
    # completely standard RTL, not the legacy procedural assign/deassign this rule targets.
    return enclosing_continuous_assign(ctx) is None


def is_wand_wor_token(raw: object) -> bool:
    return kind_of(raw) in WAND_WOR_TOKEN_KINDS


def is_trireg_token(raw: object) -> bool:
    return kind_of(raw) == TRIREG_TOKEN_KIND


def is_uwire_token(raw: object) -> bool:
    return kind_of(raw) == UWIRE_TOKEN_KIND


def is_supply0_supply1_token(raw: object) -> bool:
    return kind_of(raw) in SUPPLY0_SUPPLY1_TOKEN_KINDS


def is_tran_rtran_token(raw: object) -> bool:
    return kind_of(raw) in TRAN_RTRAN_TOKEN_KINDS


def is_tranif_rtranif_token(raw: object) -> bool:
    return kind_of(raw) in TRANIF_RTRANIF_TOKEN_KINDS


def is_gate_primitive_token(raw: object, ctx: "Context") -> bool:

    if kind_of(raw) not in GATE_PRIMITIVE_TOKEN_KINDS:
        return False
    # `and`/`or`/`not`/... keywords are only gate-primitive types inside a
    # PrimitiveInstantiationSyntax. `TokenKind.OrKeyword` is also the separator in
    # classic event/sensitivity lists (`@(posedge clk or negedge rst_n)`), which is
    # a completely different, non-gate construct sharing the same token kind.
    return enclosing_primitive_instantiation(ctx) is not None


def is_switch_primitive_token(raw: object, ctx: "Context") -> bool:
    """Companion to `is_gate_primitive_token` for the switch-level primitives
    (`cmos`/`nmos`/`pmos`/`rcmos`/`rnmos`/`rpmos`/`pullup`/`pulldown`) that
    `NO_GATE_PRIMITIVE` explicitly left out of its first pass. Same context-gating
    rationale: these keywords only name a switch primitive inside a
    `PrimitiveInstantiationSyntax`."""

    if kind_of(raw) not in SWITCH_PRIMITIVE_TOKEN_KINDS:
        return False
    return enclosing_primitive_instantiation(ctx) is not None


def is_endcase_token(raw: object) -> bool:
    return kind_of(raw) == ENDCASE_TOKEN_KIND


def is_case_generate_keyword_pair(raw: object) -> bool:
    kw = getattr(raw, "keyword", None)
    end_kw = getattr(raw, "endCase", None)
    kw_kind = getattr(kw, "kind", kw)
    end_kw_kind = getattr(end_kw, "kind", end_kw)
    return (kw_kind == CASE_KEYWORD_TOKEN_KIND and end_kw_kind == ENDCASE_KEYWORD_TOKEN_KIND)


def is_posedge_event(raw: object) -> bool:
    edge = getattr(raw, "edge", None)
    return getattr(edge, "kind", edge) == POSEDGE_KEYWORD_TOKEN_KIND


def is_negedge_event(raw: object) -> bool:
    edge = getattr(raw, "edge", None)
    return getattr(edge, "kind", edge) == NEGEDGE_KEYWORD_TOKEN_KIND


def is_any_edge_event(raw: object) -> bool:
    """True for an `edge` event (`@(edge clk)`): one event that triggers on both transitions of the signal."""
    edge = getattr(raw, "edge", None)
    return getattr(edge, "kind", edge) == EDGE_KEYWORD_TOKEN_KIND
