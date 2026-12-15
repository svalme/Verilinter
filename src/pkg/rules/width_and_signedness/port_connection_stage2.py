"""Port connection sites as Stage 2 reads them: read back from the plain data the workers return."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from enum import StrEnum

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...analysis.expressions.width_shape_leaves import leaves_of
from ...analysis.port_connections.port_connection_judgment import PortFacts, PortJudgment, PortOperand, is_equivalence_style, judge_port_connection
from ...analysis.port_connections.port_connection_sites import PortConnectionSite
from ...elaboration.module_combos import ModuleCombinations, ModuleCombosRecord, PortBinding
from ...vocabulary.symbols.binding_style import BindingStyle
from .combination_facts import facts_of, leaf_key, users_of_combinations


def port_connection_sites_of_payloads(payloads: Iterable[dict]) -> list[PortConnectionSite]:
    return [PortConnectionSite.from_payload(payload) for payload in payloads if payload["family"] == WidthSiteFamily.PORT_CONNECTION]


class SiteStatus(StrEnum):
    NO_MODULE = "no_module"  # the site is not in a module, so there is no combination to judge it in
    DEAD = "dead"  # the module, or the scope the site is in, is elaborated by no instance
    JUDGED = "judged"  # at least one combination and scope has the ports of the instance


@dataclass(frozen=True)
class PortVerdict:
    """The verdict of one connection in one combination and scope. `judgment` is None when nothing is judged there."""

    port_name: str
    params: tuple[tuple[str, str], ...]
    scope: str
    instances: tuple[str, ...]  # the instances that use the combination, sorted
    judgment: PortJudgment | None


class PortConnectionRule(StrEnum):
    """The rules that read one port connection judgment."""

    WIDTH_MISMATCH = "PORT_CONNECTION_WIDTH_MISMATCH"
    SIGNEDNESS_MISMATCH = "PORT_CONNECTION_SIGNEDNESS_MISMATCH"
    ARITHMETIC_TRUNCATION = "PORT_CONNECTION_ARITHMETIC_TRUNCATION"
    IMPLICIT_TYPE_MISMATCH = "IMPLICIT_PORT_TYPE_MISMATCH"
    WIDTH_UNKNOWN = "PORT_CONNECTION_WIDTH_UNKNOWN"

    def reports(self, site: PortConnectionSite, judgment: PortJudgment) -> bool:
        """The mismatch rules leave a `.name` or `.*` connection to the rule for equivalent types: the language
        requires those to join equivalent types, so it is a different claim. An unknown width is judged for every style."""
        if self is PortConnectionRule.WIDTH_UNKNOWN:
            return judgment.unknown is not None
        if self is PortConnectionRule.IMPLICIT_TYPE_MISMATCH:
            return is_equivalence_style(site) and judgment.type_difference is not None
        if is_equivalence_style(site):
            return False
        if self is PortConnectionRule.WIDTH_MISMATCH:
            return judgment.width is not None
        if self is PortConnectionRule.ARITHMETIC_TRUNCATION:
            return judgment.capacity is not None
        return judgment.signedness is not None


@dataclass(frozen=True)
class PortSiteOutcome:
    site: PortConnectionSite
    status: SiteStatus
    verdicts: tuple[PortVerdict, ...] = ()

    def failing(self, rule: PortConnectionRule) -> tuple[PortVerdict, ...]:
        """The verdicts in which `rule` reports."""
        return tuple(verdict for verdict in self.verdicts if verdict.judgment is not None and rule.reports(self.site, verdict.judgment))


class _NamedPorts:
    """The ports of each instance by name, built once for an instance however many connections it has. An instance is named by
    its module, the combination and scope it is elaborated in, and its own name."""

    def __init__(self) -> None:
        self._by_instance: dict[tuple, dict[str, list[PortBinding]]] = {}

    def of(self, instance: tuple, bindings: tuple[PortBinding, ...]) -> dict[str, list[PortBinding]]:
        found = self._by_instance.get(instance)
        if found is None:
            found = self._by_instance[instance] = _named_index(bindings)
        return found


def _named_index(bindings: tuple[PortBinding, ...]) -> dict[str, list[PortBinding]]:
    index: dict[str, list[PortBinding]] = {}
    for binding in bindings:
        index.setdefault(binding.port_name, []).append(binding)
    return index


def judge_port_site(site: PortConnectionSite, record: ModuleCombosRecord, named: _NamedPorts | None = None) -> PortSiteOutcome:
    """The outcome of `site` in every combination and generate scope of its module."""
    if site.module is None:
        return PortSiteOutcome(site, SiteStatus.NO_MODULE)
    found = record.modules.get(site.module)
    if found is None:
        return PortSiteOutcome(site, SiteStatus.DEAD)
    verdicts = _port_verdicts(site, found, record, _NamedPorts() if named is None else named)
    return PortSiteOutcome(site, SiteStatus.JUDGED if verdicts else SiteStatus.DEAD, tuple(verdicts))


def judge_port_sites(sites: Iterable[PortConnectionSite], record: ModuleCombosRecord) -> list[PortSiteOutcome]:
    named = _NamedPorts()
    return [judge_port_site(site, record, named) for site in sites]


def _port_facts(binding: PortBinding) -> PortFacts:
    return PortFacts(
        binding.direction,
        binding.width,
        binding.signed,
        binding.is_type_parameter,
        binding.is_interface,
        binding.uses_default,
        binding.array_size,
        binding.four_state,
        binding.operand_four_state,
        binding.is_integral,
    )


def _bindings_of(site: PortConnectionSite, bindings: tuple[PortBinding, ...], named: _NamedPorts, instance: tuple) -> list[PortBinding]:
    """The ports of the instance that `site` connects."""
    if site.style is BindingStyle.WILDCARD:
        return [binding for binding in bindings if binding.port_name not in site.explicit_ports]
    if site.style is BindingStyle.ORDERED:
        return [] if site.port_index is None or site.port_index >= len(bindings) else [bindings[site.port_index]]
    return named.of(instance, bindings).get(site.port_name or "", [])


def _port_verdicts(site: PortConnectionSite, found: ModuleCombinations, record: ModuleCombosRecord, named: _NamedPorts) -> list[PortVerdict]:
    users = users_of_combinations(found)
    leaves = leaves_of(site.expr) + leaves_of(site.capacity_expr)
    # a module the walk's cap left incomplete has the widths of the bodies walked: they stand for the bodies not walked only for
    # an expression that cannot depend on a parameter. A port of a child the cap left incomplete has no width that stands for it.
    expression_known = not found.limited or all(leaf_key(leaf) in found.parameter_free for leaf in leaves)
    key = leaf_key(site.instance)
    verdicts = []
    for index, combination in sorted(enumerate(found.combinations), key=lambda item: item[1].params):
        for scope in sorted(combination.ports):
            bindings = combination.ports[scope].get(key)
            if bindings is None:
                continue
            facts = facts_of(combination, scope)
            for binding in _bindings_of(site, bindings, named, (site.module, index, scope, key)):
                operand = None if binding.operand is None else PortOperand(binding.operand.width, binding.operand.signed, binding.operand.constant)
                judgment = judge_port_connection(site, _port_facts(binding), facts, operand)
                child = record.modules.get(binding.child) if binding.child is not None else None
                if judgment is not None and (not expression_known or (child is not None and child.limited)):
                    judgment = replace(judgment, width=None, unknown=None, capacity=None, type_difference=None)
                verdicts.append(PortVerdict(binding.port_name, combination.params, scope, tuple(sorted(users.get(index, ()))), judgment))
    return verdicts
