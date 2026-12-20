"""Stage 2 of the width and case rules, run for one file set: the verdict of every collected site in every instance.

The site families are assignments, comparisons, shifts, indexes, selects, part widths, divisions and modulos, case items,
port connections and call arguments."""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import chain
from pathlib import Path

from ..analysis_store import AnalysisStore, FileHashCache
from ..combos.cache import combos_for_set
from ..elaboration.limits.not_elaborated_modules import (
    NotElaborated,
    declared_places,
    not_elaborated_modules,
    unbuilt_modules,
    unelaborated_modules,
)
from ..elaboration.limits.skipped_places import (
    PlaceOutsideModule,
    SkippedPlace,
    places_outside_modules,
    skipped_places,
    spelled_outside_places,
    spelled_places,
)
from ..elaboration.width_walker import build_from_trees, parse_texts
from ..rules.width_and_signedness.assignment_stage2 import SiteOutcome, judge_sites, sites_of_payloads
from ..rules.stage2.combination_facts import wanted_of
from ..rules.width_and_signedness.comparison_stage2 import (
    ComparisonOutcome,
    comparison_sites_of_payloads,
    judge_comparison_sites,
)
from ..rules.width_and_signedness.call_argument_stage2 import CallArgumentOutcome, call_argument_sites_of_payloads, judge_call_argument_sites
from ..rules.width_and_signedness.port_connection_stage2 import PortSiteOutcome, judge_port_sites, port_connection_sites_of_payloads
from ..rules.arrays_and_indexing.index_stage2 import IndexOutcome, index_sites_of_payloads, judge_index_sites
from ..rules.conditional_and_case_statements.case_items_stage2 import CaseItemsOutcome, case_items_sites_of_payloads, judge_case_items_sites
from ..rules.operators_and_expressions.div_mod_stage2 import DivModOutcome, div_mod_sites_of_payloads, judge_div_mod_sites
from ..rules.arrays_and_indexing.part_select_width_stage2 import PartSelectWidthOutcome, judge_part_select_width_sites, part_select_width_sites_of_payloads
from ..rules.arrays_and_indexing.select_stage2 import SelectOutcome, judge_select_sites, select_sites_of_payloads
from ..rules.width_and_signedness.shift_stage2 import ShiftOutcome, judge_shift_sites, shift_sites_of_payloads
from ..source_keys.keys import normal_path
from ..vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason
from .workers import WorkerResult


@dataclass(frozen=True)
class AssignmentJudgments:
    """The outcomes of the Stage 2 sites of a file set (one field for each site family), and the user's spelling of each file
    path (a site names its file by the normalized path)."""

    outcomes: list[SiteOutcome]
    paths: dict[str, str]
    shift_outcomes: list[ShiftOutcome] = field(default_factory=list)
    comparison_outcomes: list[ComparisonOutcome] = field(default_factory=list)
    index_outcomes: list[IndexOutcome] = field(default_factory=list)
    select_outcomes: list[SelectOutcome] = field(default_factory=list)
    part_width_outcomes: list[PartSelectWidthOutcome] = field(default_factory=list)
    div_mod_outcomes: list[DivModOutcome] = field(default_factory=list)
    case_items_outcomes: list[CaseItemsOutcome] = field(default_factory=list)
    port_connection_outcomes: list[PortSiteOutcome] = field(default_factory=list)
    call_argument_outcomes: list[CallArgumentOutcome] = field(default_factory=list)
    # the modules the walk capped, as (name, path, line, column): the analysis limits report is written from them
    limited_modules: frozenset = frozenset()
    # the modules that hold a site and have no elaborated instance, as (name, path, line, column): the analysis limits report lists them
    unelaborated_modules: frozenset[NotElaborated] = frozenset()
    # the places of the sites in an elaborated module that no instance holds (a generate branch the parameters switch off), as (module, path, line)
    skipped_places: frozenset[SkippedPlace] = frozenset()
    # the places of the sites outside every module (a package, an interface, a class), as (path, line)
    outside_places: frozenset[PlaceOutsideModule] = frozenset()

    def file_of(self, site_path: str) -> str:
        return self.paths.get(site_path, site_path)

    def skipped_places_spelled(self) -> tuple[SkippedPlace, ...]:
        """The skipped places with each file spelled as the user gave it, in a fixed order."""
        return spelled_places(self.skipped_places, self.file_of)

    def outside_places_spelled(self) -> tuple[PlaceOutsideModule, ...]:
        """The places outside every module with each file spelled as the user gave it, in a fixed order."""
        return spelled_outside_places(self.outside_places, self.file_of)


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
    call_arguments: list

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
            call_argument_sites_of_payloads(payloads),
        )

    @property
    def empty(self) -> bool:
        return not (self.assignments or self.shifts or self.comparisons or self.indexes or self.selects or self.part_widths or self.div_mods or self.case_items or self.port_connections or self.call_arguments)

    def wanted(self):
        return wanted_of(self.assignments, self.shifts, self.comparisons, self.indexes, self.selects, self.part_widths, self.div_mods, self.case_items, self.port_connections, self.call_arguments)

    def site_modules(self) -> list:
        """The module each site is in."""
        families = (self.assignments, self.shifts, self.comparisons, self.indexes, self.selects, self.part_widths, self.div_mods, self.case_items, self.port_connections, self.call_arguments)
        return [site.module for family in families for site in family]

    def judge(self, record, spelled: dict[str, str], results: list[WorkerResult]) -> "AssignmentJudgments":
        site_modules = self.site_modules()
        missing = unelaborated_modules(site_modules, record)
        unbuilt = unbuilt_modules(site_modules, record)
        assignments = judge_sites(self.assignments, record)
        shifts = judge_shift_sites(self.shifts, record)
        comparisons = judge_comparison_sites(self.comparisons, record)
        indexes = judge_index_sites(self.indexes, record)
        selects = judge_select_sites(self.selects, record)
        part_widths = judge_part_select_width_sites(self.part_widths, record)
        div_mods = judge_div_mod_sites(self.div_mods, record)
        case_items = judge_case_items_sites(self.case_items, record)
        port_connections = judge_port_sites(self.port_connections, record)
        call_arguments = judge_call_argument_sites(self.call_arguments, record)
        places = declared_places(module for result in results for module in result.modules) if missing or unbuilt else {}
        outcomes = list(chain(assignments, shifts, comparisons, indexes, selects, part_widths, div_mods, case_items, port_connections, call_arguments))
        return AssignmentJudgments(
            assignments,
            spelled,
            shifts,
            comparisons,
            indexes,
            selects,
            part_widths,
            div_mods,
            case_items,
            port_connections,
            call_arguments,
            frozenset(record.limited_modules),
            not_elaborated_modules(missing, places, ConstantUnknownReason.NO_ELABORATED_INSTANCE)
            | not_elaborated_modules(unbuilt, places, ConstantUnknownReason.NO_INSTANCE),
            skipped_places(outcomes, record),
            places_outside_modules(outcomes),
        )


def judge_text_assignments(sources: dict[str, str], results: list[WorkerResult]) -> AssignmentJudgments:
    """The same judgment for in-memory sources (name -> text), as the tests that run a snippet through the walk need."""
    spelled = {normal_path(name): name for name in sources}
    found = _FamilySites.of(results)
    if found.empty:
        return AssignmentJudgments([], spelled)
    bag, trees = parse_texts(sources)
    combos = build_from_trees(trees, bag, with_combos=True, wanted=found.wanted()).combos
    return found.judge(combos, spelled, results)


def judge_assignments(
    store: AnalysisStore | None,
    paths: list[Path],
    results: list[WorkerResult],
    hash_cache: FileHashCache,
    include_dirs: list[str] | None,
    defines: list[str] | None,
    use_cache: bool,
    walk_without_sites: bool = False,
) -> AssignmentJudgments:
    """Judge the sites the workers collected against the combinations of the whole set. With `walk_without_sites` the set is
    walked even when no site was collected, for the elaboration limit it reports."""
    spelled = {normal_path(path): str(path) for path in paths}
    found = _FamilySites.of(results)
    if found.empty and not walk_without_sites:
        return AssignmentJudgments([], spelled)
    hashes = {str(path): hash_cache.sha256(path) for path in paths}
    headers = [dependency for result in results for dependency in result.header_dependencies]
    combos = combos_for_set(store, paths, hashes, headers, include_dirs, defines, found.wanted(), use_cache)
    return found.judge(combos.record, spelled, results)
