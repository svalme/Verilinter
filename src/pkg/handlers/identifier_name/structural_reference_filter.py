from __future__ import annotations

from collections.abc import Callable, Sequence

from ...parser.node_access import kind_of
from ...parser.syntax import (
    PREDICATE_PARENT_KINDS,
    is_bare_subroutine_call_statement,
    is_bind_directive_target,
    is_cover_cross_item,
    is_defparam_target,
    is_disable_statement_target,
    is_extends_clause_base_name,
    is_invocation_callee,
    is_member_selector,
    is_named_type_reference,
    is_scoped_name_qualifier,
    is_subroutine_prototype_name,
    is_type_query_argument,
    parent_of,
)

# Every check here recognizes an IdentifierNameSyntax-shaped node that names a
# module/scope/type/label/callee/parameter-path rather than a variable being read
# or written. Each was found the same way: some rule/audit exercised a construct
# IdentifierNameHandler had never been taught about, and the identifier fell
# through to implicit-net creation. Add to this list rather than inlining another
# `or` clause -- it is expected to keep growing.
DEFAULT_STRUCTURAL_NAME_PREDICATES: tuple[Callable[[object], bool], ...] = (
    is_bind_directive_target,
    is_subroutine_prototype_name,
    is_defparam_target,
    is_disable_statement_target,
    is_named_type_reference,
    is_invocation_callee,
    is_bare_subroutine_call_statement,
    is_cover_cross_item,
    is_extends_clause_base_name,
    is_scoped_name_qualifier,
    is_member_selector,
    is_type_query_argument,
)


# Predicates that take the module cache as a second argument, so that the climb they start is kept for the next use.
_TAKES_CACHE: frozenset[Callable[..., bool]] = frozenset({is_type_query_argument})


class StructuralReferenceFilter:
    """Filters AST identifier nodes representing structural syntax references

    (such as type names, subroutine callee names, labels, member selectors)
    rather than signals, variables, or nets being read or written.
    """

    def __init__(
        self,
        predicates: Sequence[Callable[[object], bool]] | None = None,
    ) -> None:
        self._predicates = (
            tuple(predicates)
            if predicates is not None
            else DEFAULT_STRUCTURAL_NAME_PREDICATES
        )
        # the predicates to try under each parent kind, in the order of the list; any other kind tries only those with no kinds
        self._otherwise = tuple(p for p in self._predicates if p not in PREDICATE_PARENT_KINDS)
        known_kinds = set().union(*(PREDICATE_PARENT_KINDS[p] for p in self._predicates if p in PREDICATE_PARENT_KINDS))
        self._for_parent_kind = {
            kind: tuple(p for p in self._predicates if p not in PREDICATE_PARENT_KINDS or kind in PREDICATE_PARENT_KINDS[p])
            for kind in known_kinds
        }

    @property
    def predicates(self) -> tuple[Callable[[object], bool], ...]:
        return self._predicates

    def is_structural_reference(self, raw: object, cache: object | None = None) -> bool:
        """True when any predicate recognizes `raw`; `cache` is the context (or module cache) the predicates in
        `_TAKES_CACHE` keep their climbs in."""
        for predicate in self._for_parent_kind.get(kind_of(parent_of(raw)), self._otherwise):
            if predicate(raw, cache) if predicate in _TAKES_CACHE else predicate(raw):
                return True
        return False
