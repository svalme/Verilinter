"""Meta-test keeping lint rules from reading syntax structure themselves.

A rule applies policy to facts (a classification, a record, a resolver, a query that answers one question); it
does not walk the tree, test node kinds or follow parents. A rule that does is a second place where a question
can get its own answer, which is how one idea (what a reset is) ended up with five definitions.

The files below are the ones that still read syntax structure. The set can only shrink: a new rule that needs a
syntax question asks a query or a classifier in `parser/_syntax_queries/`, and a file that stops reading syntax
is removed from the list (the test fails when the list names a file that no longer does).

A rule reads syntax structure when it imports a node-kind constant (`*_KIND`, `*_KINDS`), `SyntaxNode`, a walker
(`preorder`, `iterative`, `VisitedOnce`), or reads `.kind`, `.parent` or `.children`, or `getattr`s a syntax field.
Calling a helper such as `is_case_statement(node)` does not count: a node-kind test is vocabulary.
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.meta

RULES_ROOT = Path(__file__).resolve().parents[2] / "src" / "pkg" / "rules"
SKIP = {"__init__.py", "base_rule.py", "rule_runner.py", "register_rules.py"}

READS_SYNTAX_STRUCTURE = {
    "combinational_logic/no_incomplete_sensitivity_list.py",
    "combinational_logic/no_self_assignment.py",
    "combinational_logic/read_before_write_rule.py",
    "connectivity_and_hierarchy/drivers/no_input_port_write.py",
    "connectivity_and_hierarchy/drivers/undriven_subroutine_output.py",
    "connectivity_and_hierarchy/drivers/undriven_tristate_signal.py",
    "naming_and_style/port_direction_suffix.py",
    "simulation_vs_synthesis/procedural/procedural_assignment_to_initialized_variable.py",
    "unused_and_dead_code/no_unused_parameter.py",
    "unused_and_dead_code/unused_variable_rule.py",
    "width_and_signedness/no_assignment_width_mismatch.py",
    "width_and_signedness/operand.py",
}

_SYNTAX_NAMES = {"SyntaxNode", "preorder", "iterative", "VisitedOnce"}
_SYNTAX_ATTRIBUTES = {"kind", "parent", "children"}
_SYNTAX_FIELDS = {"kind", "parent", "statement", "expr", "left", "right", "predicate", "items", "members"}


def _reads_syntax_structure(tree: ast.AST) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name.endswith(("_KIND", "_KINDS")) or alias.name in _SYNTAX_NAMES:
                    return True
        elif isinstance(node, ast.Attribute) and node.attr in _SYNTAX_ATTRIBUTES:
            return True
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "getattr"
            and len(node.args) >= 2
            and isinstance(node.args[1], ast.Constant)
            and node.args[1].value in _SYNTAX_FIELDS
        ):
            return True
    return False


def _rules_reading_syntax_structure() -> set[str]:
    found: set[str] = set()
    for path in RULES_ROOT.rglob("*.py"):
        if path.name not in SKIP and _reads_syntax_structure(ast.parse(path.read_text(encoding="utf-8"))):
            found.add(path.relative_to(RULES_ROOT).as_posix())
    return found


def test_rules_that_read_syntax_structure_are_the_listed_ones() -> None:
    found = _rules_reading_syntax_structure()

    assert found - READS_SYNTAX_STRUCTURE == set(), "a rule reads syntax structure: ask a query or a classifier instead"
    assert READS_SYNTAX_STRUCTURE - found == set(), "remove from READS_SYNTAX_STRUCTURE: the rule no longer reads syntax"


def test_no_rule_imports_another_rule() -> None:
    """A shared question belongs in a query; a rule importing a module that defines another rule couples the two."""
    rule_modules = {
        path.stem
        for path in RULES_ROOT.rglob("*.py")
        if path.name not in SKIP and "rule_runner.register" in path.read_text(encoding="utf-8")
    }
    offenders: dict[str, set[str]] = {}
    for path in RULES_ROOT.rglob("*.py"):
        if path.name in SKIP:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module and node.level >= 1:
                imported = node.module.split(".")[-1]
                if imported in rule_modules and imported != path.stem:
                    offenders.setdefault(path.relative_to(RULES_ROOT).as_posix(), set()).add(node.module)

    assert offenders == {}
