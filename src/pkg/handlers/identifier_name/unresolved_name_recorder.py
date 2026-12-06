from __future__ import annotations

from typing import TYPE_CHECKING

from ...semantic.resolution import Resolution, ResolutionStatus, UnresolvedReference
from ...semantic.scope import enclosing_name_owning_scope, scope_chain
from ...semantic.symbol import Symbol
from ...vocabulary.symbols.scope_kind import ScopeKind
from ...vocabulary.symbols.symbol_kind import SymbolKind

if TYPE_CHECKING:
    from ...semantic.symbol_table import SymbolTable
    from ...vnodes.identifier_vnode import IdentifierNameVNode
    from ...walk.context import Context


_GENERATE_SCOPE_KINDS = frozenset({ScopeKind.GENERATE_BLOCK, ScopeKind.GENERATE_FOR})


def _nearest_generate_or_name_owning_scope(scope):
    """The nearest enclosing generate block, else the module, package, subroutine or global scope."""
    for current in scope_chain(scope):
        if current.kind in _GENERATE_SCOPE_KINDS:
            return current
    return enclosing_name_owning_scope(scope)


class UnresolvedNameRecorder:
    """Records a name that has no declaration and provides the placeholder that collects its uses.

    An undeclared name's placeholder lives in the enclosing module, package or subroutine scope, so a name used in
    several generate blocks is one placeholder and one reference. An implicit net belongs to the scope where the
    reference appears, so its placeholder lives in the nearest generate block (or the module outside any): a use
    outside that block does not see it. Rules read `symbol_table.unresolved_references` for the findings, and read
    the placeholder symbol only as a use-tracking symbol.
    """

    def record(
        self,
        name: str,
        resolution: Resolution,
        vnode: IdentifierNameVNode,
        ctx: Context,
        symbol_table: SymbolTable,
    ) -> Symbol | None:
        """Return the placeholder to attach the use to, or None when the name should not be tracked."""
        status = resolution.status
        if status is ResolutionStatus.RESOLVED:
            return resolution.symbol
        if status is ResolutionStatus.UNRESOLVABLE_HERE:
            symbol_table.unresolved_references.append(UnresolvedReference(name, status, vnode.location))
            return None

        kind = (
            SymbolKind.IMPLICIT_NET
            if status is ResolutionStatus.UNRESOLVED_IMPLICIT_NET
            else SymbolKind.VARIABLE
        )
        placeholder = Symbol(name=name, kind=kind)
        owner = (
            _nearest_generate_or_name_owning_scope(ctx.scope())
            if kind is SymbolKind.IMPLICIT_NET
            else enclosing_name_owning_scope(ctx.scope())
        )
        owner.define(placeholder)
        symbol_table.unresolved_references.append(UnresolvedReference(name, status, vnode.location, placeholder))
        return placeholder
