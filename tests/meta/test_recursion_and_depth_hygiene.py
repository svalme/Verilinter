"""Meta-tests ensuring static AST recursion safety and traversal depth hygiene.

Uses Python's standard `ast` module to statically inspect all source files under `src/pkg/`:
1. Verifies that every recursive function or method is strictly guarded by either:
   - one of the guard decorators `@guarded_traversal`, `@guarded_generator` (from `src.pkg.parser.traversal.traversal_guard`)
     or `@iterative` (from `src.pkg.parser.traversal.iterative_recursion`), matched by exact name, OR
   - An explicit `depth` parameter (e.g. `depth: int = 0`) coupled with a depth guard check (`depth >= ...`).
2. Verifies that AST ancestor, child, and scope `while` loops include explicit bounded iteration
   or depth limits (`depth < ...`, `iteration < ...`).
3. Prevents any future pull request or rule implementation from introducing un-guarded recursion
   or unbounded tree/graph traversal loops.
"""
from __future__ import annotations

import ast
from pathlib import Path
from typing import NamedTuple

import pytest

pytestmark = pytest.mark.meta

SRC_PKG_DIR = Path(__file__).resolve().parents[2] / "src" / "pkg"


class RecursiveFunctionRecord(NamedTuple):
    file: str
    line: int
    name: str
    has_guard_decorator: bool
    has_depth_guard: bool


def _is_call_to_func(call_node: ast.Call, func_name: str, in_class: bool) -> bool:
    """Checks whether an AST Call node targets `func_name` or `self.func_name`."""
    if isinstance(call_node.func, ast.Name) and call_node.func.id == func_name:
        return True
    if in_class and isinstance(call_node.func, ast.Attribute) and call_node.func.attr == func_name:
        if isinstance(call_node.func.value, ast.Name) and call_node.func.value.id in ("self", "cls"):
            return True
    return False


GUARD_DECORATORS = frozenset({"guarded_traversal", "guarded_generator", "iterative"})


def _is_descend_call(call_node: ast.Call, func_name: str, in_class: bool) -> bool:
    """Checks whether `call_node` is `fn.descend(...)` or `self.fn.descend(...)`, how an `@iterative` query recurses."""
    func = call_node.func
    if not (isinstance(func, ast.Attribute) and func.attr == "descend"):
        return False
    target = func.value
    if isinstance(target, ast.Name):
        return target.id == func_name
    return (
        in_class
        and isinstance(target, ast.Attribute)
        and target.attr == func_name
        and isinstance(target.value, ast.Name)
        and target.value.id in ("self", "cls")
    )


def _find_imported_symbols(tree: ast.AST) -> set[str]:
    """Collects all explicitly imported symbol names in the module to avoid false recursion positives."""
    imported = set()
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                imported.add(alias.asname or alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.asname or alias.name)
    return imported


def _has_depth_check(fn_node: ast.FunctionDef | ast.AsyncFunctionDef, depth_arg_name: str) -> bool:
    """Checks whether the function body contains a comparison or condition on the depth argument."""
    for node in ast.walk(fn_node):
        if isinstance(node, ast.Compare):
            unparsed = ast.unparse(node).lower()
            if depth_arg_name.lower() in unparsed:
                return True
        elif isinstance(node, ast.If):
            unparsed = ast.unparse(node.test).lower()
            if depth_arg_name.lower() in unparsed:
                return True
    return False


class FunctionVisitor(ast.NodeVisitor):
    def __init__(self, imported_names: set[str], rel_path: str) -> None:
        self.imported_names = imported_names
        self.rel_path = rel_path
        self.records: list[RecursiveFunctionRecord] = []
        self.class_stack: list[str] = []

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.class_stack.append(node.name)
        self.generic_visit(node)
        self.class_stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._check_fn(node)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._check_fn(node)
        self.generic_visit(node)

    def _check_fn(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        fn_name = node.name
        in_class = bool(self.class_stack)

        # If a method shares a name with an imported function (e.g. identifier_name),
        # calls to identifier_name(...) are external calls, not self-recursion.
        if in_class and fn_name in self.imported_names:
            calls_self = any(
                isinstance(inner, ast.Call)
                and isinstance(inner.func, ast.Attribute)
                and inner.func.attr == fn_name
                and isinstance(inner.func.value, ast.Name)
                and inner.func.value.id in ("self", "cls")
                for inner in ast.walk(node)
                if inner is not node
            )
        else:
            calls_self = any(
                isinstance(inner, ast.Call) and _is_call_to_func(inner, fn_name, in_class)
                for inner in ast.walk(node)
                if inner is not node
            )

        calls_self = calls_self or any(
            isinstance(inner, ast.Call) and _is_descend_call(inner, fn_name, in_class)
            for inner in ast.walk(node)
            if inner is not node
        )
        if not calls_self:
            return

        # Check for guard decorators
        decorator_names: list[str] = []
        for dec in node.decorator_list:
            if isinstance(dec, ast.Name):
                decorator_names.append(dec.id)
            elif isinstance(dec, ast.Call):
                if isinstance(dec.func, ast.Name):
                    decorator_names.append(dec.func.id)
                elif isinstance(dec.func, ast.Attribute):
                    decorator_names.append(dec.func.attr)

        has_guard_decorator = any(d in GUARD_DECORATORS for d in decorator_names)

        # Check for depth parameter and check in body
        depth_args = [a.arg for a in node.args.args if "depth" in a.arg.lower()]
        has_depth_guard = False
        if depth_args:
            has_depth_guard = any(_has_depth_check(node, d_arg) for d_arg in depth_args)

        self.records.append(
            RecursiveFunctionRecord(
                file=self.rel_path,
                line=node.lineno,
                name=fn_name,
                has_guard_decorator=has_guard_decorator,
                has_depth_guard=has_depth_guard,
            )
        )


def _inspect_functions_in_tree(tree: ast.AST, rel_path: str) -> list[RecursiveFunctionRecord]:
    """Scans an AST tree for recursive functions and evaluates their safety guards."""
    imported_names = _find_imported_symbols(tree)
    visitor = FunctionVisitor(imported_names, rel_path)
    visitor.visit(tree)
    return visitor.records


def test_all_recursive_functions_are_guarded() -> None:
    """Verifies every recursive function in `src/pkg/` is guarded against cycles and recursion depth."""
    violations: list[str] = []

    for py_file in sorted(SRC_PKG_DIR.rglob("*.py")):
        rel_path = str(py_file.relative_to(SRC_PKG_DIR))
        with open(py_file, "r", encoding="utf-8") as f:
            try:
                tree = ast.parse(f.read(), filename=str(py_file))
            except Exception as e:
                violations.append(f"{rel_path}: Failed to parse AST: {e}")
                continue

        records = _inspect_functions_in_tree(tree, rel_path)
        for rec in records:
            if not rec.has_guard_decorator and not rec.has_depth_guard:
                violations.append(
                    f"{rec.file}:{rec.line} - Recursive function `{rec.name}` lacks a safety guard! "
                    f"Must be decorated with `@iterative`, `@guarded_traversal` or `@guarded_generator`, or specify "
                    f"a bounded `depth` parameter (e.g. `depth: int = 0` with `depth >= MAX_DEPTH`)."
                )

    assert not violations, (
        f"Found {len(violations)} un-guarded recursive functions in src/pkg:\n"
        + "\n".join(f"  - {v}" for v in violations)
    )



def test_all_ast_traversal_while_loops_are_bounded() -> None:
    """Verifies that while loops in `src/pkg/` walking AST/graphs have explicit depth or iteration limits."""
    # Whitelist for non-AST scalar while loops
    ALLOWLIST_WHILE_LOOPS = {
        ("prescans.py", "True"),  # substring position search advancing pos = text.find()
        ("store/schema.py", "version != SCHEMA_VERSION"),  # SQLite schema step migration
        ("store\\schema.py", "version != SCHEMA_VERSION"),
        ("parser/traversal/traversal_guard.py", "stack"),  # Iterative stack DFS popping each step
        ("parser\\traversal_guard.py", "stack"),
        # loops that end because the structure ends or each item is visited once, with no counter
        ("semantic/scope.py", "current is not None and current not in seen"),  # scope chain to the root
        ("semantic\\scope.py", "current is not None and current not in seen"),
        ("semantic/symbol_table.py", "pending"),  # explicit stack, each scope searched once
        ("semantic/models/instance_record.py", "True"),  # explicit list of pending sequences; each part is read once, a repeat is cut
        ("semantic\\models\\instance_record.py", "True"),
        ("walk/walker.py", "frames"),  # explicit stack of frames, the walk of the whole syntax tree
        ("walk\\walker.py", "frames"),
        ("semantic\\symbol_table.py", "pending"),
        # loops that end because a chain reaches its root, a syntax tree is finite, a worklist empties or a repeated
        # node is met once; each is a row of the register's R3 and carries no counter
        ('parser/_syntax_queries/access.py', 'isinstance(current, SyntaxNode) and seen.first_time(current)'),
        ('parser/_syntax_queries/access.py', 'current is not None and seen.first_time(current)'),
        ('analysis/assignments/assignment_records.py', "kind_of(raw) == SCOPED_NAME_KIND and kind_of(getattr(raw, 'separator', None)) == DOT_TOKEN_KIND and seen.first_time(raw)"),
        ('analysis/assignments/assignment_records.py', 'pending'),
        ('parser/_syntax_queries/unique_priority_chain.py', 'isinstance(node, SyntaxNode) and seen.first_time(node)'),
        ('parser/_syntax_queries/assignment_expression_position.py', 'isinstance(node, SyntaxNode) and seen.first_time(node)'),
        ('parser/_syntax_queries/implicit_net_positions.py', 'isinstance(parent, SyntaxNode) and seen.first_time(parent)'),
        ('analysis/expressions/constant_evaluation.py', 'kind_of(curr) == CONDITIONAL_EXPRESSION_KIND and seen.first_time(curr)'),
        ('analysis/expressions/constant_evaluation.py', 'kind_of(curr) == kind and seen.first_time(curr)'),
        ('parser/_syntax_queries/expressions/operand_shapes.py', 'expr is not None and seen.first_time(expr)'),
        ('analysis/expressions/constant_evaluation.py', 'pending'),
        ('analysis/expressions/constant_evaluation.py', 'pending'),
        ('parser/_syntax_queries/expressions/operand_shapes.py', 'True'),
        ('parser/_syntax_queries/expressions/operand_shapes.py', 'True'),
        ('analysis/expressions/symbol_resolution.py', 'current is not None and id(current) not in seen'),
        ('analysis/expressions/width_estimators.py', 'kind_of(curr) == CONDITIONAL_EXPRESSION_KIND and seen.first_time(curr)'),
        ('analysis/expressions/width_estimators.py', 'kind_of(curr) == ELEMENT_SELECT_EXPRESSION_KIND and seen.first_time(curr)'),
        ('analysis/expressions/width_estimators.py', 'kind_of(curr) in target_kinds and seen.first_time(curr)'),
        ('analysis/expressions/width_estimators.py', 'kind_of(curr) in ADD_SUBTRACT_EXPRESSION_KINDS and seen.first_time(curr)'),
        ('analysis/expressions/width_estimators.py', 'kind_of(curr) == MULTIPLY_EXPRESSION_KIND and seen.first_time(curr)'),
        ('analysis/expressions/width_estimators.py', 'kind_of(curr) == CONDITIONAL_EXPRESSION_KIND and seen.first_time(curr)'),
        ('analysis/structures/fsm.py', 'seen.first_time(child)'),
        ('parser/_syntax_queries/generate/blocks.py', 'kind_of(scope) == GENERATE_REGION_KIND and seen.first_time(scope)'),
        ('parser/_syntax_queries/generate/blocks.py', 'seen.first_time(node)'),
        ('parser/_syntax_queries/node_chain.py', 'above is not None and seen.first_time(above)'),
        ('parser/_syntax_queries/literals.py', 'parent is not None and seen.first_time(parent)'),
        ('parser/_syntax_queries/literals.py', 'ancestor is not None and seen.first_time(ancestor)'),
        ('analysis/structures/loop_variables.py', 'pending'),
        ('analysis/structures/loop_variables.py', 'node is not None and seen.first_time(node)'),
        ('analysis/structures/loops.py', 'scope is not None and seen.first_time(scope)'),
        ('analysis/structures/loops.py', 'pending'),
        ('parser/_syntax_queries/package_scoping.py', 'seen.first_time(node)'),
        ('parser/_syntax_queries/access.py', 'pending'),  # iter_identifier_reads: an explicit stack of (node, depth)
        ('parser/_syntax_queries/procedural/blocks.py', 'kind_of(current) == SCOPED_NAME_KIND and seen.first_time(current)'),
        ('parser/_syntax_queries/procedural/blocks.py', "kind_of(getattr(current, 'parent', None)) == SCOPED_NAME_KIND and seen.first_time(current)"),
        ('classifiers/assignment_triggers.py', 'stmt is not None and kind_of(stmt) != EXPRESSION_STATEMENT_KIND and seen.first_time(stmt)'),
        ('parser/_syntax_queries/procedural/branches.py', 'stack'),
        ('classifiers/reset_polarity.py', 'kind_of(expr) in _NEGATION_KINDS and seen.first_time(expr)'),
        ('classifiers/reset_polarity.py', 'pending'),
        ('parser/_syntax_queries/procedural/sensitivity_and_reset.py', 'is_conditional_statement(curr) and seen.first_time(curr)'),
        ('parser/_syntax_queries/procedural/sensitivity_and_reset.py', 'is_conditional_statement(curr) and seen.first_time(curr)'),
        ('analysis/assignments/temporaries.py', 'pending'),
        ('analysis/assignments/temporaries.py', 'current is not None and seen.first_time(current)'),
        ('analysis/assignments/temporaries.py', 'current is not None and seen.first_time(current)'),
        ('analysis/assignments/temporaries.py', 'current is not None and current is not block and seen.first_time(current)'),
        ('parser/_syntax_queries/shapes.py', 'kind_of(curr) == ELEMENT_SELECT_EXPRESSION_KIND and seen.first_time(curr)'),
        ('parser/_syntax_queries/shared.py', 'pending'),
        ('parser/_syntax_queries/shared.py', 'sm.isMacroArgLoc(position) and seen.first_time(position)'),
        ('parser/_syntax_queries/shared.py', 'sm.isMacroLoc(use) and seen.first_time(use)'),
        ('parser/_syntax_queries/structural_name_predicates.py', 'node is not None and kind_of(node) == SCOPED_NAME_KIND and seen.first_time(node)'),
        ('analysis/structures/subroutines.py', 'check_node is not None and check_node is not arg_node and seen.first_time(check_node)'),
        ('analysis/structures/subroutines.py', 'scope is not None and formals is None'),
        ('analysis/structures/subroutines.py', "getattr(root, 'parent', None) is not None and seen.first_time(root)"),
        ('analysis/structures/subroutines.py', 'container is not None and kind_of(container) not in (MODULE_DECLARATION_KIND, PACKAGE_DECLARATION_KIND)'),
        ('analysis/structures/subroutines.py', 'scope is not None and formals is None'),
        ('analysis/structures/subroutines.py', "getattr(root, 'parent', None) is not None and seen.first_time(root)"),
        ('analysis/assignments/write_regions.py', 'seen.first_time(node)'),
        ('elaboration/width_walker.py', 'node is not None and node.kind == sl.ExpressionKind.Conversion and (node.conversionKind != _EXPLICIT_CONVERSION)'),
        ('elaboration/width_walker.py', 'pending'),
        ('parser/traversal/iterative_recursion.py', 'True'),
        ('parser/parse.py', 'tok is not None and kind_of(tok) != end_of_file'),
        ('parser/traversal/preorder.py', 'pending'),
        ('rules/combinational_logic/combinational_loop.py', 'pending'),
        ('analysis/assignments/latch.py', 'seen.first_time(child)'),
        ('rules/combinational_logic/read_before_write_rule.py', 'scope is not None'),
        ('rules/combinational_logic/read_before_write_rule.py', 'changed'),
        ('rules/connectivity_and_hierarchy/circular_module_instantiation.py', 'pending'),
        ('rules/width_and_signedness/no_assignment_width_mismatch.py', 'pending'),
        ('rules/width_and_signedness/no_assignment_width_mismatch.py', 'pending'),
        ('resolvers/hierarchical_resolver.py', 'scope is not None and seen.first_time(scope)'),
        ('resolvers/hierarchical_resolver.py', 'pending'),
        ('walk/context.py', 'node is not None and node._vnode is not None and (id(node) not in seen)'),
    }

    violations: list[str] = []

    for py_file in sorted(SRC_PKG_DIR.rglob("*.py")):
        rel_path = str(py_file.relative_to(SRC_PKG_DIR))
        with open(py_file, "r", encoding="utf-8") as f:
            try:
                tree = ast.parse(f.read(), filename=str(py_file))
            except Exception:
                continue

        for node in ast.walk(tree):
            if isinstance(node, ast.While):
                test_str = ast.unparse(node.test)
                if (rel_path, test_str) in ALLOWLIST_WHILE_LOOPS or (Path(rel_path).as_posix(), test_str) in ALLOWLIST_WHILE_LOOPS:
                    continue

                # Check if loop test condition contains bounding variables or comparisons
                has_bound = any(
                    marker in test_str.lower()
                    for marker in ("depth", "iter", "count", "len(", "<", ">")
                )
                if not has_bound:
                    violations.append(
                        f"{rel_path}:{node.lineno} - `while {test_str}` loop lacks an explicit depth/iteration bound!"
                    )

    assert not violations, (
        f"Found {len(violations)} un-bounded while loops in src/pkg:\n"
        + "\n".join(f"  - {v}" for v in violations)
    )


def test_meta_checker_detects_synthetic_unguarded_recursion() -> None:
    """Meta-validation: verifies that _inspect_functions_in_tree reliably flags unguarded recursions."""
    bad_code = """
def bad_walk(node):
    if node:
        bad_walk(node.left)
"""
    tree = ast.parse(bad_code)
    records = _inspect_functions_in_tree(tree, "synthetic.py")
    assert len(records) == 1
    assert records[0].name == "bad_walk"
    assert records[0].has_guard_decorator is False
    assert records[0].has_depth_guard is False

    good_guarded_code = """
@guarded_traversal(max_depth=64)
def good_walk(node):
    if node:
        good_walk(node.left)
"""
    tree_good = ast.parse(good_guarded_code)
    records_good = _inspect_functions_in_tree(tree_good, "synthetic.py")
    assert len(records_good) == 1
    assert records_good[0].has_guard_decorator is True

    good_depth_code = """
def good_depth_walk(node, depth: int = 0):
    if depth >= 64:
        return
    if node:
        good_depth_walk(node.left, depth + 1)
"""
    tree_depth = ast.parse(good_depth_code)
    records_depth = _inspect_functions_in_tree(tree_depth, "synthetic.py")
    assert len(records_depth) == 1
    assert records_depth[0].has_depth_guard is True


_ITERATIVE_QUERY = """
@iterative(node_arg="expr", default=None)
def width(expr):
    inner = yield width.descend(expr.left)
    return inner
"""


def _guard_flags(code: str) -> list[tuple[str, bool]]:
    return [(rec.name, rec.has_guard_decorator) for rec in _inspect_functions_in_tree(ast.parse(code), "synthetic.py")]


def test_meta_checker_accepts_an_iterative_query_that_recurses_through_descend() -> None:
    assert _guard_flags(_ITERATIVE_QUERY) == [("width", True)]


def test_meta_checker_flags_a_descend_call_on_a_function_without_the_iterative_decorator() -> None:
    undecorated = _ITERATIVE_QUERY.replace('@iterative(node_arg="expr", default=None)\n', "")

    assert "@iterative" not in undecorated
    assert _guard_flags(undecorated) == [("width", False)]


def test_meta_checker_follows_descend_on_a_method() -> None:
    method = """
class Resolver:
    @iterative(default=None)
    def resolve(self, expr):
        value = yield self.resolve.descend(expr.left)
        return value
"""
    undecorated = method.replace("    @iterative(default=None)\n", "")

    assert _guard_flags(method) == [("resolve", True)]
    assert "@iterative" not in undecorated
    assert _guard_flags(undecorated) == [("resolve", False)]


def test_meta_checker_needs_the_exact_name_of_a_guard_decorator() -> None:
    assert _guard_flags("@guarded_generator(max_depth=8)\ndef walk(node):\n    walk(node.left)\n") == [("walk", True)]
    assert _guard_flags("@unguarded\ndef walk(node):\n    walk(node.left)\n") == [("walk", False)]
    assert _guard_flags("@guarded_everything\ndef walk(node):\n    walk(node.left)\n") == [("walk", False)]
