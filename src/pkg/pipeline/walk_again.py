"""Walking files again under what the compilation says, with the result of each walk kept in the store under that answer.

`arm_pass.py` and `shape_pass.py` both walk a file a second time: the first from the compilation's answer for some generate arms, the
second from the parameter values of one module. The two share this step: load what the store has for each file under its answer,
walk the files it has not, and store those walks."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..analysis_store import FileHashCache
from ..source_keys.generate_arm import GenerateArm
from ..vocabulary.findings.rule_selection import RuleSelection
from ..vocabulary.generate.shape import ShapeAnswer
from .cache import load_cached_worker_results, store_fresh_worker_results
from .workers import WorkerResult

RunWorkers = Callable[[list[Path], list[Mapping[GenerateArm, bool] | None], list[ShapeAnswer | None]], list[WorkerResult]]
FingerprintFor = Callable[..., str | None]


@dataclass(frozen=True)
class Answer:
    """What a file is walked again under: the compilation's answer for some generate arms, and the module and parameter values
    to walk under. Either may be None."""

    arms: Mapping[GenerateArm, bool] | None = None
    shape: ShapeAnswer | None = None


@dataclass(frozen=True)
class Again:
    """The result of each file walked (by path), the store (None when it failed) and the paths the store did not have."""

    results_by_path: dict[str, WorkerResult]
    store: Any
    missed: frozenset[str]


def walk_again(
    *,
    store: Any,
    answers: Mapping[str, Answer],
    run_workers: RunWorkers,
    fingerprint_for: FingerprintFor,
    hash_cache: FileHashCache,
    resolved_selection: RuleSelection | None,
    include_dirs: list[str] | None,
    defines: list[str] | None,
    use_cache: bool,
) -> Again:
    """One result for each path in `answers`, each walked under its own answer. A path appears once."""
    paths = [Path(path) for path in answers]

    def fingerprint_of(path: Path) -> str | None:
        answer = answers[str(path)]
        return fingerprint_for(path, answer.arms, answer.shape)

    batch = load_cached_worker_results(
        store,
        paths,
        use_cache=use_cache,
        resolved_selection=resolved_selection,
        include_dirs=include_dirs,
        defines=defines,
        fingerprint_for=fingerprint_of,
        hash_cache=hash_cache,
    )
    fresh = (
        run_workers(
            batch.missed_paths,
            [answers[str(path)].arms for path in batch.missed_paths],
            [answers[str(path)].shape for path in batch.missed_paths],
        )
        if batch.missed_paths
        else []
    )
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
    return Again(batch.results_by_path, store, frozenset(str(path) for path in batch.missed_paths))
