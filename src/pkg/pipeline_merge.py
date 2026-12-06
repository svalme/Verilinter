"""Pipeline cross-file merge and diagnostic post-processing shared by tree and path runs."""
from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .diagnostics import enrich_diagnostics, filter_by_baseline, sort_diagnostics
from .elaboration.elaborated_widths import ElaboratedWidths
from .resolvers.connection_records import resolve_connections
from .semantic.scope import Scope
from .semantic.symbol_serialization import symbol_from_dict
from .semantic.symbol_table import SymbolTable
from .vocabulary.symbols.scope_kind import ScopeKind
from .workers import WorkerResult


def build_cross_file_symbol_table(
    results: list[WorkerResult],
    widths: ElaboratedWidths | None = None,
    widths_skipped: bool = False,
) -> SymbolTable:
    """Aggregate per-file module scopes, primitives, references, and instantiations, then resolve connections."""
    symbol_table = SymbolTable()
    symbol_table.connection_widths_skipped = widths_skipped

    for result in results:
        for module in result.modules:
            location = dict(module["location"])
            if module.get("file"):
                location["file"] = module["file"]
            scope = Scope(kind=ScopeKind.MODULE, name=module["name"], location=location)
            scope.file = module.get("file")
            listed = module.get("overridable_parameters")
            scope.overridable_parameters = None if listed is None else tuple(listed)
            for symbol_data in module.get("symbols", []):
                symbol = symbol_from_dict(symbol_data)
                scope.define(symbol)
            symbol_table.modules.setdefault(module["name"], []).append(scope)

        symbol_table.primitives.update(result.primitives)
        symbol_table.module_references.extend(result.module_references)
        symbol_table.instantiation_edges.extend(result.instantiation_edges)
        symbol_table.instantiations.extend(result.instantiations)

    resolve_connections(symbol_table, widths)
    return symbol_table


def collect_worker_outputs(
    results: Sequence[WorkerResult],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Flatten per-file worker diagnostics and traversal truncations in input order."""
    diagnostics: list[dict[str, Any]] = []
    truncations: list[dict[str, Any]] = []
    for result in results:
        diagnostics.extend(result.diagnostics)
        truncations.extend(result.truncations)
    return diagnostics, truncations


def finalize_diagnostics(
    diagnostics: list[dict[str, Any]],
    *,
    severity_overrides: dict[str, str] | None = None,
    baseline_path: Path | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """Enrich, sort, and apply baseline suppression to collected diagnostics."""
    diagnostics = enrich_diagnostics(diagnostics, severity_overrides)
    diagnostics = sort_diagnostics(diagnostics)
    reported_count = len(diagnostics)
    diagnostics = filter_by_baseline(diagnostics, baseline_path)
    return diagnostics, reported_count - len(diagnostics)
