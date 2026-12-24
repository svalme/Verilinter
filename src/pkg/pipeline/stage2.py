"""Stage 2 of the width and case rules, run for one file set: the verdict of every collected site in every instance.

The site families are assignments, comparisons, shifts, indexes, selects, part widths, divisions and modulos, case items,
port connections and call arguments."""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import chain
from pathlib import Path

from ..analysis.assignments.width_sites import WidthSiteFamily
from ..analysis_store import AnalysisStore, FileHashCache
from ..combos.cache import CombosResult, combos_for_set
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
from ..elaboration.combos.slices import Wanted
from ..rules.stage2.combination_facts import wanted_of
from ..source_keys.keys import normal_path
from ..vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason
from .site_families import SITE_FAMILIES
from .workers import WorkerResult


@dataclass(frozen=True)
class Stage2Judgments:
    """The outcomes of the Stage 2 sites of a file set, one list for each site family, and two spellings of each file path (a
    site names its file by the normalized path): `paths` is the user's, for the analysis limits report, and `finding_files`
    is the parser's, which every other finding of the file carries."""

    paths: dict[str, str]
    outcomes: dict[WidthSiteFamily, list] = field(default_factory=dict)
    # the modules the walk capped, as (name, path, line, column): the analysis limits report is written from them
    limited_modules: frozenset = frozenset()
    # the modules that hold a site and have no elaborated instance, as (name, path, line, column): the analysis limits report lists them
    unelaborated_modules: frozenset[NotElaborated] = frozenset()
    # the places of the sites in an elaborated module that no instance holds (a generate branch the parameters switch off), as (module, path, line)
    skipped_places: frozenset[SkippedPlace] = frozenset()
    # the places of the sites outside every module (a package, an interface, a class), as (path, line)
    outside_places: frozenset[PlaceOutsideModule] = frozenset()
    # the file as the parser spells it, by normalized path; a file with no entry is spelled as the user gave it
    finding_files: dict[str, str] = field(default_factory=dict)

    def outcomes_of(self, family: WidthSiteFamily) -> list:
        """The outcomes of one family, none when no site of it was collected."""
        return self.outcomes.get(family, [])

    def file_of(self, site_path: str) -> str:
        return self.paths.get(site_path, site_path)

    def finding_file_of(self, site_path: str) -> str:
        """The file spelled as the other findings of it are, for a finding of Stage 2."""
        return self.finding_files.get(site_path) or self.file_of(site_path)

    def skipped_places_spelled(self) -> tuple[SkippedPlace, ...]:
        """The skipped places with each file spelled as the user gave it, in a fixed order."""
        return spelled_places(self.skipped_places, self.file_of)

    def outside_places_spelled(self) -> tuple[PlaceOutsideModule, ...]:
        """The places outside every module with each file spelled as the user gave it, in a fixed order."""
        return spelled_outside_places(self.outside_places, self.file_of)


@dataclass(frozen=True)
class _FamilySites:
    """The sites of every family the workers collected."""

    sites: dict[WidthSiteFamily, list]

    @classmethod
    def of(cls, results: list[WorkerResult]) -> "_FamilySites":
        payloads = [payload for result in results for payload in result.width_sites]
        return cls({spec.family: spec.from_payloads(payloads) for spec in SITE_FAMILIES})

    @property
    def empty(self) -> bool:
        return not any(self.sites.values())

    def wanted(self):
        return wanted_of(*self.sites.values())

    def site_modules(self) -> list:
        """The module each site is in."""
        return [site.module for family in self.sites.values() for site in family]

    def judge(
        self, record, spelled: dict[str, str], results: list[WorkerResult], finding_files: dict[str, str] | None = None
    ) -> "Stage2Judgments":
        site_modules = self.site_modules()
        missing = unelaborated_modules(site_modules, record)
        unbuilt = unbuilt_modules(site_modules, record)
        outcomes = {spec.family: spec.judge_family(self.sites[spec.family], record) for spec in SITE_FAMILIES}
        places = declared_places(module for result in results for module in result.modules) if missing or unbuilt else {}
        every_outcome = list(chain.from_iterable(outcomes.values()))
        return Stage2Judgments(
            spelled,
            outcomes,
            frozenset(record.limited_modules),
            not_elaborated_modules(missing, places, ConstantUnknownReason.NO_ELABORATED_INSTANCE)
            | not_elaborated_modules(unbuilt, places, ConstantUnknownReason.NO_INSTANCE),
            skipped_places(every_outcome, record),
            places_outside_modules(every_outcome),
            finding_files or {},
        )


def wanted_by_sites(results: list[WorkerResult]) -> Wanted:
    """The expressions the sites of `results` look up in the compilation (none when no site was collected)."""
    return _FamilySites.of(results).wanted()


def judge_text_assignments(sources: dict[str, str], results: list[WorkerResult]) -> Stage2Judgments:
    """The same judgment for in-memory sources (name -> text), as the tests that run a snippet through the walk need."""
    spelled = {normal_path(name): name for name in sources}
    found = _FamilySites.of(results)
    if found.empty:
        return Stage2Judgments(spelled)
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
    combos: CombosResult | None = None,
) -> Stage2Judgments:
    """Judge the sites the workers collected against the combinations of the whole set. `results` has one result for each of
    `paths`, in the same order. A finding of Stage 2 names its file as the parser spelled it in the file's own result, as every other
    finding of it does; the analysis limits report spells it as the user gave it. With `walk_without_sites` the set is walked even when no site was collected, for the
    elaboration limit it reports. `combos` is the compilation of the set when the run already made it (`arm_pass.py`), so it is not made again."""
    spelled = {normal_path(path): str(path) for path in paths}
    finding_files = {normal_path(path): result.file_name for path, result in zip(paths, results, strict=True) if result.file_name}
    found = _FamilySites.of(results)
    if found.empty and not walk_without_sites:
        return Stage2Judgments(spelled)
    if combos is None:
        hashes = {str(path): hash_cache.sha256(path) for path in paths}
        headers = [dependency for result in results for dependency in result.header_dependencies]
        combos = combos_for_set(store, paths, hashes, headers, include_dirs, defines, found.wanted(), use_cache)
    return found.judge(combos.record, spelled, results, finding_files)
