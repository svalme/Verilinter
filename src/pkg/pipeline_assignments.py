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
from .rules.conditional_and_case_statements.case_stage2 import CaseOutcome, case_sites_of_payloads, judge_case_sites
from .rules.width_and_signedness.shift_stage2 import ShiftOutcome, judge_shift_sites, shift_sites_of_payloads
from .source_keys.keys import normal_path
from .workers import WorkerResult


@dataclass(frozen=True)
class AssignmentJudgments:
    """The outcomes of the width sites of a file set (the assignments, the shifts and the cases), and the user's spelling of each file
    path (a site names its file by the normalized path)."""

    outcomes: list[SiteOutcome]
    paths: dict[str, str]
    widths: ElaboratedWidths | None = None  # the port connections of the compilation that made the combinations
    shift_outcomes: list[ShiftOutcome] = field(default_factory=list)
    case_outcomes: list[CaseOutcome] = field(default_factory=list)

    def file_of(self, site_path: str) -> str:
        return self.paths.get(site_path, site_path)


def judge_text_assignments(sources: dict[str, str], results: list[WorkerResult]) -> AssignmentJudgments:
    """The same judgment for in-memory sources (name -> text), as the tests that run a snippet through the walk need."""
    spelled = {normal_path(name): name for name in sources}
    payloads = [payload for result in results for payload in result.width_sites]
    sites, shifts, cases = sites_of_payloads(payloads), shift_sites_of_payloads(payloads), case_sites_of_payloads(payloads)
    if not sites and not shifts and not cases:
        return AssignmentJudgments([], spelled)
    bag, trees = parse_texts(sources)
    combos = build_from_trees(trees, bag, with_combos=True, wanted=wanted_of(sites, shifts, cases)).combos
    return AssignmentJudgments(
        judge_sites(sites, combos), spelled, None, judge_shift_sites(shifts, combos), judge_case_sites(cases, combos)
    )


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
    payloads = [payload for result in results for payload in result.width_sites]
    sites, shifts, cases = sites_of_payloads(payloads), shift_sites_of_payloads(payloads), case_sites_of_payloads(payloads)
    if not sites and not shifts and not cases:
        return AssignmentJudgments([], spelled)
    hashes = {str(path): hash_cache.sha256(path) for path in paths}
    headers = [dependency for result in results for dependency in result.header_dependencies]
    combos = combos_for_set(store, paths, hashes, headers, include_dirs, defines, wanted_of(sites, shifts, cases), use_cache)
    return AssignmentJudgments(
        judge_sites(sites, combos.record), spelled, combos.widths, judge_shift_sites(shifts, combos.record),
        judge_case_sites(cases, combos.record),
    )
