"""The per-file workers: parse, walk and rule runs for one file, in-process or in a process pool, and the result record each returns."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence
from .elaboration.file_width_record import WidthInputs, file_width_record
from .elaboration.limit_diagnostics import limit_diagnostics
from .parser.parse import extract_header_dependencies, extract_parse_diagnostics, file_uses_default_nettype_none, parse_file
from .parser.traversal.traversal_guard import collect_truncations
from .rules.register_rules import rule_runner, symbol_rule_runner
from .rules.width_and_signedness.site_collector import WidthSiteCollector
from .vocabulary.findings.rule_selection import RuleSelection
from .semantic.models import InstanceRecord
from .resolvers.instance_effects import apply_instance_port_effects, release_walk_state
from .semantic.module_registry import seed_cross_file_module_ports
from .semantic.package_registry import seed_cross_file_packages
from .semantic.scope import WIDTH_RECORD_SKIPPED
from .semantic.symbol_serialization import symbol_to_dict
from .semantic.symbol_table import SymbolTable
from .walk.context import Context
from .walk.walker import Walker
from .handlers.register_handlers import dispatch
import inspect
import sys


def get_override(attr: str, default: Any) -> Any:
    rl = sys.modules.get("src.run_lint")
    if rl is not None and hasattr(rl, attr):
        return getattr(rl, attr)
    return default


def call_parse_file(
    parse_fn: Any,
    path: str,
    include_dirs: list[str] | None = None,
    defines: Sequence[str] | None = None,
) -> Any:
    try:
        sig = inspect.signature(parse_fn)
        params = sig.parameters
        accepts_defines = "defines" in params or any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
        accepts_include_dirs = "include_dirs" in params or any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
    except (ValueError, TypeError):
        accepts_defines = True
        accepts_include_dirs = True

    kwargs: dict[str, Any] = {}
    if accepts_include_dirs:
        kwargs["include_dirs"] = include_dirs
    if accepts_defines and defines is not None:
        kwargs["defines"] = defines
    elif accepts_defines:
        kwargs["defines"] = defines

    return parse_fn(path, **kwargs)


@dataclass(frozen=True)
class WorkerResult:
    diagnostics: list[dict[str, Any]]
    modules: list[dict[str, Any]]
    primitives: list[str]
    module_references: list[tuple[str, dict[str, Any]]]
    instantiation_edges: list[tuple[str, str, dict[str, Any]]]
    instantiations: list[InstanceRecord]
    header_dependencies: list[dict[str, str]] = field(default_factory=list)
    truncations: list[dict[str, Any]] = field(default_factory=list)
    width_sites: list[dict[str, Any]] = field(default_factory=list)  # the width-check sites of the file, judged later


def lint_single_tree(
    file_name: str,
    tree: Any,
    rule_selection: RuleSelection | None = None,
    package_registry: dict[str, list[dict[str, Any]]] | None = None,
    default_nettype_none: bool = False,
    header_dependencies: list[dict[str, str]] | None = None,
    rule_runner_inst: Any = None,
    symbol_rule_runner_inst: Any = None,
    module_ports: dict[str, list[dict[str, Any]]] | None = None,
    width_record: Any = None,
    collect_width_sites: bool = False,
    collect_comparison_sites: bool = False,
    collect_shift_sites: bool = False,
    collect_case_sites: bool = False,
) -> WorkerResult:
    _Walker = get_override("Walker", Walker)
    _rule_runner = rule_runner_inst or get_override("rule_runner", rule_runner)
    _symbol_rule_runner = symbol_rule_runner_inst or get_override(
        "symbol_rule_runner", symbol_rule_runner
    )

    symbol_table = SymbolTable()
    ctx = Context(scope=symbol_table.global_scope)
    walker = _Walker(dispatch)
    ast_diagnostics: list[dict[str, Any]] = []

    site_collector = (
        WidthSiteCollector(assignments=collect_width_sites, comparisons=collect_comparison_sites,
            shifts=collect_shift_sites,
            cases=collect_case_sites,
        )
        if collect_width_sites or collect_comparison_sites or collect_shift_sites or collect_case_sites
        else None
    )

    def on_node(vnode: object, node_ctx: object) -> None:
        ast_diagnostics.extend(_rule_runner.check(vnode, node_ctx, rule_selection))
        if site_collector is not None:
            site_collector.observe(vnode, node_ctx)

    symbol_table.set_current_file(file_name)
    symbol_table.set_current_file_default_nettype_none(default_nettype_none)
    symbol_table.set_width_record(width_record)
    seed_cross_file_packages(symbol_table, package_registry, file_name)
    seed_cross_file_module_ports(symbol_table, module_ports, file_name)

    truncations: list[dict[str, Any]] = []
    with collect_truncations(file_name=file_name, tree=tree) as trunc_events:
        walker.walk(tree.root, tree, ctx, symbol_table, on_node=on_node)
        apply_instance_port_effects(symbol_table)
        release_walk_state(symbol_table)
        diagnostics = ast_diagnostics + _symbol_rule_runner.run(symbol_table, rule_selection)
        truncations = [e.to_dict() for e in trunc_events]
    if width_record is not None:
        diagnostics = diagnostics + limit_diagnostics(width_record, file_name)

    modules: list[dict[str, Any]] = []
    for name, scopes in symbol_table.modules.items():
        for scope in scopes:
            symbols: list[dict[str, object]] = []
            for symbol in scope.symbols.values():
                symbols.append(symbol_to_dict(symbol))
            modules.append(
                {
                    "name": name,
                    "file": scope.file,
                    "location": scope.location,
                    "symbols": symbols,
                    "overridable_parameters": (
                        None if scope.overridable_parameters is None else list(scope.overridable_parameters)
                    ),
                }
            )

    return WorkerResult(
        diagnostics=diagnostics,
        modules=modules,
        primitives=sorted(symbol_table.primitives),
        module_references=list(symbol_table.module_references),
        instantiation_edges=list(symbol_table.instantiation_edges),
        instantiations=list(symbol_table.instantiations),
        header_dependencies=header_dependencies or [],
        truncations=truncations,
        width_sites=[] if site_collector is None else site_collector.payloads(),
    )


def _lint_single_file(
    path: str,
    rule_selection: RuleSelection | None,
    include_dirs: list[str] | None = None,
    package_registry: dict[str, list[dict[str, Any]]] | None = None,
    defines: Sequence[str] | None = None,
    rule_runner_inst: Any = None,
    symbol_rule_runner_inst: Any = None,
    module_ports: dict[str, list[dict[str, Any]]] | None = None,
    width_inputs: WidthInputs | None = None,
    hash_cache: Any = None,
) -> WorkerResult:
    _parse_file = get_override("parse_file", parse_file)
    _file_uses_default_nettype_none = get_override(
        "file_uses_default_nettype_none", file_uses_default_nettype_none
    )

    tree = call_parse_file(_parse_file, path, include_dirs=include_dirs, defines=defines)
    header_dependencies = extract_header_dependencies(
        tree, hash_file=hash_cache.sha256 if hash_cache is not None else None
    )
    parse_errors = extract_parse_diagnostics(tree, path)
    if parse_errors:
        return WorkerResult(
            diagnostics=parse_errors,
            modules=[],
            primitives=[],
            module_references=[],
            instantiation_edges=[],
            instantiations=[],
            header_dependencies=header_dependencies,
        )

    width_record = None
    if width_inputs is not None and width_inputs.skipped:
        width_record = WIDTH_RECORD_SKIPPED
    elif width_inputs is not None:
        try:
            width_record = file_width_record(path, width_inputs, include_dirs, list(defines) if defines else None)
        except (OSError, RuntimeError):
            width_record = None  # the estimator answers every width

    return lint_single_tree(
        file_name=path,
        tree=tree,
        rule_selection=rule_selection,
        package_registry=package_registry,
        default_nettype_none=_file_uses_default_nettype_none(path),
        header_dependencies=header_dependencies,
        rule_runner_inst=rule_runner_inst,
        symbol_rule_runner_inst=symbol_rule_runner_inst,
        module_ports=module_ports,
        width_record=width_record,
        collect_width_sites=width_inputs is not None and width_inputs.collect_sites,
        collect_shift_sites=width_inputs is not None and width_inputs.collect_sites,
        collect_case_sites=width_inputs is not None and width_inputs.collect_sites,
        collect_comparison_sites=width_inputs is not None and width_inputs.collect_sites,
    )


def run_workers(
    paths: list[Path],
    jobs: int,
    rule_selection: RuleSelection | None,
    include_dirs: list[str] | None = None,
    package_registry: dict[str, list[dict[str, Any]]] | None = None,
    defines: Sequence[str] | None = None,
    rule_runner_inst: Any = None,
    symbol_rule_runner_inst: Any = None,
    module_ports: dict[str, list[dict[str, Any]]] | None = None,
    width_inputs: WidthInputs | None = None,
    hash_cache: Any = None,
) -> list[WorkerResult]:
    ordered_paths = [str(path) for path in paths]

    if jobs == 1 or rule_runner_inst is not None or symbol_rule_runner_inst is not None:
        return [
            _lint_single_file(
                path,
                rule_selection,
                include_dirs,
                package_registry,
                defines,
                rule_runner_inst=rule_runner_inst,
                symbol_rule_runner_inst=symbol_rule_runner_inst,
                module_ports=module_ports,
                width_inputs=width_inputs,
                hash_cache=hash_cache,
            )
            for path in ordered_paths
        ]

    try:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            return list(
                pool.map(
                    _lint_single_file,
                    ordered_paths,
                    [rule_selection] * len(ordered_paths),
                    [include_dirs] * len(ordered_paths),
                    [package_registry] * len(ordered_paths),
                    [defines] * len(ordered_paths),
                    [None] * len(ordered_paths),
                    [None] * len(ordered_paths),
                    [module_ports] * len(ordered_paths),
                    [width_inputs] * len(ordered_paths),
                )
            )
    except (OSError, PermissionError):
        return [
            _lint_single_file(
                path,
                rule_selection,
                include_dirs,
                package_registry,
                defines,
                module_ports=module_ports,
                width_inputs=width_inputs,
                hash_cache=hash_cache,
            )
            for path in ordered_paths
        ]


def worker_result_from_payload(payload: dict[str, Any]) -> WorkerResult:
    return WorkerResult(
        diagnostics=list(payload.get("diagnostics", [])),
        modules=list(payload.get("modules", [])),
        primitives=list(payload.get("primitives", [])),
        module_references=list(payload.get("module_references", [])),
        instantiation_edges=list(payload.get("instantiation_edges", [])),
        instantiations=[
            InstanceRecord.from_dict(inst) if isinstance(inst, dict) else inst
            for inst in payload.get("instantiations", [])
        ],
        header_dependencies=list(payload.get("header_dependencies", [])),
        truncations=list(payload.get("truncations", [])),
        width_sites=list(payload.get("width_sites", [])),
    )


def warn_store_unavailable(store_path: Path, exc: Exception) -> None:
    print(
        f"warning: analysis store {store_path} is unusable ({exc}); continuing without the cache",
        file=sys.stderr,
    )
