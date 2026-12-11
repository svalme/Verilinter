"""Judges comparison sites against the combinations of their module: Stage 2 for the comparison width rules.

A site is judged once for each combination of its module and each generate scope it was elaborated in. A site no combination
has an entry for is dead code and has no verdicts. Nothing here reads a syntax tree or a scope.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...analysis.comparisons.comparison_judgment import ComparisonJudgment, judge_comparison
from ...analysis.comparisons.comparison_sites import ComparisonWidthSite
from ...analysis.expressions.width_shape_leaves import leaves_of
from ...elaboration.module_combos import ModuleCombosRecord
from .assignment_stage2 import SiteStatus
from .combination_facts import facts_of, leaf_key, scopes_holding, users_of_combinations


class ComparisonRule(StrEnum):
    """The rules that read one comparison judgment."""

    WIDTH_MISMATCH = "COMPARISON_WIDTH_MISMATCH"
    SIGNEDNESS_MISMATCH = "COMPARISON_SIGNEDNESS_MISMATCH"
    ALWAYS_CONSTANT = "COMPARISON_ALWAYS_CONSTANT"

    def reports(self, judgment: ComparisonJudgment) -> bool:
        if self is ComparisonRule.WIDTH_MISMATCH:
            return judgment.width_mismatch
        if self is ComparisonRule.SIGNEDNESS_MISMATCH:
            return judgment.signedness_mismatch
        return judgment.always_constant


@dataclass(frozen=True)
class ComparisonVerdict:
    """The judgment of a comparison site in one combination and scope."""

    params: tuple[tuple[str, str], ...]
    scope: str
    instances: tuple[str, ...]  # the instances that use the combination, sorted
    judgment: ComparisonJudgment


@dataclass(frozen=True)
class ComparisonOutcome:
    site: ComparisonWidthSite
    status: SiteStatus
    verdicts: tuple[ComparisonVerdict, ...] = ()

    def failing(self, rule: ComparisonRule) -> tuple[ComparisonVerdict, ...]:
        """The verdicts in which `rule` reports."""
        return tuple(verdict for verdict in self.verdicts if rule.reports(verdict.judgment))


def comparison_sites_of_payloads(payloads: Iterable[dict]) -> list[ComparisonWidthSite]:
    return [ComparisonWidthSite.from_payload(p) for p in payloads if p["family"] == WidthSiteFamily.COMPARISON]


def judge_comparison_sites(sites: Iterable[ComparisonWidthSite], record: ModuleCombosRecord) -> list[ComparisonOutcome]:
    return [judge_comparison_site(site, record) for site in sites]


def judge_comparison_site(site: ComparisonWidthSite, record: ModuleCombosRecord) -> ComparisonOutcome:
    """The outcome of `site` in every combination and generate scope of its module."""
    if site.module is None:
        return ComparisonOutcome(site, SiteStatus.NO_MODULE)
    found = record.modules.get(site.module)
    if found is None:
        return ComparisonOutcome(site, SiteStatus.DEAD)
    leaves = [leaf for operand in (site.left, site.right) if operand.shape is not None for leaf in leaves_of(operand.shape)]
    users = users_of_combinations(found)
    # a module the walk's cap left incomplete has the widths of the bodies walked: they stand for the bodies not walked only
    # for an expression that cannot depend on a parameter
    width_known = not found.limited or all(leaf_key(leaf) in found.parameter_free for leaf in leaves)
    verdicts = []
    for index, combination in sorted(enumerate(found.combinations), key=lambda item: item[1].params):
        for scope in scopes_holding(combination, leaves):
            judgment = judge_comparison(site, facts_of(combination, scope), width_known)
            verdicts.append(ComparisonVerdict(combination.params, scope, tuple(sorted(users.get(index, ()))), judgment))
    return ComparisonOutcome(site, SiteStatus.JUDGED if verdicts else SiteStatus.DEAD, tuple(verdicts))
