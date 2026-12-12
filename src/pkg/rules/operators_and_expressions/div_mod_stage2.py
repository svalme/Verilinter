"""Judges division sites against the combinations of their module: Stage 2 for the constant zero divisor rule.

A site is judged once for each combination of its module and each generate scope the site was elaborated in. A site no
combination has an entry for is dead code and has no verdicts. A divisor that is not a constant in the instance is not judged.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...analysis.expressions.width_shape_constants import shape_constant
from ...analysis.expressions.width_shape_leaves import leaves_of
from ...analysis.operators.div_mod_sites import DivModSite
from ...elaboration.module_combos import ModuleCombosRecord
from ..width_and_signedness.assignment_stage2 import SiteStatus
from ..width_and_signedness.combination_facts import facts_of, leaf_key, scopes_holding, users_of_combinations


@dataclass(frozen=True)
class DivModVerdict:
    """The verdict of a site in one combination and scope. `zero` says the divisor is the constant zero there."""

    params: tuple[tuple[str, str], ...]
    scope: str
    instances: tuple[str, ...]
    zero: bool


@dataclass(frozen=True)
class DivModOutcome:
    site: DivModSite
    status: SiteStatus
    verdicts: tuple[DivModVerdict, ...] = ()

    @property
    def failing(self) -> tuple[DivModVerdict, ...]:
        return tuple(verdict for verdict in self.verdicts if verdict.zero)


def div_mod_sites_of_payloads(payloads: Iterable[dict]) -> list[DivModSite]:
    return [DivModSite.from_payload(payload) for payload in payloads if payload["family"] == WidthSiteFamily.DIV_MOD]


def judge_div_mod_sites(sites: Iterable[DivModSite], record: ModuleCombosRecord) -> list[DivModOutcome]:
    return [judge_div_mod_site(site, record) for site in sites]


def _constant(site: DivModSite, facts) -> int | None:
    """The value of the divisor in the instance: worked out from its parts, else the one the compiler kept for the whole."""

    def constant_of(leaf):
        fact = facts(leaf)
        return None if fact is None else fact.constant

    value = shape_constant(site.divisor, constant_of)
    return constant_of(site.text) if value is None else value


def judge_div_mod_site(site: DivModSite, record: ModuleCombosRecord) -> DivModOutcome:
    if site.module is None:
        return DivModOutcome(site, SiteStatus.NO_MODULE)
    found = record.modules.get(site.module)
    if found is None:
        return DivModOutcome(site, SiteStatus.DEAD)
    leaves = [site.text, *leaves_of(site.divisor)]
    # a module the walk's cap left incomplete: the constants of the bodies walked stand for the others only when the divisor
    # cannot depend on a parameter
    known = not found.limited or all(leaf_key(leaf) in found.parameter_free for leaf in leaves)
    users = users_of_combinations(found)
    verdicts = []
    for index, combination in sorted(enumerate(found.combinations), key=lambda item: item[1].params):
        for scope in scopes_holding(combination, leaves):
            facts = facts_of(combination, scope)
            zero = known and _constant(site, facts) == 0
            verdicts.append(DivModVerdict(combination.params, scope, tuple(sorted(users.get(index, ()))), zero))
    return DivModOutcome(site, SiteStatus.JUDGED if verdicts else SiteStatus.DEAD, tuple(verdicts))
