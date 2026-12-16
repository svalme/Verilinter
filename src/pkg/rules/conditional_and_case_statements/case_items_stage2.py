"""Judges case items sites against the combinations of their module: Stage 2 for the duplicate and overlapping item rules.

A site is judged once for each combination of its module and each generate scope the site was elaborated in. A site no
combination has an entry for is dead code and has no verdicts. An item that has no value in an instance is not compared; one whose constant the compiler could not reduce to an integer is also
reported by `CASE_ITEM_VALUE_UNKNOWN`.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...analysis.case_coverage.case_items import CaseItemsSite, RangeItem, ValueItem
from ...analysis.case_coverage.case_items_judgment import CaseItemsJudgment, judge_case_items
from ...analysis.expressions.width_shape_leaves import leaves_of
from ...elaboration.module_combos import ModuleCombosRecord
from ..width_and_signedness.assignment_stage2 import SiteStatus
from ..width_and_signedness.combination_facts import facts_of, leaf_key, scopes_holding, users_of_combinations


@dataclass(frozen=True)
class CaseItemsVerdict:
    params: tuple[tuple[str, str], ...]
    scope: str
    instances: tuple[str, ...]
    judgment: CaseItemsJudgment | None


@dataclass(frozen=True)
class CaseItemsOutcome:
    site: CaseItemsSite
    status: SiteStatus
    verdicts: tuple[CaseItemsVerdict, ...] = ()

    @property
    def duplicates(self) -> tuple[CaseItemsVerdict, ...]:
        """The verdicts in which two items have the same value."""
        return tuple(verdict for verdict in self.verdicts if verdict.judgment is not None and verdict.judgment.duplicate)

    @property
    def not_full(self) -> tuple[CaseItemsVerdict, ...]:
        """The verdicts in which the items leave a value of the selector unmatched."""
        return tuple(verdict for verdict in self.verdicts if verdict.judgment is not None and verdict.judgment.not_full)

    @property
    def unknown_values(self) -> tuple[CaseItemsVerdict, ...]:
        """The verdicts in which an item names a constant the compiler could not reduce to an integer, so it was not compared."""
        return tuple(verdict for verdict in self.verdicts if verdict.judgment is not None and verdict.judgment.unknown_items)

    @property
    def overlaps(self) -> tuple[CaseItemsVerdict, ...]:
        """The verdicts in which two items match a common value."""
        return tuple(verdict for verdict in self.verdicts if verdict.judgment is not None and verdict.judgment.overlapping)


def case_items_sites_of_payloads(payloads: Iterable[dict]) -> list[CaseItemsSite]:
    return [CaseItemsSite.from_payload(payload) for payload in payloads if payload["family"] == WidthSiteFamily.CASE_ITEMS]


def site_leaves(site: CaseItemsSite) -> list:
    """The leaves a site looks up: the text of every item and the parts of every shape."""
    leaves = [] if site.selector is None else leaves_of(site.selector)
    for item in site.items:
        leaves.append(item.text)
        if isinstance(item, ValueItem):
            leaves.extend([*leaves_of(item.shape), *item.names])
        elif isinstance(item, RangeItem):
            leaves.extend(leaves_of(item.low) + leaves_of(item.high))
    return leaves


def judge_case_items_sites(sites: Iterable[CaseItemsSite], record: ModuleCombosRecord) -> list[CaseItemsOutcome]:
    return [judge_case_items_site(site, record) for site in sites]


def judge_case_items_site(site: CaseItemsSite, record: ModuleCombosRecord) -> CaseItemsOutcome:
    if site.module is None:
        return CaseItemsOutcome(site, SiteStatus.NO_MODULE)
    found = record.modules.get(site.module)
    if found is None:
        return CaseItemsOutcome(site, SiteStatus.DEAD)
    leaves = site_leaves(site)
    # a module the walk's cap left incomplete: the constants of the bodies walked stand for the others only when no item can
    # depend on a parameter
    known = not found.limited or all(leaf_key(leaf) in found.parameter_free for leaf in leaves)
    users = users_of_combinations(found)
    verdicts = []
    for index, combination in sorted(enumerate(found.combinations), key=lambda item: item[1].params):
        for scope in scopes_holding(combination, leaves):
            judgment = judge_case_items(site, facts_of(combination, scope)) if known else None
            verdicts.append(CaseItemsVerdict(combination.params, scope, tuple(sorted(users.get(index, ()))), judgment))
    return CaseItemsOutcome(site, SiteStatus.JUDGED if verdicts else SiteStatus.DEAD, tuple(verdicts))
