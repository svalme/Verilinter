from ...walk.context import Context
from ...parser.syntax import declarator_has_initializer, declarator_interface_type_name, declarator_named_type_dimension_count, declarator_initializer_expression, declarator_is_event, declarator_is_enum_member, declarator_storage_kind, declarator_is_localparam, declarator_is_parameter, declarator_is_port, declarator_name, declarator_packed_dimension_texts, declarator_port_direction, declarator_unpacked_dimension_texts, enclosing_continuous_assign, enclosing_procedural_block, source_text_for_node
from ...analysis.expressions.declarator_constants import declarator_initializer_value, declarator_packed_range
from ..identifier_name.driver_registration import register_driver_block
from ...semantic.scope import enclosing_module_scope
from ...semantic.shape_values import shape_value
from ...semantic.symbol import Symbol
from ...vocabulary.symbols.symbol_kind import SymbolKind
from ...semantic.symbol_table import SymbolTable
from ...vnodes.syntax_vnode import SyntaxVNode
from ..syntax_node_handler import SyntaxNodeHandler
from ...vocabulary.symbols.scope_kind import ScopeKind


class DeclaratorHandler(SyntaxNodeHandler):
    def update_context(self, ctx: Context, vnode: SyntaxVNode, symbol_table: SymbolTable) -> Context:
        name = declarator_name(vnode.raw)
        if not name:
            return ctx.push(vnode)
        if declarator_is_enum_member(ctx):
            kind = SymbolKind.ENUM_MEMBER
        elif declarator_is_parameter(ctx):
            kind = SymbolKind.PARAMETER
        elif ctx.scope().kind == ScopeKind.AGGREGATE:
            kind = SymbolKind.FIELD
        else:
            kind = SymbolKind.VARIABLE
        symbol = Symbol(name=name, kind=kind)
        if kind is SymbolKind.PARAMETER:
            symbol.is_localparam = declarator_is_localparam(ctx)
        elif kind is SymbolKind.ENUM_MEMBER:
            symbol.is_constant = True
        symbol.is_port = declarator_is_port(ctx)
        if symbol.is_port:
            symbol.port_direction = declarator_port_direction(ctx)
        symbol.msb, symbol.lsb = declarator_packed_range(ctx)
        symbol.packed_dimensions = declarator_packed_dimension_texts(ctx, vnode.tree)
        symbol.unpacked_dimensions = declarator_unpacked_dimension_texts(vnode.raw, vnode.tree)
        symbol.is_event = declarator_is_event(ctx)
        symbol.storage_kind = declarator_storage_kind(ctx)
        symbol.interface_type_name = declarator_interface_type_name(ctx)
        symbol.named_type_dimension_count = declarator_named_type_dimension_count(ctx)
        symbol.add_declaration(vnode.location)
        if declarator_has_initializer(vnode.raw):
            symbol.has_declaration_initializer = True
            # Compute driver_id the same way IdentifierNameHandler does for every
            # other write in this block -- otherwise this initializer write has
            # driver_id=None and READ_BEFORE_WRITE's seen_blocking_write_by_driver
            # scan never counts it, so a loop header's own condition read (e.g.
            # `for (int i = 0; i < N; i++)`) false-flags as reading before a write.
            driver_block = enclosing_procedural_block(ctx) or enclosing_continuous_assign(ctx)
            driver_id = None
            driver_location = None
            if driver_block is not None:
                driver_id, driver_location = register_driver_block(driver_block, symbol_table, ctx)
            symbol.add_use(
                vnode.location,
                write=True,
                driver_id=driver_id,
                driver_location=driver_location,
            )
            init_expr = declarator_initializer_expression(vnode.raw)
            if init_expr is not None and symbol.initializer_text is None:
                symbol.initializer_text = source_text_for_node(init_expr, vnode.tree)
            if kind.is_compile_time_constant:
                symbol.value = declarator_initializer_value(vnode.raw, scope=ctx.scope())
        if kind is SymbolKind.PARAMETER and not symbol.is_localparam and symbol_table.shape is not None:
            module = enclosing_module_scope(ctx.scope())
            shaped = shape_value(symbol_table.shape, module.name if module is not None else "", name)
            if shaped is not None:
                symbol.value = shaped  # the walk of one module under the values of one combination (`pipeline/shape_pass.py`)
        ctx.scope().define(symbol)
        return ctx.push(vnode)

    def __str__(self) -> str:
        return "DeclaratorHandler"
