"""Judges select sites against the combinations of their module: Stage 2 for the constant index rule.

A site is judged once for each combination of its module and each generate scope the site was elaborated in. A site no
combination has an entry for is dead code and has no verdicts. Nothing here reads a syntax tree or a scope, and nothing falls
back on a declared default.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...analysis.expressions.width_shape_leaves import leaves_of
from ...analysis.indexing.select_judgment import SelectJudgment, judge_select
from ...analysis.indexing.select_sites import SelectWidthSite
from ...elaboration.module_combos import ModuleCombinations, ModuleCombosRecord
from ..width_and_signedness.assignment_stage2 import SiteStatus
from ..width_and_signedness.combination_facts import facts_of, leaf_key, scopes_holding, users_of_combinations


@dataclass(frozen=True)
class SelectVerdict:
    """The verdict of a select site in one combination and scope. `judgment` is None when no part is out of range, or when the
    instance gives no constant or no vector fact."""

    params: tuple[tuple[str, str], ...]
    scope: str
    instances: tuple[str, ...]  # the instances that use the combination, sorted
    judgment: SelectJudgment | None


@dataclass(frozen=True)
class SelectOutcome:
    site: SelectWidthSite
    status: SiteStatus
    verdicts: tuple[SelectVerdict, ...] = ()

    @property
    def failing(self) -> tuple[SelectVerdict, ...]:
        """The verdicts in which a part of the select is outside its dimension."""
        return tuple(verdict for verdict in self.verdicts if verdict.judgment is not None)


def select_sites_of_payloads(payloads: Iterable[dict]) -> list[SelectWidthSite]:
    """The select sites the workers collected, from their stored form. Sites of another family are not read here."""
    return [SelectWidthSite.from_payload(payload) for payload in payloads if payload["family"] == WidthSiteFamily.SELECT]


def site_leaves(site: SelectWidthSite) -> list:
    """The leaves a select site looks up: the vector, the conditions above it and every part of every selector."""
    parts = (leaf for selector in site.selectors for operand in selector.operands for leaf in leaves_of(operand))
    return [site.base, *(guard.condition for guard in site.guards), *parts]


def judge_select_sites(sites: Iterable[SelectWidthSite], record: ModuleCombosRecord) -> list[SelectOutcome]:
    return [judge_select_site(site, record) for site in sites]


def judge_select_site(site: SelectWidthSite, record: ModuleCombosRecord) -> SelectOutcome:
    """The outcome of `site` in every combination and generate scope of its module."""
    if site.module is None:
        return SelectOutcome(site, SiteStatus.NO_MODULE)
    found = record.modules.get(site.module)
    if found is None:
        return SelectOutcome(site, SiteStatus.DEAD)
    leaves = site_leaves(site)
    if found.limited and not _independent_of_parameters(leaves, found):
        # the walk's cap left the bodies incomplete: the widths and values of the bodies walked stand for the others only
        # when none of them can depend on a parameter
        return SelectOutcome(site, SiteStatus.DEAD)
    users = users_of_combinations(found)
    verdicts = []
    for index, combination in sorted(enumerate(found.combinations), key=lambda item: item[1].params):
        for scope in scopes_holding(combination, leaves):
            judgment = judge_select(site, facts_of(combination, scope))
            verdicts.append(SelectVerdict(combination.params, scope, tuple(sorted(users.get(index, ()))), judgment))
    return SelectOutcome(site, SiteStatus.JUDGED if verdicts else SiteStatus.DEAD, tuple(verdicts))


def _independent_of_parameters(leaves: list, found: ModuleCombinations) -> bool:
    return all(leaf_key(leaf) in found.parameter_free for leaf in leaves)
