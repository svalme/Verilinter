"""Every place that can recurse or loop over a hierarchy is on a list, so a new one is added on purpose.

Two kinds of source are listed:
1. `while` loops, per file with their count (a walk of parents, children or a worklist).
2. Files that walk slang's elaborated hierarchy (the instance tree of the design under lint), which an
   endless recursion in the design makes arbitrarily deep.

A new source in a file that is not listed, or more sources than listed, fails here. Add the source to the
list below in the same change, give it a stated bound, and cover it with a test that reaches the bound.
The direct self-recursive functions and the existence of a bound on each loop are checked in
`test_recursion_and_depth_hygiene.py`."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.meta

SRC_PKG_DIR = Path(__file__).resolve().parents[2] / "src" / "pkg"

# file -> number of `while` loops
WHILE_LOOPS_BY_FILE = {
    "parser/_syntax_queries/access.py": 2,
    "parser/_syntax_queries/assignment_expression_position.py": 1,
    "parser/_syntax_queries/assignment_records.py": 2,
    "parser/_syntax_queries/expressions/constant_evaluation.py": 2,
    "parser/_syntax_queries/expressions/operand_shapes.py": 5,
    "parser/_syntax_queries/expressions/symbol_resolution.py": 1,
    "parser/_syntax_queries/expressions/width_estimators.py": 6,
    "parser/_syntax_queries/fsm.py": 1,
    "parser/_syntax_queries/generate/blocks.py": 3,
    "parser/_syntax_queries/generate/loops.py": 1,
    "parser/_syntax_queries/implicit_net_positions.py": 1,
    "parser/_syntax_queries/literals.py": 2,
    "parser/_syntax_queries/unique_priority_chain.py": 1,
    "parser/_syntax_queries/loop_variables.py": 2,
    "parser/_syntax_queries/conditional_shapes.py": 1,
    "parser/_syntax_queries/loops.py": 2,
    "parser/_syntax_queries/package_scoping.py": 1,
    "parser/_syntax_queries/procedural/blocks.py": 3,
    "classifiers/reset_polarity.py": 2,
    "parser/_syntax_queries/procedural/branches.py": 2,
    "classifiers/assignment_triggers.py": 1,
    "parser/_syntax_queries/procedural/sensitivity_and_reset.py": 1,
    "parser/_syntax_queries/procedural/temporaries.py": 4,
    "parser/_syntax_queries/real_number_conversions.py": 1,
    "parser/_syntax_queries/shapes.py": 1,
    "parser/_syntax_queries/shared.py": 3,
    "parser/_syntax_queries/structural_name_predicates.py": 2,
    "parser/_syntax_queries/subroutines.py": 7,
    "parser/_syntax_queries/system_tasks.py": 1,
    "parser/_syntax_queries/write_regions.py": 1,
    "parser/elaboration/elaborated_widths.py": 2,
    "parser/traversal/iterative_recursion.py": 1,
    "parser/parse.py": 1,
    "parser/traversal/preorder.py": 1,
    "parser/traversal/traversal_guard.py": 1,
    "prescans.py": 1,
    "rules/combinational_logic/combinational_loop.py": 1,
    "parser/_syntax_queries/procedural/latch.py": 1,
    "rules/combinational_logic/read_before_write_rule.py": 2,
    "rules/connectivity_and_hierarchy/circular_module_instantiation.py": 1,
    "rules/width_and_signedness/no_assignment_width_mismatch.py": 2,
    "resolvers/hierarchical_resolver.py": 2,
    "semantic/scope.py": 1,
    "semantic/symbol_table.py": 1,
    "store/schema.py": 1,
    "walk/context.py": 5,
    "walk/walker.py": 1,
}

# Files that walk the elaborated instance hierarchy, by the slang names that start such a walk.
ELABORATED_WALK_MARKERS = ("topInstances", "getRoot(", "SymbolKind.InstanceArray", "SymbolKind.GenerateBlock")
ELABORATED_WALK_FILES = {
    "parser/elaboration/elaborated_widths.py",
    "parser/elaboration/recursion_check.py",
}


def _relative(path: Path) -> str:
    return path.relative_to(SRC_PKG_DIR).as_posix()


def _python_files() -> list[Path]:
    return sorted(SRC_PKG_DIR.rglob("*.py"))


def test_while_loops_are_on_the_list() -> None:
    found: dict[str, int] = {}
    for path in _python_files():
        count = sum(isinstance(node, ast.While) for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))))
        if count:
            found[_relative(path)] = count

    unlisted = {file: count for file, count in found.items() if file not in WHILE_LOOPS_BY_FILE}
    changed = {
        file: (WHILE_LOOPS_BY_FILE[file], count)
        for file, count in found.items()
        if file in WHILE_LOOPS_BY_FILE and WHILE_LOOPS_BY_FILE[file] != count
    }
    gone = sorted(file for file in WHILE_LOOPS_BY_FILE if file not in found)
    assert not unlisted and not changed and not gone, (
        "The `while` loops of src/pkg changed. A loop that walks parents, children or a worklist is a recursion "
        "source: give it a stated bound and a test that reaches the bound, then update WHILE_LOOPS_BY_FILE.\n"
        f"  in files not listed: {unlisted}\n  count changed (listed, found): {changed}\n  listed but without loops: {gone}"
    )


def test_walks_of_the_elaborated_hierarchy_are_on_the_list() -> None:
    found = {
        _relative(path)
        for path in _python_files()
        if any(marker in path.read_text(encoding="utf-8") for marker in ELABORATED_WALK_MARKERS)
    }

    assert found == ELABORATED_WALK_FILES, (
        "The files that walk slang's elaborated hierarchy changed. An endless recursion in the design makes "
        "such a walk arbitrarily deep: bound it at slang's instance depth limit, cover it with an endless-"
        "hierarchy test, then update ELABORATED_WALK_FILES.\n"
        f"  found but not listed: {sorted(found - ELABORATED_WALK_FILES)}\n"
        f"  listed but not found: {sorted(ELABORATED_WALK_FILES - found)}"
    )


def test_the_connection_walk_stops_at_the_instance_depth_limit() -> None:
    source = (SRC_PKG_DIR / "parser" / "elaboration" / "elaborated_widths.py").read_text(encoding="utf-8")

    assert "_MAX_INSTANCE_DEPTH = sl.CompilationOptions().maxInstanceDepth" in source
    assert "depth >= _MAX_INSTANCE_DEPTH" in source
