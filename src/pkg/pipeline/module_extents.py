"""Where each module of a file lies and which of its parameters a combination of the compilation can set, kept with the file's result.

The second walk of a file under the parameter values of one combination (`shape_pass.py`) keeps only the findings inside
the module it walked, so it needs each module's lines. It injects only the value parameters, so it needs the names of the type
parameters, and it needs each value parameter's default to tell a combination that has the defaults from one that does not."""
from __future__ import annotations

from typing import Any

from ..elaboration.combos.parameter_invariance import parameter_declarators
from ..parser.syntax import is_module_declaration_node
from ..semantic.scope import Scope
from ..vocabulary.symbols.symbol_kind import SymbolKind


def module_extents(tree: Any, modules: dict[str, list[Scope]]) -> list[dict[str, Any]]:
    """One entry for each module declared at the top of the file: its name, first and last line, the names of its type parameters,
    and the integer default of each overridable value parameter (None when the default is not a constant the walk folds).
    `modules` is the walk's table of module scopes by name."""
    found: list[dict[str, Any]] = []
    root = tree.root
    # a file of one module has that module as its root, a file of several has a compilation unit holding them
    declarations = [root] if is_module_declaration_node(root) else list(getattr(root, "members", None) or ())
    for member in declarations:
        if not is_module_declaration_node(member):
            continue
        manager = tree.sourceManager
        name = str(member.header.name.valueText)
        span = member.sourceRange
        declared = [d for d in parameter_declarators(member) if not d.is_local]
        scope = next((s for s in modules.get(name, ()) if s.location is not None), None)
        symbols = {} if scope is None else scope.symbols
        defaults = {}
        for parameter in declared:
            if parameter.is_type:
                continue
            symbol = symbols.get(parameter.name)
            value = getattr(symbol, "value", None) if symbol is not None and symbol.kind is SymbolKind.PARAMETER else None
            defaults[parameter.name] = value if isinstance(value, int) else None
        found.append(
            {
                "name": name,
                "start_line": manager.getLineNumber(span.start),
                "end_line": manager.getLineNumber(span.end),
                "type_parameters": sorted(d.name for d in declared if d.is_type),
                "defaults": defaults,
            }
        )
    return found
