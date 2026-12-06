from __future__ import annotations

from ...parser.syntax import clocking_declaration_event, clocking_declaration_signals
from ...parser.types import ClockingDeclarationNode
from ...resolvers.driver_resolver import clocking_driver_id
from ...semantic.symbol import Symbol
from ...vocabulary.symbols.symbol_kind import SymbolKind
from ...semantic.symbol_table import SymbolTable
from ...vnodes.base_vnode import BaseVNode
from ...vnodes.syntax_vnode import SyntaxVNode
from ...vnodes.register_vnodes import vnode_factory
from ...walk.context import Context
from ...walk.dispatch import dispatch
from ..identifier_name.symbol_resolver import symbol_named
from ..syntax_node_handler import SyntaxNodeHandler


@dispatch.register(ClockingDeclarationNode)
class ClockingDeclarationHandler(SyntaxNodeHandler):
    """Handles ClockingDeclarationSyntax by registering clocking signal use-events (reads and writes)
    into the active module scope's symbol table with driver IDs representing the clocking block."""

    def update_context(self, ctx: Context, vnode: SyntaxVNode, symbol_table: SymbolTable) -> Context:
        clocking_loc = vnode.location or {}
        driver_id = clocking_driver_id(clocking_loc)

        scope = ctx.scope()
        signals = clocking_declaration_signals(vnode.raw, vnode.tree)
        for name, is_input, is_output, loc in signals:
            symbol = symbol_named(scope, name)
            if symbol is None:
                symbol = Symbol(name=name, kind=SymbolKind.VARIABLE)
                scope.add_symbol(symbol)

            if is_output:
                symbol.add_use(
                    loc,
                    read=False,
                    write=True,
                    driver_id=driver_id,
                    driver_location=clocking_loc,
                )
            if is_input:
                symbol.add_use(
                    loc,
                    read=True,
                    write=False,
                )

        return ctx.push(vnode)

    def children(self, vnode: SyntaxVNode) -> list[BaseVNode]:
        event_node = clocking_declaration_event(vnode.raw)
        if event_node is not None:
            return [vnode_factory.create(event_node, vnode.tree)]
        return []
