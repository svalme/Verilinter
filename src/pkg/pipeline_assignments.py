"""Stage 2 of the assignment width rules, run for one file set: the verdict of every assignment site in every instance."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .analysis_store import AnalysisStore, FileHashCache
from .combos_cache import combos_for_set
from .elaboration.elaborated_widths import ElaboratedWidths
from .elaboration.width_walker import build_from_trees, parse_texts
from .rules.width_and_signedness.assignment_stage2 import SiteOutcome, judge_sites, sites_of_payloads
from .rules.width_and_signedness.combination_facts import wanted_of
from .rules.width_and_signedness.comparison_stage2 import (
    ComparisonOutcome,
    comparison_sites_of_payloads,
    judge_comparison_sites,
)
from .rules.width_and_signedness.port_connection_stage2 import PortSiteOutcome, judge_port_sites, port_connection_sites_of_payloads
from .rules.arrays_and_indexing.index_stage2 import IndexOutcome, index_sites_of_payloads, judge_index_sites
from .rules.conditional_and_case_statements.case_items_stage2 import CaseItemsOutcome, case_items_sites_of_payloads, judge_case_items_sites
from .rules.operators_and_expressions.div_mod_stage2 import DivModOutcome, div_mod_sites_of_payloads, judge_div_mod_sites
from .rules.arrays_and_indexing.part_select_width_stage2 import PartSelectWidthOutcome, judge_part_select_width_sites, part_select_width_sites_of_payloads
from .rules.arrays_and_indexing.select_stage2 import SelectOutcome, judge_select_sites, select_sites_of_payloads
from .rules.width_and_signedness.shift_stage2 import ShiftOutcome, judge_shift_sites, shift_sites_of_payloads
from .source_keys.keys import normal_path
from .workers import WorkerResult


@dataclass(frozen=True)
class AssignmentJudgments:
    """The outcomes of the width sites of a file set (the assignments, the shifts, the case items and the comparisons), and the user's spelling of each file
    path (a site names its file by the normalized path)."""

    outcomes: list[SiteOutcome]
    paths: dict[str, str]
    widths: ElaboratedWidths | None = None  # the port connections of the compilation that made the combinations
    shift_outcomes: list[ShiftOutcome] = field(default_factory=list)
    comparison_outcomes: list[ComparisonOutcome] = field(default_factory=list)
    index_outcomes: list[IndexOutcome] = field(default_factory=list)
    select_outcomes: list[SelectOutcome] = field(default_factory=list)
    part_width_outcomes: list[PartSelectWidthOutcome] = field(default_factory=list)
    div_mod_outcomes: list[DivModOutcome] = field(default_factory=list)
    case_items_outcomes: list[CaseItemsOutcome] = field(default_factory=list)
    port_connection_outcomes: list[PortSiteOutcome] = field(default_factory=list)
    # the modules the walk capped, as (name, path, line, column): the `ELABORATION_LIMIT` warnings are written from them
    limited_modules: frozenset = frozenset()

    def file_of(self, site_path: str) -> str:
        return self.paths.get(site_path, site_path)


@dataclass(frozen=True)
class _FamilySites:
    """The sites of every family the workers collected."""

    assignments: list
    shifts: list
    comparisons: list
    indexes: list
    selects: list
    part_widths: list
    div_mods: list
    case_items: list
    port_connections: list

    @classmethod
    def of(cls, results: list[WorkerResult]) -> "_FamilySites":
        payloads = [payload for result in results for payload in result.width_sites]
        return cls(
            sites_of_payloads(payloads),
            shift_sites_of_payloads(payloads),
            comparison_sites_of_payloads(payloads),
            index_sites_of_payloads(payloads),
            select_sites_of_payloads(payloads),
            part_select_width_sites_of_payloads(payloads),
            div_mod_sites_of_payloads(payloads),
            case_items_sites_of_payloads(payloads),
            port_connection_sites_of_payloads(payloads),
        )

    @property
    def empty(self) -> bool:
        return not (self.assignments or self.shifts or self.comparisons or self.indexes or self.selects or self.part_widths or self.div_mods or self.case_items or self.port_connections)

    def wanted(self):
        return wanted_of(self.assignments, self.shifts, self.comparisons, self.indexes, self.selects, self.part_widths, self.div_mods, self.case_items, self.port_connections)

    def judge(self, record, spelled: dict[str, str], widths: ElaboratedWidths | None) -> "AssignmentJudgments":
        return AssignmentJudgments(
            judge_sites(self.assignments, record),
            spelled,
            widths,
            judge_shift_sites(self.shifts, record),
            judge_comparison_sites(self.comparisons, record),
            judge_index_sites(self.indexes, record),
            judge_select_sites(self.selects, record),
            judge_part_select_width_sites(self.part_widths, record),
            judge_div_mod_sites(self.div_mods, record),
            judge_case_items_sites(self.case_items, record),
            judge_port_sites(self.port_connections, record),
            frozenset(record.limited_modules),
        )


def judge_text_assignments(sources: dict[str, str], results: list[WorkerResult]) -> AssignmentJudgments:
    """The same judgment for in-memory sources (name -> text), as the tests that run a snippet through the walk need."""
    spelled = {normal_path(name): name for name in sources}
    found = _FamilySites.of(results)
    if found.empty:
        return AssignmentJudgments([], spelled)
    bag, trees = parse_texts(sources)
    combos = build_from_trees(trees, bag, with_combos=True, wanted=found.wanted()).combos
    return found.judge(combos, spelled, None)


def judge_assignments(
    store: AnalysisStore | None,
    paths: list[Path],
    results: list[WorkerResult],
    hash_cache: FileHashCache,
    include_dirs: list[str] | None,
    defines: list[str] | None,
    use_cache: bool,
) -> AssignmentJudgments:
    """Judge the sites the workers collected against the combinations of the whole set."""
    spelled = {normal_path(path): str(path) for path in paths}
    found = _FamilySites.of(results)
    if found.empty:
        return AssignmentJudgments([], spelled)
    hashes = {str(path): hash_cache.sha256(path) for path in paths}
    headers = [dependency for result in results for dependency in result.header_dependencies]
    combos = combos_for_set(store, paths, hashes, headers, include_dirs, defines, found.wanted(), use_cache)
    return found.judge(combos.record, spelled, combos.widths)
