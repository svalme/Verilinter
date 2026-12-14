"""Every loop that can walk a structure is on one table, with the reason it ends.

A walk needs a reason it ends, and a literal counter that changes a result is not one. A check that passes any loop
whose test mentions `depth`, `count`, `len(`, `<` or `>` accepts exactly that counter, so the reason is written down
instead. Each `while` loop and each `for ... in range(...)`
loop of `src/pkg` is listed with the text of its header, how many such loops the file has, and one reason:

- `STRUCTURE`: the loop follows a chain or a stream that has an end (parents to the root, tokens to the end of the
  file, a conversion unwrapped until the expression is not one), with no counter.
- `VISITED_ONCE`: each node is taken once through a visited set (`VisitedOnce`, or a set of identities), so a repeat
  ends the loop, and a node is held while it is in the set.
- `WORKLIST`: an explicit stack or queue that empties; each item is pushed from an item that was popped.
- `FIXPOINT`: rounds that stop when a round changes nothing; the number of rounds is bounded by a quantity of the
  input (the names declared), not by a literal.
- `SCALAR`: a loop over text, numbers, a version or a retry count, not over a tree or a graph.
- `LIMIT`: a fixed number of rounds that ends the work with no answer when it is reached. This is the one reason that
  is not a reason the loop ends, so each such row is named below with why it stays, and none is added for convenience.

A loop that is not listed fails here, whatever its test says. A second loop with the same header in a file raises the
count and fails until it is listed. A row with no loop fails too, so the table cannot keep a loop that was removed."""
from __future__ import annotations

import ast
from collections import Counter
from enum import StrEnum
from pathlib import Path

import pytest

pytestmark = pytest.mark.meta

SRC_PKG_DIR = Path(__file__).resolve().parents[2] / "src" / "pkg"


class Reason(StrEnum):
    STRUCTURE = "structure"
    VISITED_ONCE = "visited-once"
    WORKLIST = "worklist"
    FIXPOINT = "fixpoint"
    SCALAR = "scalar"
    LIMIT = "limit"


# (file, loop header) -> (why it ends, how many loops of the file have exactly that header)
LOOPS: dict[tuple[str, str], tuple[Reason, int]] = {
    ('analysis/assignments/assignment_records.py', "while kind_of(raw) == SCOPED_NAME_KIND and kind_of(getattr(raw, 'separator', None)) == DOT_TOKEN_KIND and seen.first_time(raw)"): (Reason.VISITED_ONCE, 1),
    ('analysis/assignments/assignment_records.py', 'while pending'): (Reason.WORKLIST, 1),
    ('analysis/assignments/latch.py', 'while seen.first_time(child)'): (Reason.VISITED_ONCE, 1),
    ('analysis/assignments/real_number_conversions.py', "while i < len(s) and (s[i].isdigit() or s[i] == '.')"): (Reason.SCALAR, 1),
    ('analysis/assignments/temporaries.py', 'while pending'): (Reason.WORKLIST, 1),
    ('analysis/assignments/temporaries.py', 'while current is not None and seen.first_time(current)'): (Reason.VISITED_ONCE, 2),
    ('analysis/assignments/temporaries.py', 'while current is not None and current is not block and seen.first_time(current)'): (Reason.VISITED_ONCE, 1),
    ('analysis/assignments/width_capacity.py', 'while isinstance(pending, BinaryShape) and pending.op in ops'): (Reason.STRUCTURE, 1),
    ('analysis/assignments/width_capacity.py', 'while isinstance(pending, ConditionalShape)'): (Reason.STRUCTURE, 1),
    ('analysis/assignments/write_regions.py', 'while seen.first_time(node)'): (Reason.VISITED_ONCE, 1),
    ('analysis/expressions/constant_evaluation.py', 'while kind_of(curr) == CONDITIONAL_EXPRESSION_KIND and seen.first_time(curr)'): (Reason.VISITED_ONCE, 1),
    ('analysis/expressions/constant_evaluation.py', 'while kind_of(curr) == kind and seen.first_time(curr)'): (Reason.VISITED_ONCE, 1),
    ('analysis/expressions/symbol_resolution.py', 'while current is not None and id(current) not in seen'): (Reason.VISITED_ONCE, 1),
    ('analysis/expressions/width_estimators.py', 'while kind_of(curr) == CONDITIONAL_EXPRESSION_KIND and seen.first_time(curr)'): (Reason.VISITED_ONCE, 2),
    ('analysis/expressions/width_estimators.py', 'while kind_of(curr) == ELEMENT_SELECT_EXPRESSION_KIND and seen.first_time(curr)'): (Reason.VISITED_ONCE, 1),
    ('analysis/expressions/width_estimators.py', 'while kind_of(curr) in target_kinds and seen.first_time(curr)'): (Reason.VISITED_ONCE, 1),
    ('analysis/expressions/width_estimators.py', 'while kind_of(curr) in ADD_SUBTRACT_EXPRESSION_KINDS and seen.first_time(curr)'): (Reason.VISITED_ONCE, 1),
    ('analysis/expressions/width_estimators.py', 'while kind_of(curr) == MULTIPLY_EXPRESSION_KIND and seen.first_time(curr)'): (Reason.VISITED_ONCE, 1),
    ('analysis/structures/fsm.py', 'while seen.first_time(child)'): (Reason.VISITED_ONCE, 1),
    ('analysis/structures/generate_loops.py', 'for range(_MAX_ITERATIONS)'): (Reason.LIMIT, 1),
    ('analysis/structures/loop_variables.py', 'while pending'): (Reason.WORKLIST, 1),
    ('analysis/structures/loop_variables.py', 'while node is not None and seen.first_time(node)'): (Reason.VISITED_ONCE, 1),
    ('analysis/structures/loops.py', 'while scope is not None and seen.first_time(scope)'): (Reason.VISITED_ONCE, 1),
    ('analysis/structures/loops.py', 'while pending'): (Reason.WORKLIST, 1),
    ('analysis/structures/subroutines.py', 'while check_node is not None and check_node is not arg_node and seen.first_time(check_node)'): (Reason.VISITED_ONCE, 1),
    ('analysis/structures/subroutines.py', 'while scope is not None and formals is None'): (Reason.STRUCTURE, 2),
    ('analysis/structures/subroutines.py', "while getattr(root, 'parent', None) is not None and seen.first_time(root)"): (Reason.VISITED_ONCE, 2),
    ('analysis/structures/subroutines.py', 'while container is not None and kind_of(container) not in (MODULE_DECLARATION_KIND, PACKAGE_DECLARATION_KIND)'): (Reason.STRUCTURE, 1),
    ('classifiers/assignment_triggers.py', 'while stmt is not None and kind_of(stmt) != EXPRESSION_STATEMENT_KIND and seen.first_time(stmt)'): (Reason.VISITED_ONCE, 1),
    ('classifiers/reset_polarity.py', 'while kind_of(expr) in _NEGATION_KINDS and seen.first_time(expr)'): (Reason.VISITED_ONCE, 1),
    ('classifiers/reset_polarity.py', 'while pending'): (Reason.WORKLIST, 1),
    ('elaboration/constants/declaration.py', 'while pending'): (Reason.WORKLIST, 1),
    ('elaboration/constants/generate_conditions.py', 'while pending'): (Reason.STRUCTURE, 1),
    ('elaboration/parameter_invariance.py', 'for range(len(dependencies) + 1)'): (Reason.FIXPOINT, 1),
    ('elaboration/parameter_invariance.py', 'for range(bound)'): (Reason.FIXPOINT, 1),
    ('elaboration/parameter_invariance.py', 'for range(len(derived) + 1)'): (Reason.FIXPOINT, 1),
    # an item is queued again only when the set of names it carries grows, and the names are finite
    ('elaboration/parameter_invariance.py', 'while queue'): (Reason.FIXPOINT, 1),
    # a syntax tree has no cycle, and each node is queued from its parent once
    ('elaboration/limit_effects.py', 'while pending'): (Reason.WORKLIST, 1),
    # follows the element type of an array type down to a type that is not an array
    ('elaboration/combo_recorder.py', 'while parts'): (Reason.STRUCTURE, 1),
    ('elaboration/combo_recorder.py', 'while current.kind == sl.SymbolKind.PackedArrayType'): (Reason.STRUCTURE, 1),
    ('elaboration/combo_recorder.py', 'while current is not None and current.kind == sl.SymbolKind.InstanceArray'): (Reason.STRUCTURE, 1),
    # climbs from the instance path of an error to the instance that holds it, one name of the path at a time
    ('elaboration/port_bindings.py', 'while node is not None and node.kind == sl.ExpressionKind.Conversion and (node.conversionKind != _EXPLICIT_CONVERSION)'): (Reason.STRUCTURE, 1),
    ('elaboration/width_walker.py', 'while path and path not in where'): (Reason.STRUCTURE, 1),
    # tries every assignment of the wildcard bits of one item (at most twelve of them) against a range
    ('analysis/case_coverage/case_items_judgment.py', 'for range(1 << len(free))'): (Reason.STRUCTURE, 1),
    # a worklist of the nodes under an expression; a node reached twice (a cycle) is skipped
    ('parser/_syntax_queries/procedural/syntax_walks.py', 'while pending'): (Reason.VISITED_ONCE, 1),
    ('elaboration/interface_profile.py', 'for range(len(node))'): (Reason.STRUCTURE, 1),
    ('elaboration/width_walker.py', 'while array_type is not None and array_type.kind == sl.SymbolKind.FixedSizeUnpackedArrayType'): (Reason.STRUCTURE, 1),
    ('elaboration/width_walker.py', 'while pending'): (Reason.WORKLIST, 1),
    ('parser/_syntax_queries/access.py', 'while isinstance(current, SyntaxNode) and seen.first_time(current)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/access.py', 'while current is not None and seen.first_time(current)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/access.py', 'while pending'): (Reason.WORKLIST, 1),
    ('parser/_syntax_queries/assignment_expression_position.py', 'while isinstance(node, SyntaxNode) and seen.first_time(node)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/expressions/operand_shapes.py', 'while expr is not None and seen.first_time(expr)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/expressions/operand_shapes.py', 'while True'): (Reason.VISITED_ONCE, 2),
    ('parser/_syntax_queries/generate/blocks.py', 'while kind_of(scope) == GENERATE_REGION_KIND and seen.first_time(scope)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/generate/blocks.py', 'while seen.first_time(node)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/implicit_net_positions.py', 'while isinstance(parent, SyntaxNode) and seen.first_time(parent)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/literals.py', 'while parent is not None and seen.first_time(parent)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/literals.py', 'while ancestor is not None and seen.first_time(ancestor)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/node_chain.py', 'while above is not None and seen.first_time(above)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/package_scoping.py', 'while seen.first_time(node)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/procedural/blocks.py', 'while kind_of(current) == SCOPED_NAME_KIND and seen.first_time(current)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/procedural/blocks.py', "while kind_of(getattr(current, 'parent', None)) == SCOPED_NAME_KIND and seen.first_time(current)"): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/procedural/branches.py', 'while stack'): (Reason.WORKLIST, 1),
    ('parser/_syntax_queries/procedural/sensitivity_and_reset.py', 'while is_conditional_statement(curr) and seen.first_time(curr)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/shapes.py', 'while kind_of(curr) == ELEMENT_SELECT_EXPRESSION_KIND and seen.first_time(curr)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/shared.py', 'while pending'): (Reason.WORKLIST, 1),
    ('parser/_syntax_queries/shared.py', 'while sm.isMacroArgLoc(position) and seen.first_time(position)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/shared.py', 'while sm.isMacroLoc(use) and seen.first_time(use)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/structural_name_predicates.py', 'while node is not None and kind_of(node) == SCOPED_NAME_KIND and seen.first_time(node)'): (Reason.VISITED_ONCE, 1),
    ('parser/_syntax_queries/unique_priority_chain.py', 'while isinstance(node, SyntaxNode) and seen.first_time(node)'): (Reason.VISITED_ONCE, 1),
    ('parser/parse.py', 'while tok is not None and kind_of(tok) != end_of_file'): (Reason.STRUCTURE, 1),
    ('source_keys/keys.py', 'while manager.isMacroLoc(location)'): (Reason.STRUCTURE, 2),
    ('parser/traversal/iterative_recursion.py', 'while True'): (Reason.WORKLIST, 1),
    ('parser/traversal/preorder.py', 'while pending'): (Reason.WORKLIST, 1),
    ('parser/traversal/traversal_guard.py', 'while stack'): (Reason.WORKLIST, 1),
    ('combos_incremental.py', 'while queue'): (Reason.WORKLIST, 1),
    ('combos_incremental.py', 'for range(1, depth_of(old) + 1)'): (Reason.STRUCTURE, 1),
    ('prescans.py', 'while True'): (Reason.SCALAR, 1),
    ('resolvers/hierarchical_resolver.py', 'while scope is not None and seen.first_time(scope)'): (Reason.VISITED_ONCE, 1),
    ('resolvers/hierarchical_resolver.py', 'while pending'): (Reason.WORKLIST, 1),
    ('rules/combinational_logic/combinational_loop.py', 'while pending'): (Reason.WORKLIST, 1),
    ('rules/combinational_logic/read_before_write_rule.py', 'while scope is not None'): (Reason.STRUCTURE, 1),
    ('rules/combinational_logic/read_before_write_rule.py', 'while changed'): (Reason.FIXPOINT, 1),
    ('rules/combinational_logic/read_before_write_rule.py', 'for range(len(read_sig) + 1)'): (Reason.SCALAR, 1),
    ('rules/connectivity_and_hierarchy/circular_module_instantiation.py', 'while pending'): (Reason.WORKLIST, 1),
    ('rules/arrays_and_indexing/index_site_collection.py', 'while pending'): (Reason.WORKLIST, 2),
    ('semantic/models/instance_record.py', 'while True'): (Reason.WORKLIST, 1),
    ('semantic/scope.py', 'while current is not None and current not in seen'): (Reason.VISITED_ONCE, 1),
    ('semantic/symbol_table.py', 'while pending'): (Reason.WORKLIST, 1),
    ('store/connection.py', 'for range(_WAL_RETRY_ATTEMPTS)'): (Reason.SCALAR, 1),
    ('store/schema.py', 'while version != SCHEMA_VERSION'): (Reason.SCALAR, 1),
    ('walk/context.py', 'while node is not None and node._vnode is not None and (id(node) not in seen)'): (Reason.VISITED_ONCE, 5),
    ('walk/walker.py', 'while frames'): (Reason.WORKLIST, 1),
}

# The loops whose end is a literal number of rounds, and why each stays.
LIMIT_LOOPS = {
    # a generate loop past this many iterations is not evaluated and its bindings are unknown; no test reaches the number
    ("analysis/structures/generate_loops.py", "for range(_MAX_ITERATIONS)"),
}


def loop_headers(source: str) -> Counter[str]:
    """The header of every `while` loop and every `for ... in range(...)` loop of a module, with how many times each is written."""
    found: Counter[str] = Counter()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.While):
            found["while " + ast.unparse(node.test)] += 1
        elif (
            isinstance(node, ast.For)
            and isinstance(node.iter, ast.Call)
            and isinstance(node.iter.func, ast.Name)
            and node.iter.func.id == "range"
        ):
            found["for " + ast.unparse(node.iter)] += 1
    return found


def loop_problems(found: dict[str, Counter[str]], table: dict[tuple[str, str], tuple[Reason, int]]) -> list[str]:
    """What differs between the loops found, by file, and the table: unlisted, listed with another count, or gone."""
    problems: list[str] = []
    for file, headers in sorted(found.items()):
        for header, count in sorted(headers.items()):
            row = table.get((file, header))
            if row is None:
                problems.append(f"{file}: `{header}` is not listed (found {count})")
            elif row[1] != count:
                problems.append(f"{file}: `{header}` is listed {row[1]} time(s), found {count}")
    for file, header in sorted(table):
        if header not in found.get(file, Counter()):
            problems.append(f"{file}: `{header}` is listed but no such loop exists")
    return problems


def _loops_of_the_package() -> dict[str, Counter[str]]:
    found: dict[str, Counter[str]] = {}
    for path in sorted(SRC_PKG_DIR.rglob("*.py")):
        headers = loop_headers(path.read_text(encoding="utf-8"))
        if headers:
            found[path.relative_to(SRC_PKG_DIR).as_posix()] = headers
    return found


def test_every_loop_of_the_package_is_listed_with_the_reason_it_ends() -> None:
    problems = loop_problems(_loops_of_the_package(), LOOPS)

    assert not problems, (
        "The loops of src/pkg changed. Say why the new loop ends (structure, visited-once, worklist, fixpoint or "
        "scalar) in LOOPS; a test that mentions `depth`, `count`, `len(`, `<` or `>` is not a reason. A number of "
        "rounds that stops the work with no answer is a limit that changes results: do not add it.\n  "
        + "\n  ".join(problems)
    )


def test_the_loops_that_end_at_a_fixed_number_of_rounds_are_the_documented_ones() -> None:
    listed = {key for key, (reason, _count) in LOOPS.items() if reason is Reason.LIMIT}

    assert listed == LIMIT_LOOPS


def test_a_loop_that_counts_is_not_a_reason_to_pass() -> None:
    source = "def walk(node):\n    n = 0\n    while n < 64:\n        n += 1\n"

    assert loop_problems({"a.py": loop_headers(source)}, {}) == ["a.py: `while n < 64` is not listed (found 1)"]


def test_a_loop_over_a_fixed_range_is_found() -> None:
    source = "def walk(node):\n    for _ in range(8):\n        node = node.parent\n"

    assert loop_problems({"a.py": loop_headers(source)}, {}) == ["a.py: `for range(8)` is not listed (found 1)"]


def test_a_loop_over_the_items_of_a_collection_is_not_a_loop_of_the_table() -> None:
    source = "def walk(items):\n    for item in items:\n        pass\n    for index in range(len(items)):\n        pass\n" "    return [i for i in range(3)]\n"

    assert loop_headers(source) == Counter({"for range(len(items))": 1})


def test_a_listed_loop_passes_and_a_second_one_with_the_same_header_is_counted() -> None:
    one = "def walk(node):\n    pending = [node]\n    while pending:\n        pending.pop()\n"
    two = one + "def other(node):\n    pending = [node]\n    while pending:\n        pending.pop()\n"
    table = {("a.py", "while pending"): (Reason.WORKLIST, 1)}

    assert loop_problems({"a.py": loop_headers(one)}, table) == []
    assert loop_problems({"a.py": loop_headers(two)}, table) == ["a.py: `while pending` is listed 1 time(s), found 2"]


def test_a_listed_loop_that_was_removed_is_reported() -> None:
    table = {("a.py", "while pending"): (Reason.WORKLIST, 1)}

    assert loop_problems({}, table) == ["a.py: `while pending` is listed but no such loop exists"]
