"""Gives a driver block its id and records what kind of driver it is."""
from __future__ import annotations

from typing import TYPE_CHECKING

from ...classifiers.block_kind import driver_block_category, is_checked_always_block
from ...analysis.assignments.assignment_records import driver_id_of
from ...semantic.driver_id import BlockDriverId
from ...vocabulary.findings.location import Location

if TYPE_CHECKING:
    from ...semantic.symbol_table import SymbolTable
    from ...vnodes.base_vnode import BaseVNode
    from ...walk.context import Context


def register_driver_block(
    driver_block: BaseVNode, symbol_table: SymbolTable, ctx: Context
) -> tuple[BlockDriverId, Location]:
    """The id and the location a use event records for the procedural block or continuous assign that owns a
    write. The block's kind is recorded under the id once, here, from its syntax, so no rule has to read it
    back out of the id text. The answer depends on the block alone, so the module's frame keeps it and the
    block's other identifier uses read it from there."""
    registrations = ctx.module_frame.driver_registrations if ctx.module_frame is not None else None
    if registrations is not None and driver_block in registrations:
        return registrations[driver_block]
    driver_id = driver_id_of(driver_block)
    symbol_table.record_driver_kind(driver_id, driver_block_category(driver_block))
    if is_checked_always_block(driver_block.raw):
        symbol_table.record_checked_always_driver(driver_id)
    registration = (driver_id, driver_block.location)
    if registrations is not None:
        registrations[driver_block] = registration
    return registration
