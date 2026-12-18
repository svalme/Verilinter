"""The formal arguments of one call of a function or a task as the compiler elaborated them, for `Combination.arguments`."""
from __future__ import annotations

from collections.abc import Iterator

import pyslang as sl

from .module_combos import ArgumentBinding
from .port_bindings import ARGUMENT_DIRECTIONS, connected_operand, written_in
from ..vocabulary.symbols.port_direction import PortDirection


def call_arguments(call: object) -> Iterator[tuple[object, ArgumentBinding]]:
    """The actual arguments of `call`, each with the formal it is passed to, in the order the callee declares its formals (the
    compiler has placed a named argument). The actual is the expression the author wrote, without the conversion to the formal's
    type that wraps an input or the assignment that wraps an output. A call of a system function or task, an argument that is not
    an integral expression, and an argument the call leaves out (the compiler supplies the default the callee declares, which is
    written in the callee) give nothing."""
    if call.isSystemCall or call.subroutine is None:
        return
    for formal, argument in zip(call.subroutine.arguments, call.arguments):
        operand = connected_operand(argument)
        if operand is None or not written_in(operand, call):
            continue
        formal_type = formal.type
        integral = formal_type is not None and formal_type.isIntegral
        yield operand, ArgumentBinding(
            formal.name,
            ARGUMENT_DIRECTIONS.get(formal.direction, PortDirection.INPUT),
            formal_type.bitWidth if integral else None,
            bool(formal_type.isSigned) if integral else None,
            integral or formal_type is None or formal_type.kind == sl.SymbolKind.ErrorType,
        )
