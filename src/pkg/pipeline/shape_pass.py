"""Walks a module again under the parameter values of each combination of the compilation, and merges the findings.

The walk of a file reads each module's parameters at their defaults. Another instantiation can give a module other values, and a
signal width, a loop count and a branch condition then follow them: a write the default walk makes may not happen in the design,
and one it does not make may. The compilation (stage 2) names each combination of a module's parameters that the design has.
This pass walks the file once for each combination whose values differ from the defaults, and in that walk only that module takes
the values (`SymbolTable.shape`), so the work is the sum over modules of their combinations, not their product. From each walk
the findings inside that module's lines are kept; everything else of the file comes from the first walk.

Merging: a finding that two walks both report (same code, place and message) is kept once, and one that a single walk reports twice (a macro that expands to several) stays twice. Findings of one place with different messages are each
kept. A module that is instantiated and has no combination with its default values loses its default-walk findings, since the
design has no such module; it keeps them when its combinations were not all walked (more than `SHAPE_LIMIT`, a parameter value that
is not an integer, or a compilation that stopped at its own cap), and the report of analysis limits names it then."""
from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from ..analysis_store import FileHashCache
from ..combos.cache import CombosResult, combos_for_set
from ..elaboration.combos.parameter_values import parameter_integer
from ..elaboration.combos.model import Combination, ModuleCombosRecord
from ..elaboration.combos.slices import Wanted
from ..source_keys.generate_arm import GenerateArm
from ..source_keys.keys import normal_path
from ..vocabulary.findings.rule_selection import RuleSelection
from ..vocabulary.generate.limits import SHAPE_LIMIT
from ..vocabulary.generate.shape import ShapeAnswer
from .walk_again import Answer, FingerprintFor, RunWorkers, walk_again
from .workers import WorkerResult


@dataclass(frozen=True)
class ShapeLimit:
    """A module whose combinations were not all walked, so its default-walk findings stay. `reason` is `too_many` (more combinations
    than `SHAPE_LIMIT`), `not_integer` (a combination has a value parameter that is not an integer) or `compilation_capped`."""

    file: str
    module: str
    line: int
    reason: str
    combinations: int


@dataclass(frozen=True)
class _Plan:
    """What to walk for one module, and what to do with the findings of its default walk."""

    start: int
    end: int
    shapes: dict[tuple[tuple[str, int], ...], dict[GenerateArm, bool]]  # the walks to make: values -> the arms of that combination
    drop_default: bool
    limit: ShapeLimit | None


@dataclass(frozen=True)
class ShapePassResult:
    results: list[WorkerResult]
    store: Any
    combos: CombosResult | None = None
    limits: tuple[ShapeLimit, ...] = field(default=())
    walks: int = 0


def has_parameterized_module(results: list[WorkerResult]) -> bool:
    """Whether any file has a module with a parameter that an instantiation can give a value."""
    return any(extent["defaults"] for result in results for extent in result.module_extents)


def _combination_values(
    combination: Combination, type_parameters: frozenset[str]
) -> tuple[tuple[str, int], ...] | None:
    """The integer values a combination gives the value parameters of its module, sorted by name; None when one is not an integer."""
    values: list[tuple[str, int]] = []
    for name, text in combination.params:
        if name in type_parameters:
            continue
        number = parameter_integer(text)
        if number is None:
            return None
        values.append((name, number))
    return tuple(sorted(values))


def _plan_module(
    extent: dict[str, Any], record: ModuleCombosRecord, path_key: str, file: str
) -> _Plan | None:
    """The plan for one module, None when the compilation has no instance of it (nothing to say, the default walk stands)."""
    found = next((m for key, m in record.modules.items() if key.name == extent["name"] and key.key.path == path_key), None)
    if found is None or not found.combinations:
        return None
    defaults: dict[str, int | None] = extent["defaults"]
    type_parameters = frozenset(extent["type_parameters"])
    default_used = False
    unknown = False
    shapes: dict[tuple[tuple[str, int], ...], dict[GenerateArm, bool]] = {}
    for combination in found.combinations:
        values = _combination_values(combination, type_parameters)
        if values is None:
            unknown = True
            continue
        if all(defaults.get(name) == value for name, value in values):
            default_used = True
            continue
        arms = shapes.setdefault(values, {})
        for arm, elaborated in combination.arms.items():
            arms[arm] = arms.get(arm, False) or elaborated
    reason = None
    if len(shapes) > SHAPE_LIMIT:
        reason = "too_many"
    elif unknown:
        reason = "not_integer"
    elif found.limited:
        reason = "compilation_capped"
    walked = {} if reason == "too_many" else shapes
    drop = reason is None and not default_used
    limit = None
    if reason is not None:
        limit = ShapeLimit(file, extent["name"], extent["start_line"], reason, len(found.combinations))
    return _Plan(extent["start_line"], extent["end_line"], walked, drop, limit)


def _key(finding: Mapping[str, Any]) -> str:
    return json.dumps(finding, sort_keys=True, default=str)


def _in(finding: Mapping[str, Any], file: str, plan: _Plan) -> bool:
    return finding.get("file") == file and plan.start <= int(finding.get("line", 0) or 0) <= plan.end


def apply_shapes(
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
    combos: CombosResult | None,
) -> ShapePassResult:
    """Walk each module of each file under each combination of its parameters that differs from the defaults, and merge the findings
    into the files' results. `results` has one result for each of `paths`, in order; `file_records` is updated in place."""
    if combos is None:
        hashes = {str(path): hash_cache.sha256(path) for path in paths}
        headers = [dependency for result in results for dependency in result.header_dependencies]
        combos = combos_for_set(store, paths, hashes, headers, include_dirs, defines, wanted, use_cache)
    plans: dict[int, dict[str, _Plan]] = {}
    limits: list[ShapeLimit] = []
    for index, (path, result) in enumerate(zip(paths, results, strict=True)):
        for extent in result.module_extents:
            plan = _plan_module(extent, combos.record, normal_path(path), result.file_name)
            if plan is None:
                continue
            plans.setdefault(index, {})[extent["name"]] = plan
            if plan.limit is not None:
                limits.append(plan.limit)
    walks_of: dict[int, list[tuple[str, tuple[tuple[str, int], ...], dict[GenerateArm, bool]]]] = {}
    for index, by_module in plans.items():
        walks_of[index] = [(name, values, arms) for name, plan in by_module.items() for values, arms in plan.shapes.items()]

    found: dict[tuple[int, str, tuple[tuple[str, int], ...]], WorkerResult] = {}
    count = 0
    pending = {index: list(walks) for index, walks in walks_of.items() if walks}
    while pending:  # each round takes one walk of each file that has one left, so a path appears once in a round
        round_answers: dict[str, Answer] = {}
        keyed: dict[str, tuple[int, str, tuple[tuple[str, int], ...]]] = {}
        for index in list(pending):
            name, values, arms = pending[index].pop(0)
            round_answers[str(paths[index])] = Answer(arms=arms or None, shape=ShapeAnswer(name, values))
            keyed[str(paths[index])] = (index, name, values)
            if not pending[index]:
                del pending[index]
        walked = walk_again(
            store=store,
            answers=round_answers,
            run_workers=run_workers,
            fingerprint_for=fingerprint_for,
            hash_cache=hash_cache,
            resolved_selection=resolved_selection,
            include_dirs=include_dirs,
            defines=defines,
            use_cache=use_cache,
        )
        store = walked.store
        count += len(round_answers)
        for path, result in walked.results_by_path.items():
            found[keyed[path]] = result
        for record in file_records:
            if record["file_path"] in walked.missed:
                record["cache_hit"] = False

    merged: list[WorkerResult] = []
    for index, result in enumerate(results):
        by_module = plans.get(index)
        if not by_module:
            merged.append(result)
            continue
        file = result.file_name
        kept = [
            finding
            for finding in result.diagnostics
            if not any(plan.drop_default and _in(finding, file, plan) for plan in by_module.values())
        ]
        have = Counter(_key(finding) for finding in kept)
        for (walk_index, name, _values), walk in found.items():
            if walk_index != index:
                continue
            plan = by_module[name]
            inside = [finding for finding in walk.diagnostics if _in(finding, file, plan)]
            wanted = Counter(_key(finding) for finding in inside)
            for finding in inside:
                key = _key(finding)
                if wanted[key] > have[key]:  # one walk may report the same finding twice (a macro that expands to several): all are kept
                    have[key] += 1
                    kept.append(finding)
        merged.append(replace(result, diagnostics=kept))
    return ShapePassResult(merged, store, combos, tuple(limits), count)
