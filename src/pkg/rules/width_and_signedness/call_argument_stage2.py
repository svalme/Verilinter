"""Call argument sites as Stage 2 reads them: read back from the plain data the workers return, and judged in every combination.

An argument is judged once for each combination of its module and each generate scope the call was elaborated in. The formal it
is passed to is the one the compiler bound in that combination (`Combination.arguments`), so a formal whose width depends on a
parameter has the width of each instance.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...analysis.call_arguments.call_argument_judgment import CallArgumentJudgment, FormalFacts, judge_call_argument
from ...analysis.call_arguments.call_argument_sites import CallArgumentSite
from ...elaboration.combos.model import ArgumentBinding, ModuleCombosRecord
from ..stage2.combination_facts import facts_of, leaf_key, users_of_combinations


def call_argument_sites_of_payloads(payloads: Iterable[dict]) -> list[CallArgumentSite]:
    return [CallArgumentSite.from_payload(payload) for payload in payloads if payload["family"] == WidthSiteFamily.CALL_ARGUMENT]


class SiteStatus(StrEnum):
    NO_MODULE = "no_module"  # the site is not in a module, so there is no combination to judge it in
    DEAD = "dead"  # the module, or the scope the site is in, is elaborated by no instance
    JUDGED = "judged"  # at least one combination and scope elaborates the call


@dataclass(frozen=True)
class CallArgumentVerdict:
    """The verdict of one argument in one combination and scope. `judgment` is None when nothing can be judged there."""

    params: tuple[tuple[str, str], ...]
    scope: str
    instances: tuple[str, ...]  # the instances that use the combination, sorted
    judgment: CallArgumentJudgment | None


class CallArgumentRule(StrEnum):
    """The rules that read one call argument judgment."""

    WIDTH_MISMATCH = "CALL_ARGUMENT_WIDTH_MISMATCH"
    TRUNCATION = "CALL_ARGUMENT_TRUNCATION"
    SIGNEDNESS_MISMATCH = "CALL_ARGUMENT_SIGNEDNESS_MISMATCH"
    ARITHMETIC_TRUNCATION = "CALL_ARGUMENT_ARITHMETIC_TRUNCATION"

    def reports(self, judgment: CallArgumentJudgment) -> bool:
        if self is CallArgumentRule.WIDTH_MISMATCH:
            return judgment.width is not None
        if self is CallArgumentRule.TRUNCATION:
            return judgment.truncates
        if self is CallArgumentRule.ARITHMETIC_TRUNCATION:
            return judgment.capacity is not None
        return judgment.signedness is not None


@dataclass(frozen=True)
class CallArgumentOutcome:
    site: CallArgumentSite
    status: SiteStatus
    verdicts: tuple[CallArgumentVerdict, ...] = ()

    def failing(self, rule: CallArgumentRule) -> tuple[CallArgumentVerdict, ...]:
        """The verdicts in which `rule` reports."""
        return tuple(verdict for verdict in self.verdicts if verdict.judgment is not None and rule.reports(verdict.judgment))


def judge_call_argument_site(site: CallArgumentSite, record: ModuleCombosRecord) -> CallArgumentOutcome:
    """The outcome of `site` in every combination and generate scope of its module."""
    if site.module is None:
        return CallArgumentOutcome(site, SiteStatus.NO_MODULE)
    found = record.modules.get(site.module)
    if found is None:
        return CallArgumentOutcome(site, SiteStatus.DEAD)
    users = users_of_combinations(found)
    key = leaf_key(site.argument)
    verdicts = []
    for index, combination in sorted(enumerate(found.combinations), key=lambda item: item[1].params):
        for scope in sorted(combination.arguments):
            actuals = combination.arguments[scope]
            if key not in actuals:
                continue
            binding = actuals[key]
            # a module the walk's cap left incomplete has the widths of the bodies walked, and a formal's width can depend on a
            # parameter the cap left unresolved: nothing is judged there, and the analysis limits report names the module
            judgment = None if binding is None or found.limited else judge_call_argument(site, _formal_facts(binding), facts_of(combination, scope))
            verdicts.append(CallArgumentVerdict(combination.params, scope, tuple(sorted(users.get(index, ()))), judgment))
    return CallArgumentOutcome(site, SiteStatus.JUDGED if verdicts else SiteStatus.DEAD, tuple(verdicts))


def judge_call_argument_sites(sites: Iterable[CallArgumentSite], record: ModuleCombosRecord) -> list[CallArgumentOutcome]:
    return [judge_call_argument_site(site, record) for site in sites]


def _formal_facts(binding: ArgumentBinding) -> FormalFacts:
    return FormalFacts(binding.direction, binding.width, binding.signed, binding.is_integral)
