"""Evaluate generate-if and generate-case branch selection under default parameter values."""
from __future__ import annotations

from ...caching.node_cache import MISSING, extract_module_cache, node_cache_get, node_cache_put
from ...caching.tags import cache_tag
from ...parser.syntax import is_case_generate_node, is_if_generate_node
from ...parser.syntax_kinds import DEFAULT_CASE_ITEM_KIND, STANDARD_CASE_ITEM_KIND
from .chain import BranchLink, generate_chain
from ..expressions.constant_evaluation import evaluate_constant_expression
from ...parser.node_access import kind_of

_INACTIVE_TAG = cache_tag("inactive_generate_branch", __name__)
_INACTIVE_SCOPE_TAG = cache_tag("inactive_generate_branch_scope", __name__)
_INACTIVE_SCOPE_COUNT = cache_tag("inactive_generate_branch_scope_count", __name__)


def taken_case_item(case_raw: object, scope: object) -> object | None:
    """The item of a case-generate that the default parameter values select, or None when that cannot
    be decided (a condition or label that is not constant, or a label list that is not understood)."""

    selector = evaluate_constant_expression(getattr(case_raw, "condition", None), scope=scope)
    if selector is None:
        return None
    default_item = None
    for item in getattr(case_raw, "items", None) or ():
        kind = kind_of(item)
        if kind == DEFAULT_CASE_ITEM_KIND:
            default_item = item
        elif kind == STANDARD_CASE_ITEM_KIND:
            for label in getattr(item, "expressions", None) or ():
                value = evaluate_constant_expression(label, scope=scope)
                if value is None:
                    return None
                if value == selector:
                    return item
        else:
            return None
    return default_item


def _switched_off(parent: object, child: object, scope: object) -> bool:
    """True when the default parameter values switch off the branch of the `if` or `case` generate `parent` that
    holds `child`. A condition that cannot be evaluated leaves the branch on."""

    if is_if_generate_node(parent):
        condition = evaluate_constant_expression(getattr(parent, "condition", None), scope=scope)
        if condition is None:
            return False
        else_clause = getattr(parent, "elseClause", None)
        in_then = child is getattr(parent, "block", None)
        in_else = else_clause is not None and child is else_clause
        return (in_then and condition == 0) or (in_else and condition != 0)
    if is_case_generate_node(parent) and any(child is item for item in getattr(parent, "items", None) or ()):
        taken = taken_case_item(parent, scope)
        return taken is not None and taken is not child
    return False


def in_inactive_generate_branch(raw: object, scope: object, cache: object | None = None) -> bool:
    """True when `raw` sits in an `if` or `case` generate branch that the default parameter values switch
    off. Widths, indices and drivers inside such a branch are computed from values the branch is not
    elaborated with, so a finding there describes code that does not exist for the default configuration.
    A condition that cannot be evaluated leaves the branch active.

    The branches above `raw` come from the chain of generate constructs it shares with the loop analysis (`chain.py`). The
    answer for a branch is its own condition or the answer for the branch outside it, so with a `cache` (the module cache, or
    a context that holds one) each branch keeps its answer for this `scope` and each condition is evaluated once for it,
    whatever the number of nodes below it."""
    cache = extract_module_cache(cache) if cache is not None else None
    link = generate_chain(raw, cache).branches
    tag = _INACTIVE_TAG
    if cache is not None:
        # the answer depends on the scope the conditions are evaluated in: each scope gets its own number in the cache
        number = node_cache_get(cache, _INACTIVE_SCOPE_TAG, scope)
        if number is MISSING:
            current = node_cache_get(cache, _INACTIVE_SCOPE_COUNT, _INACTIVE_SCOPE_COUNT)
            number = (0 if current is MISSING else int(current)) + 1  # type: ignore[arg-type]
            node_cache_put(cache, _INACTIVE_SCOPE_COUNT, _INACTIVE_SCOPE_COUNT, number)
            node_cache_put(cache, _INACTIVE_SCOPE_TAG, scope, number)
        tag = f"{_INACTIVE_TAG}:{number}"

    unknown: list[BranchLink] = []  # the links with no answer yet, innermost first
    inactive = False
    while link is not None:
        kept = node_cache_get(cache, tag, link) if cache is not None else MISSING
        if kept is not MISSING:
            inactive = bool(kept)
            break
        unknown.append(link)
        link = link.outer
    for link in reversed(unknown):
        inactive = inactive or _switched_off(link.construct, link.branch, scope)
        if cache is not None:
            node_cache_put(cache, tag, link, inactive)
    return inactive
