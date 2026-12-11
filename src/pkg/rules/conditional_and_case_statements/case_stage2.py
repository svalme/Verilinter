"""Judges case sites against the combinations of their module: Stage 2 for `FULL_PARALLEL_CASE_NOT_HELD`.

The `parallel_case` half needs no width, so a site whose items overlap fails whatever the instances are. The `full_case` half
is judged once for each combination of the site's module and each generate scope it was elaborated in.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...analysis.case_coverage.case_judgment import case_is_not_full
from ...analysis.case_coverage.case_sites import CaseWidthSite
from ...analysis.expressions.width_shape_leaves import leaves_of
from ...elaboration.module_combos import ModuleCombosRecord
from ..width_and_signedness.assignment_stage2 import SiteStatus
from ..width_and_signedness.combination_facts import facts_of, leaf_key, scopes_holding, users_of_combinations


@dataclass(frozen=True)
class CaseVerdict:
    """The verdict of the `full_case` half in one combination and scope; `not_full` is None when it could not be judged."""

    params: tuple[tuple[str, str], ...]
    scope: str
    instances: tuple[str, ...]
    not_full: bool | None


@dataclass(frozen=True)
class CaseOutcome:
    site: CaseWidthSite
    status: SiteStatus
    verdicts: tuple[CaseVerdict, ...] = ()

    @property
    def failing(self) -> tuple[CaseVerdict, ...]:
        """The verdicts in which the items leave a selector value unmatched."""
        return tuple(verdict for verdict in self.verdicts if verdict.not_full)


def case_sites_of_payloads(payloads: Iterable[dict]) -> list[CaseWidthSite]:
    return [CaseWidthSite.from_payload(payload) for payload in payloads if payload["family"] == WidthSiteFamily.CASE]


def judge_case_sites(sites: Iterable[CaseWidthSite], record: ModuleCombosRecord) -> list[CaseOutcome]:
    return [judge_case_site(site, record) for site in sites]


def judge_case_site(site: CaseWidthSite, record: ModuleCombosRecord) -> CaseOutcome:
    if site.module is None or site.selector is None or site.coverage is None:
        return CaseOutcome(site, SiteStatus.NO_MODULE if site.module is None else SiteStatus.DEAD)
    found = record.modules.get(site.module)
    if found is None:
        return CaseOutcome(site, SiteStatus.DEAD)
    leaves = leaves_of(site.selector)
    users = users_of_combinations(found)
    # a module the walk's cap left incomplete has the widths of the bodies walked: they stand for the bodies not walked only for
    # a selector that cannot depend on a parameter
    known = not found.limited or all(leaf_key(leaf) in found.parameter_free for leaf in leaves)
    verdicts = []
    for index, combination in sorted(enumerate(found.combinations), key=lambda item: item[1].params):
        for scope in scopes_holding(combination, leaves):
            not_full = case_is_not_full(site, facts_of(combination, scope)) if known else None
            verdicts.append(CaseVerdict(combination.params, scope, tuple(sorted(users.get(index, ()))), not_full))
    return CaseOutcome(site, SiteStatus.JUDGED if verdicts else SiteStatus.DEAD, tuple(verdicts))
