from collections.abc import Iterator
from typing import Any

from ...vocabulary.findings.claim import Claim
from ...vocabulary.findings.profile import RuleProfile
from ...vocabulary.findings.category import RuleCategory
from ..base_symbol_rule import BaseSymbolRule
from ...semantic.symbol_table import SymbolTable
from ..module_rule_runner import module_rule_runner

_WHITE, _GRAY, _BLACK = 0, 1, 2


@module_rule_runner.register
class CircularModuleInstantiationRule(BaseSymbolRule):
    code = "CIRCULAR_MODULE_INSTANTIATION"
    claim = Claim.DEFECT
    category = RuleCategory.MODULE_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT, RuleProfile.SV_RTL_SUBSET, RuleProfile.LEGACY_VERILOG)

    def run(self, symbol_table: SymbolTable) -> list[dict[str, Any]]:
        diagnostics: list[dict[str, Any]] = []

        graph: dict[str, list[tuple[str, Any]]] = {}
        for from_module, to_module, loc in symbol_table.instantiation_edges:
            graph.setdefault(from_module, []).append((to_module, loc))

        color: dict[str, int] = {}
        path: list[str] = []
        reported: set[frozenset[str]] = set()

        def enter(node: str) -> Iterator[tuple[str, Any]]:
            color[node] = _GRAY
            path.append(node)
            return iter(graph.get(node, []))

        for module_name in graph:
            if color.get(module_name, _WHITE) != _WHITE:
                continue
            pending = [enter(module_name)]  # the edges still to follow from each module on the path
            while pending:
                edge = next(pending[-1], None)
                if edge is None:
                    pending.pop()
                    color[path.pop()] = _BLACK
                    continue
                neighbor, loc = edge
                state = color.get(neighbor, _WHITE)
                if state == _WHITE:
                    pending.append(enter(neighbor))
                elif state == _GRAY:
                    cycle_start = path.index(neighbor)
                    cycle_nodes = path[cycle_start:] + [neighbor]
                    signature = frozenset(cycle_nodes)
                    if signature in reported:
                        continue
                    reported.add(signature)
                    if symbol_table.recursion_check is not None and not symbol_table.recursion_check(
                        sorted(signature)
                    ):
                        continue

                    message = (
                        "Circular module instantiation: "
                        + " -> ".join(f"'{name}'" for name in cycle_nodes)
                    )
                    diagnostic = self.report_at(loc, message)
                    diagnostics.append(diagnostic)

        return diagnostics
