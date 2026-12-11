"""Pipeline run planning: input file discovery, rule selection normalization, and width-record planning."""
from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .analysis_store import FileHashCache
from .elaboration.file_width_record import WidthInputs
from .prescans import file_fingerprint
from .rules.profiles import rule_selection_for_profile
from .rules.records_needed import assignment_judgments_needed, records_needed
from .vocabulary.findings.rule_selection import RuleSelection
from .store.keys import pyslang_version
from .vocabulary.findings.profile import RuleProfile


@dataclass(frozen=True)
class WidthPlan:
    """Resolved per-file and whole-set elaboration width configuration for one analysis run."""

    width_inputs: WidthInputs | None
    width_key: list[Any] | None
    build_connection_widths: bool
    connection_widths_skipped: bool
    judge_assignments: bool = False
    judgments_skipped: bool = False


def collect_paths(raw: list[str], exclude: list[str] | None = None) -> list[Path]:
    """Discover `.v`/`.sv` files from a mix of directory and file arguments,
    dropping duplicates and, when `exclude` is given, any candidate matching
    one of those glob patterns.

    Patterns match via `PurePath.match`, which matches from the right end of
    the path -- a single-component pattern (`*_tb.v`) matches any file with
    that name regardless of directory, and a multi-component one
    (`dhrystone/*`) matches anything under a directory with that name,
    without needing a wildcard on both sides. Applied uniformly to both
    directory-discovered files and explicitly named file arguments, so
    behavior doesn't depend on which form a given path arrived in.
    """
    exclude_patterns = exclude or []
    paths: list[Path] = []
    seen: set[Path] = set()
    for r in raw:
        p = Path(r)
        if p.is_dir():
            candidates = [*sorted(p.rglob("*.v")), *sorted(p.rglob("*.sv"))]
        else:
            candidates = [p]

        for candidate in candidates:
            if any(candidate.match(pattern) for pattern in exclude_patterns):
                continue
            resolved = candidate.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            paths.append(candidate)
    return paths


def build_rule_selection(
    rule_selection: RuleSelection | None,
    rule_profile: RuleProfile | str | None,
) -> RuleSelection | None:
    if rule_selection is not None and rule_profile is not None:
        raise ValueError("pass either rule_selection or rule_profile, not both")

    if rule_selection is not None:
        return rule_selection

    if rule_profile is None:
        return None

    selection = rule_selection_for_profile(rule_profile)
    return None if selection == RuleSelection() else selection


def validate_path_inputs(paths: list[Path], jobs: int) -> None:
    if jobs < 1:
        raise ValueError(f"jobs must be >= 1, got {jobs}")
    for path in paths:
        if not path.exists():
            raise FileNotFoundError(f"file not found: {path}")


def plan_width_records(
    *,
    resolved_selection: RuleSelection | None,
    rule_runner_inst: Any,
    symbol_rule_runner_inst: Any,
    module_rule_runner_inst: Any,
    report_kind: str | None,
    elaborated_widths: bool,
    package_registry: dict[str, list[dict[str, Any]]],
    hash_cache: FileHashCache,
) -> WidthPlan:
    """Decide which width records are needed for the active selection and build their cache inputs."""
    # The records are built only when an enabled rule declares that it reads them (`needs_file_widths`,
    # `needs_connection_widths`); the default selection enables every rule and so builds both. A run that leaves a
    # record out puts a sentinel in its place, so a rule that reads it without declaring it stops the analysis.
    need_file_widths, need_connection_widths = records_needed(
        resolved_selection,
        rule_runner_inst,
        symbol_rule_runner_inst,
        module_rule_runner_inst,
        report_kind,
    )
    build_file_widths = elaborated_widths and need_file_widths
    build_connection_widths = elaborated_widths and need_connection_widths
    judge_assignments = elaborated_widths and assignment_judgments_needed(
        resolved_selection, rule_runner_inst, symbol_rule_runner_inst, module_rule_runner_inst
    )

    # The files a file's width record compiles with the file: every package file, by content.
    width_packages = (
        tuple(
            (package_file, hash_cache.sha256(Path(package_file)))
            for package_file in sorted({entry["file"] for entries in package_registry.values() for entry in entries})
        )
        if build_file_widths
        else None
    )
    width_inputs = (
        WidthInputs(width_packages, uuid.uuid4().hex, collect_sites=judge_assignments)
        if width_packages is not None
        else (WidthInputs((), uuid.uuid4().hex, skipped=True, collect_sites=judge_assignments) if elaborated_widths else None)
    )
    width_key = [pyslang_version(), [list(item) for item in width_packages]] if width_packages is not None else None
    if judge_assignments:
        # a stored result that holds the sites differs from one that does not
        width_key = [*(width_key or []), "assignment_sites", 7]  # form 2 names a package-qualified name as one name; form 3 adds the macro body place; form 4 adds the shape without signedness casts; form 5 adds the shift sites; form 6 adds the case sites; form 7 adds the comparison sites
    return WidthPlan(
        width_inputs=width_inputs,
        width_key=width_key,
        build_connection_widths=build_connection_widths,
        connection_widths_skipped=elaborated_widths and not build_connection_widths,
        judge_assignments=judge_assignments,
        judgments_skipped=elaborated_widths and not judge_assignments,
    )


def make_registry_fingerprint(
    package_registry: dict[str, list[dict[str, Any]]],
    module_ports: dict[str, list[dict[str, Any]]],
    instantiated_by_path: dict[str, list[str]],
    width_key: list[Any] | None,
) -> Callable[[Path], str | None]:
    """Build the per-path cache fingerprint callback combining pre-scan registries and width inputs."""
    def fingerprint_for(path: Path) -> str | None:
        return file_fingerprint(package_registry, module_ports, instantiated_by_path.get(str(path), []), width_key)

    return fingerprint_for
