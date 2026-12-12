"""Judges the width of indexed part selects against the combinations of their module: Stage 2 for the part select width rule.

A width fails in a combination when the compiler rejected it there (zero or less, not constant, not an integer). A select
the compiler never elaborated in any combination (dead code, an uninstantiated branch) has no verdicts.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...analysis.indexing.part_select_width_sites import PartSelectWidthSite
from ...elaboration.module_combos import Combination, ModuleCombosRecord
from ..width_and_signedness.assignment_stage2 import SiteStatus
from ..width_and_signedness.combination_facts import users_of_combinations


@dataclass(frozen=True)
class PartSelectWidthVerdict:
    """The verdict of a site in one combination. `rejected` says the compiler rejected the width there."""

    params: tuple[tuple[str, str], ...]
    scope: str
    instances: tuple[str, ...]
    rejected: bool


@dataclass(frozen=True)
class PartSelectWidthOutcome:
    site: PartSelectWidthSite
    status: SiteStatus
    verdicts: tuple[PartSelectWidthVerdict, ...] = ()

    @property
    def failing(self) -> tuple[PartSelectWidthVerdict, ...]:
        return tuple(verdict for verdict in self.verdicts if verdict.rejected)


def part_select_width_sites_of_payloads(payloads: Iterable[dict]) -> list[PartSelectWidthSite]:
    return [PartSelectWidthSite.from_payload(payload) for payload in payloads if payload["family"] == WidthSiteFamily.PART_SELECT_WIDTH]


def judge_part_select_width_sites(sites: Iterable[PartSelectWidthSite], record: ModuleCombosRecord) -> list[PartSelectWidthOutcome]:
    return [judge_part_select_width_site(site, record) for site in sites]


def judge_part_select_width_site(site: PartSelectWidthSite, record: ModuleCombosRecord) -> PartSelectWidthOutcome:
    if site.module is None:
        return PartSelectWidthOutcome(site, SiteStatus.NO_MODULE)
    found = record.modules.get(site.module)
    if found is None or found.limited:
        # a module the walk capped has bodies the record never read, so the rejections of its instances are not all known
        return PartSelectWidthOutcome(site, SiteStatus.DEAD)
    users = users_of_combinations(found)
    verdicts = [
        PartSelectWidthVerdict(combination.params, "", tuple(sorted(users.get(index, ()))), _rejected_in(combination, site))
        for index, combination in sorted(enumerate(found.combinations), key=lambda item: item[1].params)
    ]
    return PartSelectWidthOutcome(site, SiteStatus.JUDGED if verdicts else SiteStatus.DEAD, tuple(verdicts))


def _rejected_in(combination: Combination, site: PartSelectWidthSite) -> bool:
    start, end = site.width.span
    return any(
        key.path == site.width.path and key.call_site == site.width.call_site and start <= key.start <= end
        for key in combination.rejected_widths
    )
