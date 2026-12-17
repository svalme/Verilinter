"""Judges index sites against the combinations of their module: Stage 2 for the array index width rule.

A site is judged once for each combination of its module and each generate scope the site was elaborated in. A site no
combination has an entry for is dead code and has no verdicts. A site whose indexes name nothing (a literal index) has no leaf to place it in a scope: it is
unplaced, not dead. Nothing here reads a syntax tree or a scope, and nothing falls
back on a declared default.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...analysis.expressions.width_shape_leaves import leaves_of
from ...analysis.indexing.index_judgment import IndexJudgment, judge_index
from ...analysis.indexing.index_sites import IndexWidthSite
from ...elaboration.module_combos import Combination, ModuleCombinations, ModuleCombosRecord
from ..width_and_signedness.assignment_stage2 import SiteStatus
from ..width_and_signedness.combination_facts import facts_of, leaf_key, scopes_holding, users_of_combinations


@dataclass(frozen=True)
class IndexVerdict:
    """The verdict of an index site in one combination and scope. `judgment` is None when no select is too narrow, or when
    the instance gives an index no plain width."""

    params: tuple[tuple[str, str], ...]
    scope: str
    instances: tuple[str, ...]  # the instances that use the combination, sorted
    judgment: IndexJudgment | None


@dataclass(frozen=True)
class IndexOutcome:
    site: IndexWidthSite
    status: SiteStatus
    verdicts: tuple[IndexVerdict, ...] = ()

    @property
    def failing(self) -> tuple[IndexVerdict, ...]:
        """The verdicts in which an index is narrower than its array dimension needs."""
        return tuple(verdict for verdict in self.verdicts if verdict.judgment is not None)


def index_sites_of_payloads(payloads: Iterable[dict]) -> list[IndexWidthSite]:
    """The index sites the workers collected, from their stored form. Sites of another family are not read here."""
    return [IndexWidthSite.from_payload(payload) for payload in payloads if payload["family"] == WidthSiteFamily.INDEX]


def judge_index_sites(sites: Iterable[IndexWidthSite], record: ModuleCombosRecord) -> list[IndexOutcome]:
    return [judge_index_site(site, record) for site in sites]


def judge_index_site(site: IndexWidthSite, record: ModuleCombosRecord) -> IndexOutcome:
    """The outcome of `site` in every combination and generate scope of its module."""
    if site.module is None:
        return IndexOutcome(site, SiteStatus.NO_MODULE)
    found = record.modules.get(site.module)
    if found is None:
        return IndexOutcome(site, SiteStatus.DEAD)
    judged = _known_selects(site, found)
    leaves = [leaf for select in site.selects for leaf in leaves_of(select.index)]
    if not leaves:
        return IndexOutcome(site, SiteStatus.UNPLACED)
    verdicts = _verdicts(judged, found, leaves)
    return IndexOutcome(site, SiteStatus.JUDGED if verdicts else SiteStatus.DEAD, tuple(verdicts))


def _known_selects(site: IndexWidthSite, found: ModuleCombinations) -> IndexWidthSite:
    """The site with the selects whose answer the walked bodies give. A module the walk's cap left incomplete has the sizes
    and widths of the bodies walked: they stand for the bodies not walked only when no dimension names a parameter and the
    index cannot depend on one."""
    if not found.limited:
        return site
    kept = tuple(
        select
        for select in site.selects
        if not select.names_parameter and all(leaf_key(leaf) in found.parameter_free for leaf in leaves_of(select.index))
    )
    return replace(site, selects=kept)


def _verdicts(site: IndexWidthSite, found: ModuleCombinations, leaves: list) -> list[IndexVerdict]:
    users = users_of_combinations(found)
    verdicts = []
    for index, combination in sorted(enumerate(found.combinations), key=lambda item: item[1].params):
        for scope in scopes_holding(combination, leaves):
            judgment = judge_index(site, facts_of(combination, scope), _sizes_of(combination)) if site.selects else None
            verdicts.append(IndexVerdict(combination.params, scope, tuple(sorted(users.get(index, ()))), judgment))
    return verdicts


def _sizes_of(combination: Combination):
    return combination.arrays.get
