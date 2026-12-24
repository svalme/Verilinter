"""The two sequential pre-scans that run before any per-file worker: the package registry and the module ports (`PIPELINE_REGISTER.md`)."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from collections.abc import Mapping
from typing import Any, Sequence
from ..analysis_store import FileHashCache, file_sha256
from ..parser.parse import extract_header_dependencies, extract_parse_diagnostics, tree_has_package_declaration
from .parts import DEFAULT_PARTS, PipelineParts
from ..parser.syntax import instantiated_module_names, module_ports_in_file
from ..store.keys import MODULE_PORT_SCAN_FINGERPRINT, PACKAGE_SCAN_FINGERPRINT
from ..source_keys.generate_arm import GenerateArm, arm_payload
from ..vocabulary.generate.shape import ShapeAnswer
from ..semantic.models.port_direction import stored_port_direction
from ..semantic.module_registry import fingerprint_module_ports, record_module_ports
from ..semantic.package_registry import fingerprint_package_registry, record_packages_from_symbol_table
from ..semantic.symbol_table import SymbolTable
from ..walk.context import Context
from ..handlers.register_handlers import dispatch
from .workers import call_parse_file, warn_store_unavailable


def _file_may_declare_package(path: Path) -> bool:
    """Non-regex lexical prefilter so `scan_packages` avoids parsing files
    that contain no package keyword, preserving incremental cache hit assertions."""
    try:
        text = path.read_text(errors="ignore")
    except OSError:
        return False
    idx = 0
    kw = "package"
    kw_len = len(kw)
    while True:
        pos = text.find(kw, idx)
        if pos == -1:
            return False
        before_ok = (pos == 0) or not (text[pos - 1].isalnum() or text[pos - 1] in ("_", "$"))
        after_pos = pos + kw_len
        after_ok = (after_pos == len(text)) or not (text[after_pos].isalnum() or text[after_pos] in ("_", "$"))
        if before_ok and after_ok:
            return True
        idx = pos + kw_len


def scan_packages(
    paths: list[Path],
    include_dirs: list[str] | None = None,
    defines: Sequence[str] | None = None,
    store: Any = None,
    use_cache: bool = True,
    hash_cache: FileHashCache | None = None,
    parts: PipelineParts = DEFAULT_PARTS,
) -> dict[str, list[dict[str, Any]]]:
    """First pass over the corpus: find every `package ... endpackage`
    declaration and what it exports, before any per-file lint worker runs.

    NO_IMPLICIT_NET and friends resolve a package-qualified/wildcard-imported
    name during each file's OWN single-file walk (see identifier_name_handler.py),
    so package visibility has to be known before that walk starts -- unlike
    UNDEFINED_MODULE/DUPLICATE_MODULE, which reconcile module definitions
    across files only after every worker finishes (see
    `build_cross_file_symbol_table`).

    What a file exports depends on that file alone (its content, the headers it includes, the include directories and
    the defines), so with a `store` the result of a file is kept under its hash, as for the module ports, and an
    unchanged file is not parsed or walked again. A file that names no package, or does not parse, is kept as an
    empty result.
    """
    hash_file = hash_cache.sha256 if hash_cache is not None else file_sha256
    registry: dict[str, list[dict[str, Any]]] = {}
    for path in paths:
        if not _file_may_declare_package(path):
            continue
        key = {
            "file_path": str(path),
            "file_hash": hash_file(path) if store is not None else "",
            "rule_selection": None,
            "include_dirs": include_dirs,
            "package_registry_fingerprint": PACKAGE_SCAN_FINGERPRINT,
            "defines": list(defines) if defines is not None else None,
        }
        payload = (
            store.load_cached_worker_result(hash_cache=hash_cache, **key)
            if store is not None and use_cache
            else None
        )
        if payload is not None and isinstance(payload.get("packages"), dict):
            for name, entries in payload["packages"].items():
                registry.setdefault(name, []).extend(entries)
            continue
        tree = call_parse_file(parts.parse_file, str(path), include_dirs=include_dirs, defines=defines)
        file_registry: dict[str, list[dict[str, Any]]] = {}
        if not extract_parse_diagnostics(tree, str(path)) and tree_has_package_declaration(tree):
            symbol_table = SymbolTable()
            ctx = Context(scope=symbol_table.global_scope)
            walker = parts.walker(dispatch)
            symbol_table.set_current_file(str(path))
            symbol_table.set_current_file_default_nettype_none(parts.file_uses_default_nettype_none(path))
            walker.walk(tree.root, tree, ctx, symbol_table, on_node=_ignore_node)
            record_packages_from_symbol_table(str(path), symbol_table, file_registry)
        if store is not None:
            try:
                store.store_cached_worker_result(
                    worker_result={"packages": file_registry},
                    header_dependencies=extract_header_dependencies(tree, hash_file=hash_file),
                    **key,
                )
            except sqlite3.Error as exc:
                warn_store_unavailable(store.path, exc)
        for name, entries in file_registry.items():
            registry.setdefault(name, []).extend(entries)
    return registry


def _ignore_node(_vnode: object, _ctx: object) -> None:
    pass


def scan_packages_from_trees(
    file_inputs: Sequence[tuple[str, Any]],
    default_nettype_none_by_file: dict[str, bool] | None = None,
    parts: PipelineParts = DEFAULT_PARTS,
) -> dict[str, list[dict[str, Any]]]:
    registry: dict[str, list[dict[str, Any]]] = {}
    for file_name, tree in file_inputs:
        symbol_table = SymbolTable()
        ctx = Context(scope=symbol_table.global_scope)
        walker = parts.walker(dispatch)
        symbol_table.set_current_file(file_name)
        symbol_table.set_current_file_default_nettype_none(
            (default_nettype_none_by_file or {}).get(file_name, False)
        )
        walker.walk(tree.root, tree, ctx, symbol_table, on_node=_ignore_node)
        record_packages_from_symbol_table(file_name, symbol_table, registry)
    return registry


def scan_module_ports(
    paths: list[Path],
    include_dirs: list[str] | None = None,
    defines: Sequence[str] | None = None,
    store: Any = None,
    use_cache: bool = True,
    hash_cache: FileHashCache | None = None,
    parts: PipelineParts = DEFAULT_PARTS,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[str]]]:
    """First pass over the corpus: record the ports of every module and the modules each file instantiates,
    from the syntax alone, so a file's own walk knows the port directions of the modules it instantiates
    (see `apply_instance_port_effects`). A file's result is kept in the analysis store under its hash, so an
    unchanged file is not parsed again. Returns the port registry and the instantiated modules per file."""
    hash_file = hash_cache.sha256 if hash_cache is not None else file_sha256
    registry: dict[str, list[dict[str, Any]]] = {}
    children_by_path: dict[str, list[str]] = {}
    for path in paths:
        key = {
            "file_path": str(path),
            "file_hash": hash_file(path) if store is not None else "",
            "rule_selection": None,
            "include_dirs": include_dirs,
            "package_registry_fingerprint": MODULE_PORT_SCAN_FINGERPRINT,
            "defines": list(defines) if defines is not None else None,
        }
        payload = (
            store.load_cached_worker_result(hash_cache=hash_cache, **key)
            if store is not None and use_cache
            else None
        )
        if payload is not None and isinstance(payload.get("module_ports"), dict):
            ports_by_module = {
                name: [(port, stored_port_direction(direction)) for port, direction in ports]
                for name, ports in payload["module_ports"].items()
            }
            children = [str(name) for name in payload.get("instantiated", [])]
        else:
            tree = call_parse_file(parts.parse_file, str(path), include_dirs=include_dirs, defines=defines)
            if extract_parse_diagnostics(tree, str(path)):
                continue
            ports_by_module = module_ports_in_file(tree)
            children = instantiated_module_names(tree)
            if store is not None:
                try:
                    store.store_cached_worker_result(
                        worker_result={
                            "module_ports": {n: [list(p) for p in ps] for n, ps in ports_by_module.items()},
                            "instantiated": children,
                        },
                        header_dependencies=extract_header_dependencies(tree, hash_file=hash_file),
                        **key,
                    )
                except sqlite3.Error as exc:
                    warn_store_unavailable(store.path, exc)
        record_module_ports(str(path), ports_by_module, registry)
        children_by_path[str(path)] = children
    return registry, children_by_path


def scan_module_ports_from_trees(file_inputs: Sequence[tuple[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    registry: dict[str, list[dict[str, Any]]] = {}
    for file_name, tree in file_inputs:
        record_module_ports(file_name, module_ports_in_file(tree), registry)
    return registry


def file_fingerprint(
    package_registry: dict[str, list[dict[str, Any]]] | None,
    module_ports: dict[str, list[dict[str, Any]]] | None,
    instantiated: list[str],
    width_inputs: object | None = None,
    arm_elaborated: Mapping[GenerateArm, bool] | None = None,
    shape: ShapeAnswer | None = None,
) -> str | None:
    """The cache-key fingerprint of what a file's walk reads from the other files: every package, and the
    ports of the modules the file instantiates. `width_inputs` names what the file's width record reads besides
    the file (the package files by content and the slang version), or is None when the run builds no record.
    `arm_elaborated` is the answer of the compilation for the generate arms of the file's instances where it differs from the default
    parameter values (`arm_pass.py`); it is empty or None for a file that needs none, and then the fingerprint is what it was
    without it. `shape` is the module and parameter values the file is walked under (`shape_pass.py`); it is a fifth part of the key,
    present only for a walk under a shape."""

    packages = fingerprint_package_registry(package_registry) if package_registry else None
    ports = fingerprint_module_ports({name: module_ports[name] for name in instantiated if name in (module_ports or {})})
    if arm_elaborated or shape is not None:
        arms = sorted(json.dumps([arm_payload(arm), elaborated]) for arm, elaborated in (arm_elaborated or {}).items())
        if shape is not None:
            return json.dumps([packages, ports, width_inputs, arms, [shape.module, [list(pair) for pair in shape.values]]])
        return json.dumps([packages, ports, width_inputs, arms])
    if packages is None and ports is None and width_inputs is None:
        return None
    if width_inputs is None:
        return json.dumps([packages, ports])
    return json.dumps([packages, ports, width_inputs])
