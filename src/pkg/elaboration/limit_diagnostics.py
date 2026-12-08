"""Diagnostic formatting for modules that exceed the elaboration parameter-assignment body cap."""
from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from ..vocabulary.findings.category import RuleCategory
from ..vocabulary.findings.severity import Severity
from . import width_walker
from .elaborated_widths import _normal_path

ELABORATION_LIMIT_CODE = "ELABORATION_LIMIT"


def limit_diagnostics(record: object, file_name: str | Path) -> list[dict]:
    """A warning for each module declared in `file_name` that has more distinct parameter assignments than the
    walk covered. The widths recorded for its expressions come from the assignments walked."""
    limited = record.limited_modules
    if not limited:
        return []
    path = _normal_path(file_name)
    max_bodies = width_walker._MAX_BODIES_PER_MODULE
    return [
        {
            "code": ELABORATION_LIMIT_CODE,
            "message": (
                f"Module '{name}' has more than {max_bodies} distinct parameter assignments; the widths "
                "recorded inside it come from the first assignments walked and may be incomplete; width checks that depend "
                "on those widths are skipped there and in modules that take parameter values from it"
            ),
            "file": str(file_name),
            "line": line,
            "col": column,
            "severity": Severity.WARNING,
            "category": RuleCategory.SYNTAX_AND_STRUCTURE,
        }
        for name, module_path, line, column in sorted(limited)
        if module_path == path
    ]


def whole_set_limit_diagnostics(record: object, file_names: Iterable[str | Path], reported: Iterable[dict]) -> list[dict]:
    """The `ELABORATION_LIMIT` warnings of the whole-set record for the analysed files, leaving out a module that a
    warning in `reported` (the per-file records' own) already names. The two records walk different sets of
    modules: a module instantiated with many parameter values from another file reaches the cap only in the whole set."""
    already = {(_normal_path(d["file"]), d["line"], d["col"]) for d in reported if d.get("code") == ELABORATION_LIMIT_CODE}
    return [
        diagnostic
        for file_name in file_names
        for diagnostic in limit_diagnostics(record, file_name)
        if (_normal_path(diagnostic["file"]), diagnostic["line"], diagnostic["col"]) not in already
    ]
