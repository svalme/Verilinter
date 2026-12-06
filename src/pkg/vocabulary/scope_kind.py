"""The kinds of scope the symbol table opens, and the sets of kinds the rules ask about."""
from __future__ import annotations

from enum import StrEnum


class ScopeKind(StrEnum):
    """Values equal the plain strings older code compared against."""

    GLOBAL = "global"
    MODULE = "module"
    PACKAGE = "package"
    FUNCTION = "function"
    TASK = "task"
    FOR = "for"
    GENERATE_FOR = "generate_for"
    GENERATE_BLOCK = "generate_block"
    BLOCK = "block"  # a begin-end or fork-join block that declares a variable of its own
    AGGREGATE = "aggregate"


SUBROUTINE_SCOPE_KINDS = frozenset({ScopeKind.FUNCTION, ScopeKind.TASK})

# Scopes that own the names declared for them by default (implicit nets). Generate, loop and aggregate
# scopes are inside one of these, and an implicit net belongs to the enclosing one, not to the block.
NAME_OWNING_SCOPE_KINDS = frozenset(
    {ScopeKind.GLOBAL, ScopeKind.MODULE, ScopeKind.PACKAGE, ScopeKind.FUNCTION, ScopeKind.TASK}
)
