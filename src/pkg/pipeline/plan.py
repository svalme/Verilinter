"""Pipeline run planning: input file discovery, rule selection normalization, and width-record planning."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..analysis_store import FileHashCache
from .prescans import file_fingerprint
from ..source_keys.generate_arm import GenerateArm
from ..vocabulary.generate.shape import ShapeAnswer
from ..rules.profiles import rule_selection_for_profile
from ..rules.records_needed import assignment_judgments_needed
from ..vocabulary.findings.rule_selection import RuleSelection
from ..vocabulary.findings.profile import RuleProfile
from ..vocabulary.runs.analysis_need import AnalysisNeed


@dataclass(frozen=True)
class WidthPlan:
    """Resolved per-file and whole-set elaboration width configuration for one analysis run."""

    width_key: list[Any] | None
    judge_assignments: bool = False
    judgments_skipped: bool = False
    report_limit: bool = False  # the run asks for the analysis limits report, so the set is walked even with no site to judge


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
    elaborated_widths: bool,
    needs: frozenset[AnalysisNeed] = frozenset(),
) -> WidthPlan:
    """Decide which whole-set records and judgments an analysis needs for the active selection and the `needs` the caller adds.

    A run that judges sites has the judgments already. A run that asks only for the limits report has no site to judge, but the
    set is still walked for it."""
    report_limit = elaborated_widths and AnalysisNeed.ANALYSIS_LIMITS in needs
    judge_assignments = elaborated_widths and (
        report_limit
        or assignment_judgments_needed(resolved_selection, rule_runner_inst, symbol_rule_runner_inst, module_rule_runner_inst)
    )
    # a stored result that holds the sites differs from one that does not
    width_key = ["assignment_sites", 10] if judge_assignments else None  # form 2 names a package-qualified name as one name; form 3 adds the macro body place; form 4 adds the shape without signedness casts; form 5 adds the shift sites; form 6 adds the case sites; form 7 adds the comparison sites; form 8 adds the index sites; form 9 adds the port connection sites; form 10 adds their capacity shape
    return WidthPlan(
        width_key=width_key,
        judge_assignments=judge_assignments,
        judgments_skipped=elaborated_widths and not judge_assignments,
        report_limit=report_limit,
    )


def make_registry_fingerprint(
    package_registry: dict[str, list[dict[str, Any]]],
    module_ports: dict[str, list[dict[str, Any]]],
    instantiated_by_path: dict[str, list[str]],
    width_key: list[Any] | None,
) -> Callable[..., str | None]:
    """Build the per-path cache fingerprint callback combining pre-scan registries and width inputs. Called with a file's
    `arm_elaborated` (`arm_pass.py`), it gives the fingerprint of that file's result under it."""
    def fingerprint_for(
        path: Path, arm_elaborated: Mapping[GenerateArm, bool] | None = None, shape: ShapeAnswer | None = None
    ) -> str | None:
        return file_fingerprint(
            package_registry, module_ports, instantiated_by_path.get(str(path), []), width_key, arm_elaborated, shape
        )

    return fingerprint_for
