"""Judges assignment width sites against the combinations of their module: Stage 2 for the assignment width rules.

A site is judged once for each combination of its module and each generate scope the site was elaborated in. The outcome of
a site says, for each instance, whether the assignment is fine, loses bits, changes signedness, or could not be judged
because a leaf has no width there. A site no combination has an entry for is dead code (its branch or module is
elaborated by no instance) and has no verdicts. Nothing here reads a syntax tree or a scope, and nothing falls back on a
declared default.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from enum import StrEnum

from ...analysis.assignments.width_judgment import AssignmentJudgment, judge_assignment
from ...analysis.assignments.width_sites import AssignmentWidthSite, WidthSiteFamily
from ...analysis.expressions.width_shape_leaves import condition_leaves_of, leaves_of
from ...elaboration.module_combos import ModuleCombinations, ModuleCombosRecord
from .combination_facts import facts_of, leaf_key, scopes_holding, users_of_combinations


class SiteStatus(StrEnum):
    NO_MODULE = "no_module"  # the site is not in a module, so there is no combination to judge it in
    DEAD = "dead"  # the module, or the scope the site is in, is elaborated by no instance
    JUDGED = "judged"  # at least one combination and scope has the site's leaves
    UNPLACED = "unplaced"  # the site has no leaf, so no generate scope can be tied to it: whether an instance elaborates it is not known


@dataclass(frozen=True)
class InstanceVerdict:
    """The verdict of a site in one combination and scope. `judgment` is None when a leaf has no width there."""

    params: tuple[tuple[str, str], ...]
    scope: str
    instances: tuple[str, ...]  # the instances that use the combination, sorted
    judgment: AssignmentJudgment | None


@dataclass(frozen=True)
class SiteOutcome:
    site: AssignmentWidthSite
    status: SiteStatus
    verdicts: tuple[InstanceVerdict, ...] = ()

    def failing(self, rule: "AssignmentRule") -> tuple[InstanceVerdict, ...]:
        """The verdicts in which `rule` reports."""
        return tuple(verdict for verdict in self.verdicts if verdict.judgment is not None and rule.reports(verdict.judgment))

    @property
    def unresolved(self) -> tuple[InstanceVerdict, ...]:
        """The verdicts that could not be made because a leaf of the site has no width in that combination and scope."""
        return tuple(verdict for verdict in self.verdicts if verdict.judgment is None)


class AssignmentRule(StrEnum):
    """The rules that read one judgment."""

    WIDTH_MISMATCH = "ASSIGNMENT_WIDTH_MISMATCH"
    SIGNEDNESS_MISMATCH = "ASSIGNMENT_SIGNEDNESS_MISMATCH"
    TRUNCATION = "ASSIGNMENT_TRUNCATION"
    ARITHMETIC_TRUNCATION = "ARITHMETIC_RESULT_TRUNCATION"

    def reports(self, judgment: AssignmentJudgment) -> bool:
        if self is AssignmentRule.WIDTH_MISMATCH:
            return judgment.width is not None
        if self is AssignmentRule.TRUNCATION:
            return judgment.truncates
        if self is AssignmentRule.ARITHMETIC_TRUNCATION:
            return judgment.capacity is not None
        return judgment.signedness is not None


def judge_site(site: AssignmentWidthSite, record: ModuleCombosRecord) -> SiteOutcome:
    """The outcome of `site` in every combination and generate scope of its module."""
    if site.module is None:
        return SiteOutcome(site, SiteStatus.NO_MODULE)
    found = record.modules.get(site.module)
    if found is None:
        return SiteOutcome(site, SiteStatus.DEAD)
    leaves = leaves_of(site.lhs) + leaves_of(site.rhs) + leaves_of(site.capacity_rhs)
    # the conditions the judgment reads to tell which arm an instance takes: they are placed and checked like any other leaf
    leaves += [guard.condition for guard in site.guards]
    leaves += condition_leaves_of(site.rhs) + condition_leaves_of(site.capacity_rhs)
    verdicts = _verdicts(site, found, leaves)
    return SiteOutcome(site, SiteStatus.JUDGED if verdicts else SiteStatus.DEAD, tuple(verdicts))


def sites_of_payloads(payloads: Iterable[dict]) -> list[AssignmentWidthSite]:
    """The assignment sites the workers collected, from their stored form. Sites of another family are not read here."""
    return [AssignmentWidthSite.from_payload(payload) for payload in payloads if payload["family"] == WidthSiteFamily.ASSIGNMENT]


def judge_sites(sites: Iterable[AssignmentWidthSite], record: ModuleCombosRecord) -> list[SiteOutcome]:
    return [judge_site(site, record) for site in sites]


def _verdicts(site: AssignmentWidthSite, found: ModuleCombinations, leaves: list) -> list[InstanceVerdict]:
    users = users_of_combinations(found)
    # a module the walk's cap left incomplete has the widths of the bodies walked: they stand for the bodies not walked only
    # for an expression that cannot depend on a parameter. The sign is the language's whatever the parameters are.
    width_known = not found.limited or all(leaf_key(leaf) in found.parameter_free for leaf in leaves)
    verdicts = []
    for index, combination in sorted(enumerate(found.combinations), key=lambda item: item[1].params):
        for scope in scopes_holding(combination, leaves):
            judgment = judge_assignment(site, facts_of(combination, scope))
            if judgment is not None and not width_known:
                judgment = replace(judgment, width=None, capacity=None)
            verdicts.append(InstanceVerdict(combination.params, scope, tuple(sorted(users.get(index, ()))), judgment))
    return verdicts
