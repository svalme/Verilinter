"""Meta-test keeping the default-parameter constant evaluator out of the rules that judge widths, signs and constants.

`analysis/expressions/constant_evaluation.py` folds an expression using the default value of each parameter. That is
right for structural questions about the default design (write regions, generate branches and loops, loop bounds,
parameter overrides). It is wrong for a rule about a width, a sign, a constant value or a case item, which asks the
elaborated design of each instance; calling the evaluator there brings back an estimate that can disagree with the
compiler.

Only the modules below import it. The first group are the structural callers that stay. The second group are the
estimators and the port connection rules that the port connection migration deletes; the group only shrinks, and the
test fails when a listed module stops importing the evaluator, so the entry is removed in the same change.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.meta

SRC_ROOT = Path(__file__).resolve().parents[2] / "src" / "pkg"
EVALUATOR = "constant_evaluation"

STRUCTURAL_CALLERS = {
    "analysis/assignments/write_regions.py",
    "analysis/structures/generate_branches.py",
    "analysis/structures/generate_loops.py",
    "analysis/structures/loop_variables.py",
    "analysis/structures/loops.py",
    "handlers/hierarchy_instantiation/parameter_override_extractor.py",
}

TO_BE_DELETED_WITH_THE_PORT_CONNECTION_MIGRATION = {
    "analysis/expressions/declarator_widths.py",
    "analysis/expressions/select_widths.py",
    "analysis/expressions/type_widths.py",
    "analysis/expressions/width_estimators.py",
    "resolvers/instance_ports.py",
    "rules/connection_analysis.py",
    "rules/width_and_signedness/operand.py",
}


def _imports_evaluator(path: Path) -> bool:
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom):
            if EVALUATOR in (node.module or "").split(".") or any(alias.name == EVALUATOR for alias in node.names):
                return True
        elif isinstance(node, ast.Import):
            if any(EVALUATOR in alias.name.split(".") for alias in node.names):
                return True
    return False


def _importers() -> set[str]:
    return {
        path.relative_to(SRC_ROOT).as_posix()
        for path in SRC_ROOT.rglob("*.py")
        if path.name != EVALUATOR + ".py" and _imports_evaluator(path)
    }


def test_only_the_listed_modules_import_the_constant_evaluator() -> None:
    unlisted = _importers() - STRUCTURAL_CALLERS - TO_BE_DELETED_WITH_THE_PORT_CONNECTION_MIGRATION
    assert not unlisted, (
        "constant_evaluation.py is a Stage 1 structural helper; a width, sign, constant or case-item rule asks the "
        "elaborated design instead:\n" + "\n".join(sorted(unlisted))
    )


def test_every_listed_module_still_imports_the_constant_evaluator() -> None:
    stale = (STRUCTURAL_CALLERS | TO_BE_DELETED_WITH_THE_PORT_CONNECTION_MIGRATION) - _importers()
    assert not stale, "Remove from the list, the module no longer imports the evaluator:\n" + "\n".join(sorted(stale))
