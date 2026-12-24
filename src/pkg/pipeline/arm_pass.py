"""The second walk of the files whose generate arms the default parameter values judge wrongly.

The walk of a file answers whether a generate arm is elaborated from the default parameter values: an instance in a branch they
switch off is skipped (`InstanceRecord.in_inactive_generate_branch`), and a write in a loop they run no time, or in a branch they
switch off, is not made. A parameter that another instantiation overrides can switch the arm the other way, and the compilation
(stage 2) says which arms it elaborated. Each result keeps what the defaults say of every arm of its file (`generate_arm_defaults`),
so once the compilation is known the engine compares the two answers. A file with an arm they disagree on is walked again, given the
compilation's answer for those arms (`arm_elaborated`), and its result is kept in the store under that answer in its cache key.
A file with no such arm keeps its first result, so the key of almost every file does not change. An arm the defaults run and the
compilation does not has its instances and writes left out; an arm the defaults do not run and the compilation does has its
instances counted, but its writes are not made, because the values of the loops it needs are not known to the walk.

The pass runs only when a symbol rule is enabled (the effects change what a symbol rule reads), elaborated widths are asked
for, and some file has a generate construct."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..analysis_store import FileHashCache
from ..combos.cache import CombosResult, combos_for_set
from ..elaboration.combos.model import ModuleCombosRecord
from ..elaboration.combos.slices import Wanted
from ..source_keys.generate_arm import GenerateArm, arm_from_payload
from ..vocabulary.findings.rule_selection import RuleSelection
from .cache import load_cached_worker_results, store_fresh_worker_results
from .workers import WorkerResult

RunWorkers = Callable[[list[Path], list[Mapping[GenerateArm, bool] | None]], list[WorkerResult]]
FingerprintFor = Callable[..., str | None]


@dataclass(frozen=True)
class ArmPassResult:
    """What the pass returns: the results (a file walked again has its new one), the store (None when it failed), the combinations
    when the pass computed them (so the judgment of the sites does not compile the set again) and the files walked again."""

    results: list[WorkerResult]
    store: Any
    combos: CombosResult | None = None
    rerun: frozenset[str] = frozenset()


def sits_in_generate_arm(results: list[WorkerResult]) -> bool:
    """Whether any file has a generate construct."""
    return any(result.generate_arm_defaults for result in results)


def elaborated_arms(record: ModuleCombosRecord) -> dict[GenerateArm, bool]:
    """Each arm the compilation made a block for, and whether some combination of its module elaborated it."""
    arms: dict[GenerateArm, bool] = {}
    for found in record.modules.values():
        for combination in found.combinations:
            for arm, elaborated in combination.arms.items():
                arms[arm] = arms.get(arm, False) or elaborated
    return arms


def disagreements(results: list[WorkerResult], elaborated: Mapping[GenerateArm, bool]) -> list[dict[GenerateArm, bool] | None]:
    """For each result, the compilation's answer for each arm of the file that it judges the other way from the default parameter
    values, or None when the file has no such arm. An arm the compilation says nothing of (no key, no block) keeps the default's answer."""
    found: list[dict[GenerateArm, bool] | None] = []
    for result in results:
        answers: dict[GenerateArm, bool] = {}
        for entry in result.generate_arm_defaults:
            arm = arm_from_payload(entry[0])
            if arm is not None and arm in elaborated and elaborated[arm] != bool(entry[1]):
                answers[arm] = elaborated[arm]
        found.append(answers or None)
    return found


def apply_compilation_arms(
    *,
    results: list[WorkerResult],
    file_records: list[dict[str, Any]],
    store: Any,
    paths: list[Path],
    run_workers: RunWorkers,
    fingerprint_for: FingerprintFor,
    hash_cache: FileHashCache,
    resolved_selection: RuleSelection | None,
    include_dirs: list[str] | None,
    defines: list[str] | None,
    use_cache: bool,
    wanted: Wanted | None,
) -> ArmPassResult:
    """Walk again each file with an instance the compilation contradicts. `results` has one result for each of `paths`, in order;
    `file_records` is updated in place (a file walked again stays one entry, a cache hit only when both of its results were)."""
    hashes = {str(path): hash_cache.sha256(path) for path in paths}
    headers = [dependency for result in results for dependency in result.header_dependencies]
    combos = combos_for_set(store, paths, hashes, headers, include_dirs, defines, wanted, use_cache)
    answers = disagreements(results, elaborated_arms(combos.record))
    again = {str(path): arms for path, arms in zip(paths, answers, strict=True) if arms}
    if not again:
        return ArmPassResult(results, store, combos)

    again_paths = [path for path in paths if str(path) in again]

    def fingerprint_of(path: Path) -> str | None:
        return fingerprint_for(path, again[str(path)])

    batch = load_cached_worker_results(
        store,
        again_paths,
        use_cache=use_cache,
        resolved_selection=resolved_selection,
        include_dirs=include_dirs,
        defines=defines,
        fingerprint_for=fingerprint_of,
        hash_cache=hash_cache,
    )
    fresh = run_workers(batch.missed_paths, [again[str(path)] for path in batch.missed_paths]) if batch.missed_paths else []
    store = store_fresh_worker_results(
        store,
        batch.missed_paths,
        fresh,
        results_by_path=batch.results_by_path,
        resolved_selection=resolved_selection,
        include_dirs=include_dirs,
        defines=defines,
        fingerprint_for=fingerprint_of,
        hash_cache=hash_cache,
    )
    missed = {str(path) for path in batch.missed_paths}
    for record in file_records:
        if record["file_path"] in missed:
            record["cache_hit"] = False
    replaced = [batch.results_by_path[str(path)] if str(path) in again else result for path, result in zip(paths, results, strict=True)]
    return ArmPassResult(replaced, store, combos, frozenset(again))
