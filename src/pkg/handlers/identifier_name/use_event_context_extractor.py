from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ...parser.syntax import branch_exclusivity_signature, enclosing_assignment_expression, enclosing_continuous_assign, enclosing_for_loop_ids, enclosing_port_connection, enclosing_procedural_block, enclosing_task_declaration, identifier_access_modes, is_nonblocking_assignment_node, is_system_task_output_argument
from ...analysis.assignments.assignment_records import statement_id_of
from ...analysis.assignments.write_regions import write_region_of_identifier
from ...analysis.structures.subroutines import subroutine_formal_direction

from ...semantic.driver_id import DriverId
from ...vocabulary.symbols.port_direction import PortDirection
from .driver_registration import register_driver_block

if TYPE_CHECKING:
    from ...semantic.symbol_table import SymbolTable
    from ...vnodes.identifier_vnode import IdentifierNameVNode
    from ...walk.context import Context


@dataclass(frozen=True)
class UseEventContext:
    """Rich syntactic and semantic context accompanying an identifier use event."""

    is_read: bool
    is_write: bool
    driver_id: DriverId | None
    driver_location: dict[str, Any] | None
    branch_signature: tuple[tuple[str, int], ...] | None
    statement_id: str | None
    in_port_connection: bool
    is_nonblocking_write: bool
    loop_ids: tuple[str, ...]
    write_region: tuple[tuple[object, ...], ...] = ()

    def to_use_kwargs(self) -> dict[str, Any]:
        """Convert to keyword arguments expected by `Symbol.add_use`."""
        return {
            "read": self.is_read,
            "write": self.is_write,
            "driver_id": self.driver_id,
            "driver_location": self.driver_location,
            "branch_signature": self.branch_signature,
            "statement_id": self.statement_id,
            "in_port_connection": self.in_port_connection,
            "is_nonblocking_write": self.is_nonblocking_write,
            "loop_ids": self.loop_ids,
            "write_region": self.write_region,
        }


class UseEventContextExtractor:
    """Extracts execution and use-event context (access modes, driver block IDs,

    branch exclusivity, statement IDs, loop IDs) for an identifier reference.
    """

    def extract(
        self,
        vnode: IdentifierNameVNode,
        ctx: Context,
        symbol_table: SymbolTable,
    ) -> UseEventContext:
        is_read, is_write = identifier_access_modes(ctx, vnode.raw)
        if is_system_task_output_argument(vnode.raw, ctx):
            # `$readmemh(file, mem)`/`$value$plusargs(fmt, x)` populate this
            # argument rather than reading it, but identifier_access_modes has
            # no notion of a system-task argument at all and falls through to
            # a plain read.
            is_read, is_write = False, True
        else:
            subroutine_direction = subroutine_formal_direction(vnode.raw, symbol_table, ctx)
            if subroutine_direction is PortDirection.OUTPUT:
                is_read, is_write = False, True
            elif subroutine_direction in (PortDirection.INOUT, PortDirection.REF):
                is_read, is_write = True, True
            elif subroutine_direction is PortDirection.INPUT:
                is_read, is_write = True, False

        driver_block = enclosing_procedural_block(ctx) or enclosing_continuous_assign(ctx) or enclosing_task_declaration(ctx)
        driver_id = None
        driver_location = None
        if driver_block is not None:
            driver_id, driver_location = register_driver_block(driver_block, symbol_table, ctx)

        branch_signature = branch_exclusivity_signature(
            vnode.raw, vnode.tree, construct_registry=symbol_table.branch_constructs, cache=ctx
        )

        assignment_node = enclosing_assignment_expression(ctx)
        statement_id = None
        if assignment_node is not None:
            statement_id = statement_id_of(assignment_node.location)

        in_port_connection = enclosing_port_connection(ctx) is not None

        is_nonblocking_write = (
            is_write
            and assignment_node is not None
            and is_nonblocking_assignment_node(assignment_node.raw)
        )

        loop_ids = enclosing_for_loop_ids(ctx)

        return UseEventContext(
            is_read=is_read,
            is_write=is_write,
            driver_id=driver_id,
            driver_location=driver_location,
            branch_signature=branch_signature,
            statement_id=statement_id,
            in_port_connection=in_port_connection,
            is_nonblocking_write=is_nonblocking_write,
            loop_ids=loop_ids,
            write_region=write_region_of_identifier(vnode.raw, ctx.scope(), ctx) if is_write else (),
        )
