"""The per-file workers: parse, walk and rule runs for one file, in-process or in a process pool, and the result record each returns."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence
from ..parser.parse import extract_header_dependencies, extract_parse_diagnostics, spelled_file_name
from .parts import DEFAULT_PARTS, PipelineParts
from ..parser.traversal.traversal_guard import collect_truncations
from ..rules.register_rules import rule_runner, symbol_rule_runner
from ..analysis.assignments.width_sites import WidthSiteFamily
from ..analysis.generate.arm_answers import ArmAnswers
from ..vocabulary.generate.shape import ShapeAnswer
from .module_extents import module_extents
from .arm_collector import GenerateArmCollector
from .site_collector import WidthSiteCollector
from .site_families import ALL_FAMILIES
from ..vocabulary.findings.rule_selection import RuleSelection
from ..semantic.models import InstanceRecord
from ..resolvers.instance_effects import apply_instance_port_effects, release_walk_state
from ..semantic.module_registry import seed_cross_file_module_ports
from ..semantic.package_registry import seed_cross_file_packages
from ..semantic.symbol_serialization import symbol_to_dict
from ..semantic.symbol_table import SymbolTable
from ..walk.context import Context
from ..handlers.register_handlers import dispatch
import inspect
import sys
from collections.abc import Mapping
from ..source_keys.generate_arm import GenerateArm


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
    # for each arm of each generate construct of the file, `[arm, whether the default parameter values elaborate it]` (`arm_collector.py`)
    generate_arm_defaults: list[list[Any]] = field(default_factory=list)
    # each module of the file: its lines, type parameters and parameter defaults (`elaboration/combos/extents.py`)
    module_extents: list[dict[str, Any]] = field(default_factory=list)
    file_name: str = ""  # the file as the parser spells it, as the findings of the file do; empty in a result stored before it was kept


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
    site_families: frozenset[WidthSiteFamily] = frozenset(),
    parts: PipelineParts = DEFAULT_PARTS,
    arm_elaborated: Mapping[GenerateArm, bool] | None = None,
    shape: ShapeAnswer | None = None,
) -> WorkerResult:
    _rule_runner = rule_runner_inst or rule_runner
    _symbol_rule_runner = symbol_rule_runner_inst or symbol_rule_runner

    symbol_table = SymbolTable()
    symbol_table.shape = shape
    ctx = Context(scope=symbol_table.global_scope)
    walker = parts.walker(dispatch)
    ast_diagnostics: list[dict[str, Any]] = []

    site_collector = WidthSiteCollector(site_families) if site_families else None
    arm_collector = GenerateArmCollector()
    if arm_elaborated:
        symbol_table.arm_answers = ArmAnswers(tree.sourceManager, dict(arm_elaborated))

    def on_node(vnode: object, node_ctx: object) -> None:
        ast_diagnostics.extend(_rule_runner.check(vnode, node_ctx, rule_selection))
        if site_collector is not None:
            site_collector.observe(vnode, node_ctx)
        arm_collector.observe(vnode, node_ctx)

    symbol_table.set_current_file(file_name)
    symbol_table.set_current_file_default_nettype_none(default_nettype_none)
    seed_cross_file_packages(symbol_table, package_registry, file_name)
    seed_cross_file_module_ports(symbol_table, module_ports, file_name)

    truncations: list[dict[str, Any]] = []
    with collect_truncations(file_name=file_name, tree=tree) as trunc_events:
        walker.walk(tree.root, tree, ctx, symbol_table, on_node=on_node)
        apply_instance_port_effects(symbol_table, {**arm_collector.defaults, **arm_elaborated} if arm_elaborated else None)
        release_walk_state(symbol_table)
        diagnostics = ast_diagnostics + _symbol_rule_runner.run(symbol_table, rule_selection)
        truncations = [e.to_dict() for e in trunc_events]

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
        generate_arm_defaults=arm_collector.payloads(),
        module_extents=module_extents(tree, symbol_table.modules),
        file_name=spelled_file_name(tree, file_name),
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
    collect_sites: bool = False,
    hash_cache: Any = None,
    parts: PipelineParts = DEFAULT_PARTS,
    arm_elaborated: Mapping[GenerateArm, bool] | None = None,
    shape: ShapeAnswer | None = None,
) -> WorkerResult:
    tree = call_parse_file(parts.parse_file, path, include_dirs=include_dirs, defines=defines)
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

    return lint_single_tree(
        file_name=path,
        tree=tree,
        rule_selection=rule_selection,
        package_registry=package_registry,
        default_nettype_none=parts.file_uses_default_nettype_none(path),
        header_dependencies=header_dependencies,
        rule_runner_inst=rule_runner_inst,
        symbol_rule_runner_inst=symbol_rule_runner_inst,
        module_ports=module_ports,
        site_families=ALL_FAMILIES if collect_sites else frozenset(),
        parts=parts,
        arm_elaborated=arm_elaborated,
        shape=shape,
    )


def _lint_in_pool(
    path: str,
    rule_selection: RuleSelection | None,
    include_dirs: list[str] | None,
    package_registry: dict[str, list[dict[str, Any]]] | None,
    defines: Sequence[str] | None,
    module_ports: dict[str, list[dict[str, Any]]] | None,
    collect_sites: bool,
    arm_elaborated: Mapping[GenerateArm, bool] | None,
    shape: ShapeAnswer | None,
) -> WorkerResult:
    """The call a pool worker makes: the default runners and parts, so only plain data crosses the process boundary."""
    return _lint_single_file(
        path,
        rule_selection,
        include_dirs,
        package_registry,
        defines,
        module_ports=module_ports,
        collect_sites=collect_sites,
        arm_elaborated=arm_elaborated,
        shape=shape,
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
    collect_sites: bool = False,
    hash_cache: Any = None,
    parts: PipelineParts = DEFAULT_PARTS,
    arm_elaborated: Sequence[Mapping[GenerateArm, bool] | None] | None = None,
    shapes: Sequence[ShapeAnswer | None] | None = None,
) -> list[WorkerResult]:
    """One result for each path, in order. `arm_elaborated` holds, for each path, the arms the compilation elaborated or did not
    where that differs from the default parameter values (None for a file that needs no change); see `arm_pass.py`. `shapes` holds,
    for each path, the parameter values of one module to walk it under, or None; see `shape_pass.py`."""
    ordered_paths = [str(path) for path in paths]
    arms_of = list(arm_elaborated) if arm_elaborated is not None else [None] * len(ordered_paths)
    shapes_of = list(shapes) if shapes is not None else [None] * len(ordered_paths)

    if jobs == 1 or rule_runner_inst is not None or symbol_rule_runner_inst is not None or parts != DEFAULT_PARTS:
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
                collect_sites=collect_sites,
                hash_cache=hash_cache,
                parts=parts,
                arm_elaborated=arms,
                shape=shape,
            )
            for path, arms, shape in zip(ordered_paths, arms_of, shapes_of, strict=True)
        ]

    try:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            return list(
                pool.map(
                    _lint_in_pool,
                    ordered_paths,
                    [rule_selection] * len(ordered_paths),
                    [include_dirs] * len(ordered_paths),
                    [package_registry] * len(ordered_paths),
                    [defines] * len(ordered_paths),
                    [module_ports] * len(ordered_paths),
                    [collect_sites] * len(ordered_paths),
                    arms_of,
                    shapes_of,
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
                collect_sites=collect_sites,
                hash_cache=hash_cache,
                arm_elaborated=arms,
                shape=shape,
            )
            for path, arms, shape in zip(ordered_paths, arms_of, shapes_of, strict=True)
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
        generate_arm_defaults=list(payload.get("generate_arm_defaults", [])),
        module_extents=list(payload.get("module_extents", [])),
        file_name=str(payload.get("file_name", "")),
    )


def warn_store_unavailable(store_path: Path, exc: Exception) -> None:
    print(
        f"warning: analysis store {store_path} is unusable ({exc}); continuing without the cache",
        file=sys.stderr,
    )
