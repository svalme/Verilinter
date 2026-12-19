"""The formal arguments of one call of a function or a task as the compiler elaborated them, for `Combination.arguments`."""
from __future__ import annotations

from collections.abc import Iterator

import pyslang as sl

from .module_combos import ArgumentBinding
from .port_bindings import ARGUMENT_DIRECTIONS, connected_operand, written_in
from ..vocabulary.symbols.port_direction import PortDirection

NO_FORMAL = ArgumentBinding("", PortDirection.INPUT, None, None, False)
"""The formal of an argument of a system function or task, which declares none. It is stored so that a call the design
elaborates can be told from one it does not (a generate branch no instance holds)."""


def call_arguments(call: object) -> Iterator[tuple[object, ArgumentBinding]]:
    """The actual arguments of `call`, each with the formal it is passed to, in the order the callee declares its formals (the
    compiler has placed a named argument). The actual is the expression the author wrote, without the conversion to the formal's
    type that wraps an input or the assignment that wraps an output, whatever its type. The arguments of a system function or
    task have `NO_FORMAL`. An argument the call leaves out (the compiler supplies the default the callee declares, which is
    written in the callee) gives nothing, and neither does a call the compiler could not bind."""
    if call.isSystemCall:
        formals = None
    elif call.subroutine is None:
        return
    else:
        formals = call.subroutine.arguments
    for index, argument in enumerate(call.arguments):
        operand = connected_operand(argument, integral_only=False)
        if operand is None or not written_in(operand, call):
            continue
        if formals is None:
            yield operand, NO_FORMAL
            continue
        formal = formals[index] if index < len(formals) else None
        if formal is None:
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
