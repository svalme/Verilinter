"""Judges shift sites against the combinations of their module: Stage 2 for the shift amount rule.

A site is judged once for each combination of its module and each generate scope the site was elaborated in. A site no
combination has an entry for is dead code and has no verdicts. Nothing here reads a syntax tree or a scope, and nothing falls
back on a declared default.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from ...analysis.expressions.width_shape_leaves import leaves_of
from ...analysis.shifts.shift_judgment import ShiftJudgment, judge_shift
from ...analysis.shifts.shift_sites import ShiftWidthSite
from ...analysis.assignments.width_sites import WidthSiteFamily
from ...elaboration.module_combos import ModuleCombinations, ModuleCombosRecord
from .assignment_stage2 import SiteStatus
from .combination_facts import facts_of, leaf_key, scopes_holding, users_of_combinations


@dataclass(frozen=True)
class ShiftVerdict:
    """The verdict of a shift site in one combination and scope. `judgment` is None when the instance gives the shifted
    operand no plain width or the amount no constant value."""

    params: tuple[tuple[str, str], ...]
    scope: str
    instances: tuple[str, ...]  # the instances that use the combination, sorted
    judgment: ShiftJudgment | None


@dataclass(frozen=True)
class ShiftOutcome:
    site: ShiftWidthSite
    status: SiteStatus
    verdicts: tuple[ShiftVerdict, ...] = ()

    @property
    def failing(self) -> tuple[ShiftVerdict, ...]:
        """The verdicts in which the amount is outside the width of the shifted operand."""
        return tuple(verdict for verdict in self.verdicts if verdict.judgment is not None and verdict.judgment.out_of_range)


def shift_sites_of_payloads(payloads: Iterable[dict]) -> list[ShiftWidthSite]:
    """The shift sites the workers collected, from their stored form. Sites of another family are not read here."""
    return [ShiftWidthSite.from_payload(payload) for payload in payloads if payload["family"] == WidthSiteFamily.SHIFT]


def judge_shift_sites(sites: Iterable[ShiftWidthSite], record: ModuleCombosRecord) -> list[ShiftOutcome]:
    return [judge_shift_site(site, record) for site in sites]


def judge_shift_site(site: ShiftWidthSite, record: ModuleCombosRecord) -> ShiftOutcome:
    """The outcome of `site` in every combination and generate scope of its module."""
    if site.module is None:
        return ShiftOutcome(site, SiteStatus.NO_MODULE)
    found = record.modules.get(site.module)
    if found is None:
        return ShiftOutcome(site, SiteStatus.DEAD)
    leaves = leaves_of(site.operand) + leaves_of(site.amount)
    if not leaves:
        return ShiftOutcome(site, SiteStatus.UNPLACED)
    verdicts = _verdicts(site, found, leaves)
    return ShiftOutcome(site, SiteStatus.JUDGED if verdicts else SiteStatus.DEAD, tuple(verdicts))


def _verdicts(site: ShiftWidthSite, found: ModuleCombinations, leaves: list) -> list[ShiftVerdict]:
    users = users_of_combinations(found)
    # a module the walk's cap left incomplete has the widths and constants of the bodies walked: they stand for the bodies not
    # walked only for an expression that cannot depend on a parameter
    known = not found.limited or all(leaf_key(leaf) in found.parameter_free for leaf in leaves)
    verdicts = []
    for index, combination in sorted(enumerate(found.combinations), key=lambda item: item[1].params):
        for scope in scopes_holding(combination, leaves):
            judgment = judge_shift(site, facts_of(combination, scope)) if known else None
            verdicts.append(ShiftVerdict(combination.params, scope, tuple(sorted(users.get(index, ()))), judgment))
    return verdicts
