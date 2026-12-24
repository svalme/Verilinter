"""The analysis pipeline: pre-scans, workers, merge, module rules, aggregation."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any, Sequence

from ..analysis_store import FileHashCache
from ..config import OutputFormat
from ..diagnostics import sort_diagnostics
from ..elaboration.limits.analysis_limits import AnalysisLimits, limits_of
from ..resolvers.capped_generate_writes import modules_with_capped_writes
from ..elaboration.recursion_check import make_path_recursion_check, make_recursion_check
from ..parser.parse import extract_parse_diagnostics
from .site_families import ALL_FAMILIES
from .arm_pass import apply_compilation_arms, sits_in_generate_arm
from .shape_pass import apply_shapes, has_parameterized_module
from .stage2 import judge_assignments, judge_text_assignments, wanted_by_sites
from .cache import (
    load_cached_worker_results,
    open_store,
    record_analysis_run,
    store_fresh_worker_results,
)
from .merge import (
    build_cross_file_symbol_table,
    collect_worker_outputs,
    finalize_diagnostics,
)
from .plan import (
    build_rule_selection,
    collect_paths,
    make_registry_fingerprint,
    plan_width_records,
    validate_path_inputs,
)
from .prescans import (
    scan_module_ports,
    scan_module_ports_from_trees,
    scan_packages,
    scan_packages_from_trees,
)
from ..rules.register_rules import module_rule_runner, rule_runner, symbol_rule_runner
from ..vocabulary.findings.rule_selection import RuleSelection
from ..semantic.symbol_table import SymbolTable
from ..vocabulary.findings.profile import RuleProfile
from .parts import DEFAULT_PARTS, PipelineParts
from ..vocabulary.runs.analysis_need import AnalysisNeed
from .workers import WorkerResult, lint_single_tree, run_workers, worker_result_from_payload


@dataclass(frozen=True)
class AnalysisResult:
    diagnostics: list[dict[str, Any]]
    symbol_table: SymbolTable
    cache_stats: dict[str, int] | None = None
    truncations: list[dict[str, Any]] = field(default_factory=list)
    suppressed_by_baseline: int = 0
    # what the rules that judge each instance did not check; listed by `--report limits`, not among the findings
    limits: AnalysisLimits = field(default_factory=AnalysisLimits)


def run(
    paths: list[Path],
    jobs: int = 1,
    rule_selection: RuleSelection | None = None,
    rule_profile: RuleProfile | str | None = None,
    severity_overrides: dict[str, str] | None = None,
    baseline_path: Path | None = None,
    include_dirs: list[str] | None = None,
    defines: Sequence[str] | None = None,
    parts: PipelineParts = DEFAULT_PARTS,
) -> list[dict[str, Any]]:
    return analyze(
        paths,
        jobs=jobs,
        rule_selection=rule_selection,
        rule_profile=rule_profile,
        severity_overrides=severity_overrides,
        baseline_path=baseline_path,
        include_dirs=include_dirs,
        defines=defines,
        parts=parts,
    ).diagnostics


def _limits_of_run(judgments: object | None, symbol_table: SymbolTable, shape_limits: tuple = ()) -> AnalysisLimits:
    """The gaps of the judgments of the whole set, and the modules of the symbols whose generate loops ran past a limit."""
    limits = limits_of(judgments)
    spelled = judgments.file_of if judgments is not None else str
    default_only = tuple(sorted((l.module, l.file, l.line, l.reason, l.combinations) for l in shape_limits))
    return replace(limits, capped_loops=modules_with_capped_writes(symbol_table, spelled), default_only_modules=default_only)


class LintPipeline:
    """Unified multi-phase analysis pipeline shared between production and test harnesses.

    Executes identical analysis phases:
    1. Scan package declarations and module ports across all inputs.
    2. Execute isolated per-file workers (each with its own SymbolTable).
    3. Validate serialization / deserialization boundary of WorkerResult payloads.
    4. Aggregate cross-file SymbolTable from WorkerResult records.
    5. Execute cross-file module rules (the cross-file `SymbolRuleRunner` instance) on the aggregated SymbolTable.
    6. Aggregate, enrich, and sort diagnostics.
    """

    def __init__(
        self,
        rule_runner: Any = None,
        symbol_rule_runner: Any = None,
        module_rule_runner: Any = None,
        store: Any = None,
        parts: PipelineParts = DEFAULT_PARTS,
    ) -> None:
        self._rule_runner = rule_runner
        self._symbol_rule_runner = symbol_rule_runner
        self._module_rule_runner = module_rule_runner
        self._store = store
        self._parts = parts

    def analyze_trees(
        self,
        file_inputs: Sequence[tuple[str, Any]],
        *,
        default_nettype_none_by_file: dict[str, bool] | None = None,
        allow_parse_errors: bool = False,
        selection: RuleSelection | None = None,
        jobs: int = 1,
        assignment_sources: dict[str, str] | None = None,
    ) -> AnalysisResult:
        if jobs != 1:
            raise NotImplementedError("In-memory tree linting only supports sequential execution")

        if not allow_parse_errors:
            for file_name, tree in file_inputs:
                errs = extract_parse_diagnostics(tree, file_name)
                if errs:
                    formatted = [f"{e['line']}:{e['col']}: {e['message']}" for e in errs]
                    raise AssertionError(
                        f"Unexpected parser errors in {file_name}:\n  " + "\n  ".join(formatted)
                    )

        # Phase 1: Scan packages and module ports across all input trees
        package_registry = scan_packages_from_trees(
            file_inputs, default_nettype_none_by_file=default_nettype_none_by_file, parts=self._parts
        )
        module_ports = scan_module_ports_from_trees(file_inputs)

        # Phase 2 & 3: Isolated per-file worker linting + serialization boundary round-trip
        worker_results: list[WorkerResult] = []
        for file_name, tree in file_inputs:
            parse_errors = extract_parse_diagnostics(tree, file_name)
            if parse_errors and not allow_parse_errors:
                res = WorkerResult(
                    diagnostics=parse_errors,
                    modules=[],
                    primitives=[],
                    module_references=[],
                    instantiation_edges=[],
                    instantiations=[],
                    header_dependencies=[],
                )
            else:
                res = lint_single_tree(
                    file_name=file_name,
                    tree=tree,
                    rule_selection=selection,
                    package_registry=package_registry,
                    default_nettype_none=(default_nettype_none_by_file or {}).get(file_name, False),
                    rule_runner_inst=self._rule_runner,
                    symbol_rule_runner_inst=self._symbol_rule_runner,
                    module_ports=module_ports,
                    site_families=ALL_FAMILIES if assignment_sources is not None else frozenset(),
                    parts=self._parts,
                )
                if parse_errors and allow_parse_errors:
                    res = WorkerResult(
                        diagnostics=parse_errors + res.diagnostics,
                        modules=res.modules,
                        primitives=res.primitives,
                        module_references=res.module_references,
                        instantiation_edges=res.instantiation_edges,
                        instantiations=res.instantiations,
                        header_dependencies=res.header_dependencies,
                    )

            res = worker_result_from_payload(asdict(res))
            worker_results.append(res)

        # Phase 4: Cross-file symbol table aggregation
        cross_file_symbol_table = build_cross_file_symbol_table(worker_results)
        if assignment_sources is not None:
            cross_file_symbol_table.stage2.assignments = judge_text_assignments(assignment_sources, worker_results)
        cross_file_symbol_table.recursion_check = make_recursion_check(lambda: [tree for _, tree in file_inputs])

        # Phase 5: Cross-file module rules
        _mod_runner = self._module_rule_runner or module_rule_runner
        module_diagnostics = _mod_runner.run(cross_file_symbol_table, selection)

        # Phase 6: Diagnostics aggregation
        diagnostics, truncations = collect_worker_outputs(worker_results)
        diagnostics.extend(module_diagnostics)
        judgments = cross_file_symbol_table.stage2.assignments
        diagnostics = sort_diagnostics(diagnostics)

        return AnalysisResult(
            diagnostics=diagnostics,
            symbol_table=cross_file_symbol_table,
            truncations=truncations,
            limits=_limits_of_run(judgments, cross_file_symbol_table),
        )

    def analyze_paths(
        self,
        paths: list[Path],
        jobs: int = 1,
        rule_selection: RuleSelection | None = None,
        rule_profile: RuleProfile | str | None = None,
        severity_overrides: dict[str, str] | None = None,
        baseline_path: Path | None = None,
        store_path: Path | None = None,
        use_cache: bool = True,
        fmt: OutputFormat | str = OutputFormat.TEXT,
        report_kind: str | None = None,
        include_dirs: list[str] | None = None,
        defines: Sequence[str] | None = None,
        elaborated_widths: bool = True,
        needs: frozenset[AnalysisNeed] = frozenset(),
    ) -> AnalysisResult:
        validate_path_inputs(paths, jobs)
        resolved_selection = build_rule_selection(rule_selection, rule_profile)
        normalized_defines = [str(d) for d in defines] if defines is not None else None

        store = open_store(self._store, store_path)
        hash_cache = FileHashCache()

        package_registry = scan_packages(
            paths, include_dirs, defines=normalized_defines, store=store, use_cache=use_cache, hash_cache=hash_cache,
            parts=self._parts,
        )
        module_ports, instantiated_by_path = scan_module_ports(
            paths, include_dirs, defines=normalized_defines, store=store, use_cache=use_cache, hash_cache=hash_cache,
            parts=self._parts,
        )

        active_rule_runner = self._rule_runner or rule_runner
        active_symbol_runner = self._symbol_rule_runner or symbol_rule_runner
        active_module_runner = self._module_rule_runner or module_rule_runner

        width_plan = plan_width_records(
            resolved_selection=resolved_selection,
            rule_runner_inst=active_rule_runner,
            symbol_rule_runner_inst=active_symbol_runner,
            module_rule_runner_inst=active_module_runner,
            elaborated_widths=elaborated_widths,
            needs=needs,
        )
        fingerprint_for = make_registry_fingerprint(
            package_registry, module_ports, instantiated_by_path, width_plan.width_key
        )

        cached = load_cached_worker_results(
            store,
            paths,
            use_cache=use_cache,
            resolved_selection=resolved_selection,
            include_dirs=include_dirs,
            defines=normalized_defines,
            fingerprint_for=fingerprint_for,
            hash_cache=hash_cache,
        )
        fresh_results = (
            run_workers(
                cached.missed_paths,
                jobs,
                resolved_selection,
                include_dirs,
                package_registry,
                defines=normalized_defines,
                rule_runner_inst=self._rule_runner,
                symbol_rule_runner_inst=self._symbol_rule_runner,
                module_ports=module_ports,
                collect_sites=width_plan.judge_assignments,
                hash_cache=hash_cache,
                parts=self._parts,
            )
            if cached.missed_paths
            else []
        )
        store = store_fresh_worker_results(
            store,
            cached.missed_paths,
            fresh_results,
            results_by_path=cached.results_by_path,
            resolved_selection=resolved_selection,
            include_dirs=include_dirs,
            defines=normalized_defines,
            fingerprint_for=fingerprint_for,
            hash_cache=hash_cache,
        )

        results = [cached.results_by_path[str(path)] for path in paths]

        def run_again(again_paths: list[Path], arms: list, shapes: list) -> list[WorkerResult]:
            return run_workers(
                again_paths,
                jobs,
                resolved_selection,
                include_dirs,
                package_registry,
                defines=normalized_defines,
                rule_runner_inst=self._rule_runner,
                symbol_rule_runner_inst=self._symbol_rule_runner,
                module_ports=module_ports,
                collect_sites=width_plan.judge_assignments,
                hash_cache=hash_cache,
                parts=self._parts,
                arm_elaborated=arms,
                shapes=shapes,
            )

        combos = None
        file_records = cached.file_records
        shape_limits: tuple = ()
        compiles = elaborated_widths and active_symbol_runner.rules_for(resolved_selection)
        if compiles and sits_in_generate_arm(results):
            armed = apply_compilation_arms(
                results=results,
                file_records=file_records,
                store=store,
                paths=paths,
                run_workers=run_again,
                fingerprint_for=fingerprint_for,
                hash_cache=hash_cache,
                resolved_selection=resolved_selection,
                include_dirs=include_dirs,
                defines=normalized_defines,
                use_cache=use_cache,
                wanted=wanted_by_sites(results) if width_plan.judge_assignments else None,
            )
            results, store, combos = armed.results, armed.store, armed.combos
        if compiles and has_parameterized_module(results):
            shaped = apply_shapes(
                results=results,
                file_records=file_records,
                store=store,
                paths=paths,
                run_workers=run_again,
                fingerprint_for=fingerprint_for,
                hash_cache=hash_cache,
                resolved_selection=resolved_selection,
                include_dirs=include_dirs,
                defines=normalized_defines,
                use_cache=use_cache,
                wanted=wanted_by_sites(results) if width_plan.judge_assignments else None,
                combos=combos,
            )
            results, store, combos, shape_limits = shaped.results, shaped.store, shaped.combos, shaped.limits
        diagnostics, truncations = collect_worker_outputs(results)

        judgments = (
            judge_assignments(
                store,
                paths,
                results,
                hash_cache,
                include_dirs,
                normalized_defines,
                use_cache,
                walk_without_sites=width_plan.report_limit,
                combos=combos,
            )
            if width_plan.judge_assignments
            else None
        )
        cross_file_symbol_table = build_cross_file_symbol_table(results)
        cross_file_symbol_table.stage2.assignments = judgments
        cross_file_symbol_table.stage2.assignments_skipped = width_plan.judgments_skipped
        cross_file_symbol_table.recursion_check = make_path_recursion_check(paths, include_dirs, normalized_defines)
        diagnostics.extend(active_module_runner.run(cross_file_symbol_table, resolved_selection))
        diagnostics, suppressed_by_baseline = finalize_diagnostics(
            diagnostics, severity_overrides=severity_overrides, baseline_path=baseline_path
        )
        store = record_analysis_run(
            store,
            cwd=str(Path.cwd()),
            fmt=fmt,
            report_kind=report_kind,
            jobs=jobs,
            rule_selection=resolved_selection,
            baseline_path=baseline_path,
            file_records=file_records,
            diagnostics=diagnostics,
            symbol_table=cross_file_symbol_table,
        )
        hits = sum(1 for record in file_records if record["cache_hit"])
        return AnalysisResult(
            diagnostics=diagnostics,
            symbol_table=cross_file_symbol_table,
            cache_stats={"hits": hits, "misses": len(paths) - hits}
            if store is not None
            else None,
            truncations=truncations,
            suppressed_by_baseline=suppressed_by_baseline,
            limits=_limits_of_run(judgments, cross_file_symbol_table, shape_limits),
        )


def analyze(
    paths: list[Path],
    jobs: int = 1,
    rule_selection: RuleSelection | None = None,
    rule_profile: RuleProfile | str | None = None,
    severity_overrides: dict[str, str] | None = None,
    baseline_path: Path | None = None,
    store_path: Path | None = None,
    use_cache: bool = True,
    fmt: OutputFormat | str = OutputFormat.TEXT,
    report_kind: str | None = None,
    include_dirs: list[str] | None = None,
    defines: Sequence[str] | None = None,
    elaborated_widths: bool = True,
    needs: frozenset[AnalysisNeed] = frozenset(),
    parts: PipelineParts = DEFAULT_PARTS,
) -> AnalysisResult:
    return LintPipeline(parts=parts).analyze_paths(
        paths=paths,
        jobs=jobs,
        rule_selection=rule_selection,
        rule_profile=rule_profile,
        severity_overrides=severity_overrides,
        baseline_path=baseline_path,
        store_path=store_path,
        use_cache=use_cache,
        fmt=fmt,
        report_kind=report_kind,
        include_dirs=include_dirs,
        defines=defines,
        elaborated_widths=elaborated_widths,
        needs=needs,
    )
