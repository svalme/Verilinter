"""The modules in which a generate-loop limit hid the part of a variable that a write touches.

The analysis lists the values of the genvars around a statement to know which elements of an array a write reaches. A loop that
runs more than the iteration limit, or loops around one statement that together take more than the combination limit (both in
`vocabulary/runs/generate_loop_limits.py`), are not listed, and a selector that uses such a genvar is recorded as "capped" in the
region of the write. Only a write whose region was changed by the limit is counted: a loop past the limit that no selector reads
costs the analysis nothing.
"""
from __future__ import annotations

from collections.abc import Callable

from ..parser.traversal.visited_once import VisitedOnce
from ..semantic.scope import Scope
from ..semantic.symbol_table import SymbolTable
from ..semantic.write_region import CAPPED
from .driver_resolver import write_events

CappedModule = tuple[str, str, int, int]  # the module's name, the file spelled as the user gave it, and the line and column it starts at


def modules_with_capped_writes(symbol_table: SymbolTable, spelled: Callable[[str], str]) -> tuple[CappedModule, ...]:
    """The modules, in a fixed order, that hold a write whose region a generate-loop limit left unknown. `spelled` gives a file as
    the user wrote it."""
    found: set[CappedModule] = set()
    for name, scopes in symbol_table.modules.items():
        for module in scopes:
            if _holds_capped_write(module):
                location = module.location or {}
                found.add((name, spelled(module.file or location.get("file", "")), location.get("line", 0), location.get("col", 0)))
    return tuple(sorted(found))


def _holds_capped_write(module: Scope) -> bool:
    seen = VisitedOnce()
    pending = [module]
    while pending:
        scope = pending.pop()
        if not seen.first_time(scope):
            continue
        pending.extend(scope.children)
        for symbol in scope.symbols.values():
            for event in write_events(symbol):
                if any(step and step[0] == CAPPED for step in event.get("write_region", ())):
                    return True
    return False
