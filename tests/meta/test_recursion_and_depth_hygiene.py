"""Meta-tests ensuring static AST recursion safety and traversal depth hygiene.

Uses Python's standard `ast` module to statically inspect all source files under `src/pkg/`:
1. Verifies that every recursive function or method is strictly guarded by either:
   - one of the guard decorators `@guarded_traversal`, `@guarded_generator` (from `src.pkg.parser.traversal.traversal_guard`)
     or `@iterative` (from `src.pkg.parser.traversal.iterative_recursion`), matched by exact name, OR
   - An explicit `depth` parameter (e.g. `depth: int = 0`) that the function compares (`depth >= ...`) and that every
     recursive call advances (`depth + 1`).
   Recursion is found through direct calls, `self`/`cls`/class-name/`type(self)` references, local aliases,
   `fn.descend(...)`, and cycles of several functions in one module.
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


GUARD_DECORATORS = frozenset({"guarded_traversal", "guarded_generator", "iterative"})

FunctionKey = tuple[str | None, str]  # (enclosing class or None, function name)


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


def _is_instance_or_class_handle(expr: ast.expr, class_name: str | None) -> bool:
    """`self`, `cls`, the enclosing class's own name, `type(self)` or `self.__class__`: ways to name the class."""
    if isinstance(expr, ast.Name):
        return expr.id in ("self", "cls") or (class_name is not None and expr.id == class_name)
    if isinstance(expr, ast.Call):
        return isinstance(expr.func, ast.Name) and expr.func.id == "type" and len(expr.args) == 1 and (
            isinstance(expr.args[0], ast.Name) and expr.args[0].id in ("self", "cls")
        )
    return isinstance(expr, ast.Attribute) and expr.attr == "__class__" and _is_instance_or_class_handle(expr.value, class_name)


def _local_aliases(fn_node: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, ast.expr]:
    """`alias = something` assignments in the body, so that `alias(...)` can be traced to what it names."""
    aliases: dict[str, ast.expr] = {}
    for inner in ast.walk(fn_node):
        if isinstance(inner, ast.Assign) and len(inner.targets) == 1 and isinstance(inner.targets[0], ast.Name):
            aliases[inner.targets[0].id] = inner.value
    return aliases


def _target_of(
    expr: ast.expr,
    class_name: str | None,
    known: set[FunctionKey],
    aliases: dict[str, ast.expr],
    imported: set[str],
) -> FunctionKey | None:
    """The function in this module that `expr` names, or None: `f`, `self.f`, `Cls.f`, `type(self).f` or a local alias."""
    for _ in range(4):  # an alias of an alias is followed a few steps, never open-ended
        if isinstance(expr, ast.Name) and expr.id in aliases:
            expr = aliases[expr.id]
        else:
            break
    if isinstance(expr, ast.Name):
        if (None, expr.id) in known:
            return (None, expr.id)
        # a method named like an imported function calls the import, not itself
        if class_name is not None and (class_name, expr.id) in known and expr.id not in imported:
            return (class_name, expr.id)
        return None
    if isinstance(expr, ast.Attribute) and _is_instance_or_class_handle(expr.value, class_name):
        return (class_name, expr.attr) if (class_name, expr.attr) in known else None
    return None


def _has_depth_check(fn_node: ast.FunctionDef | ast.AsyncFunctionDef, depth_arg_name: str) -> bool:
    """Checks whether the function compares the depth argument itself (not a name that merely contains it)."""
    for node in ast.walk(fn_node):
        if isinstance(node, ast.Compare):
            operands = [node.left, *node.comparators]
            if any(isinstance(operand, ast.Name) and operand.id == depth_arg_name for operand in operands):
                return True
    return False


def _advances_depth(call: ast.Call, depth_arg_name: str) -> bool:
    """A recursive call passes `depth + n` (any argument), so the depth the guard reads grows with the recursion."""
    values = [*call.args, *(keyword.value for keyword in call.keywords)]
    return any(
        isinstance(value, ast.BinOp)
        and isinstance(value.op, ast.Add)
        and any(isinstance(side, ast.Name) and side.id == depth_arg_name for side in (value.left, value.right))
        for value in values
    )


class _Collector(ast.NodeVisitor):
    def __init__(self) -> None:
        self.functions: list[tuple[FunctionKey, ast.FunctionDef | ast.AsyncFunctionDef]] = []
        self.class_stack: list[str] = []

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.class_stack.append(node.name)
        self.generic_visit(node)
        self.class_stack.pop()

    def _add(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self.functions.append(((self.class_stack[-1] if self.class_stack else None, node.name), node))
        self.generic_visit(node)

    visit_FunctionDef = _add
    visit_AsyncFunctionDef = _add


def _calls_to_known(
    key: FunctionKey,
    fn_node: ast.FunctionDef | ast.AsyncFunctionDef,
    known: set[FunctionKey],
    imported: set[str],
) -> list[tuple[ast.Call, FunctionKey]]:
    """Every call in the body (also `fn.descend(...)`, how an `@iterative` query recurses) and the function it reaches."""
    aliases = _local_aliases(fn_node)
    found: list[tuple[ast.Call, FunctionKey]] = []
    for inner in ast.walk(fn_node):
        if inner is fn_node or not isinstance(inner, ast.Call):
            continue
        func = inner.func
        if isinstance(func, ast.Attribute) and func.attr == "descend":
            target = _target_of(func.value, key[0], known, aliases, imported)
        else:
            target = _target_of(func, key[0], known, aliases, imported)
        if target is not None:
            found.append((inner, target))
    return found


def _functions_in_a_cycle(edges: dict[FunctionKey, set[FunctionKey]]) -> set[FunctionKey]:
    """The functions that can reach themselves through the calls: direct, mutual or longer recursion."""
    in_cycle: set[FunctionKey] = set()
    for start in edges:
        seen: set[FunctionKey] = set()
        pending = list(edges[start])
        while pending:
            current = pending.pop()
            if current == start:
                in_cycle.add(start)
                break
            if current in seen:
                continue
            seen.add(current)
            pending.extend(edges.get(current, ()))
    return in_cycle


def _guard_record(
    rel_path: str,
    key: FunctionKey,
    fn_node: ast.FunctionDef | ast.AsyncFunctionDef,
    recursive_calls: list[ast.Call],
) -> RecursiveFunctionRecord:
    decorator_names: list[str] = []
    for dec in fn_node.decorator_list:
        if isinstance(dec, ast.Name):
            decorator_names.append(dec.id)
        elif isinstance(dec, ast.Call):
            if isinstance(dec.func, ast.Name):
                decorator_names.append(dec.func.id)
            elif isinstance(dec.func, ast.Attribute):
                decorator_names.append(dec.func.attr)

    # a depth guard needs a depth parameter that is compared and that every recursive call advances
    depth_args = [a.arg for a in fn_node.args.args if "depth" in a.arg.lower()]
    has_depth_guard = any(
        _has_depth_check(fn_node, name) and all(_advances_depth(call, name) for call in recursive_calls)
        for name in depth_args
    )
    return RecursiveFunctionRecord(
        file=rel_path,
        line=fn_node.lineno,
        name=key[1],
        has_guard_decorator=any(d in GUARD_DECORATORS for d in decorator_names),
        has_depth_guard=has_depth_guard,
    )


def _inspect_functions_in_tree(tree: ast.AST, rel_path: str) -> list[RecursiveFunctionRecord]:
    """Finds every function that can reach itself through calls in this module and evaluates its safety guards.

    Recursion is found through plain calls, `self.f`, `cls.f`, `Class.f`, `type(self).f`, a local alias (`g = f`), and
    `f.descend(...)`, and also through a cycle of several functions (`a` calls `b`, `b` calls `a`).
    """
    imported = _find_imported_symbols(tree)
    collector = _Collector()
    collector.visit(tree)
    known = {key for key, _ in collector.functions}

    calls: dict[int, list[tuple[ast.Call, FunctionKey]]] = {}
    edges: dict[FunctionKey, set[FunctionKey]] = {}
    for key, fn_node in collector.functions:
        calls[id(fn_node)] = _calls_to_known(key, fn_node, known, imported)
        edges.setdefault(key, set()).update(target for _, target in calls[id(fn_node)])

    cyclic = _functions_in_a_cycle(edges)
    records: list[RecursiveFunctionRecord] = []
    for key, fn_node in collector.functions:
        if key not in cyclic:
            continue
        # the calls that stay in the cycle are the ones the guard must advance
        recursive = [call for call, target in calls[id(fn_node)] if target in cyclic]
        records.append(_guard_record(rel_path, key, fn_node, recursive))
    return records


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
                    f"a `depth` parameter that is compared (`depth >= MAX_DEPTH`) and advanced by every recursive call (`depth + 1`)."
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


def _guard_states(code: str) -> dict[str, tuple[bool, bool]]:
    records = _inspect_functions_in_tree(ast.parse(code), "synthetic.py")
    return {rec.name: (rec.has_guard_decorator, rec.has_depth_guard) for rec in records}


def test_meta_checker_finds_mutual_recursion() -> None:
    code = """
def even(node):
    return odd(node.next)

def odd(node):
    return even(node.next)

def helper(node):
    return even(node)
"""
    assert _guard_states(code) == {"even": (False, False), "odd": (False, False)}


def test_meta_checker_finds_a_cycle_of_three_and_one_through_methods() -> None:
    chain = "def a(n):\n    b(n)\n\ndef b(n):\n    c(n)\n\ndef c(n):\n    a(n)\n"
    methods = """
class Walker:
    def one(self, n):
        self.two(n)

    def two(self, n):
        self.one(n)
"""
    assert set(_guard_states(chain)) == {"a", "b", "c"}
    assert set(_guard_states(methods)) == {"one", "two"}


def test_meta_checker_accepts_a_guarded_member_of_a_cycle_and_flags_the_unguarded_one() -> None:
    code = """
@iterative(default=None)
def outer(node):
    return inner(node)

def inner(node):
    return outer(node)
"""
    assert _guard_states(code) == {"outer": (True, False), "inner": (False, False)}


def test_meta_checker_does_not_call_a_chain_without_a_way_back_recursive() -> None:
    assert _guard_states("def a(n):\n    b(n)\n\ndef b(n):\n    c(n)\n\ndef c(n):\n    return n\n") == {}
    assert _guard_states("class C:\n    def f(self):\n        return self.g()\n\n    def g(self):\n        return 1\n") == {}


def test_meta_checker_follows_qualified_and_aliased_self_calls() -> None:
    for call in ("Walker.walk(node)", "type(self).walk(self, node)", "self.__class__.walk(self, node)", "cls.walk(node)"):
        code = f"class Walker:\n    def walk(self, node):\n        {call}\n"
        assert _guard_states(code) == {"walk": (False, False)}, call
    assert _guard_states("def walk(node):\n    again = walk\n    again(node.left)\n") == {"walk": (False, False)}
    assert _guard_states("def walk(node):\n    a = walk\n    b = a\n    b(node.left)\n") == {"walk": (False, False)}


def test_meta_checker_does_not_follow_the_name_of_another_class_or_an_imported_function() -> None:
    other = "class Walker:\n    def walk(self, node):\n        Other.walk(node)\n"
    imported = "from helpers import walk\n\nclass Walker:\n    def walk(self, node):\n        walk(node)\n"

    assert _guard_states(other) == {}
    assert _guard_states(imported) == {}


def test_meta_checker_requires_the_depth_to_be_compared_and_advanced() -> None:
    guarded = "def walk(node, depth=0):\n    if depth >= 8:\n        return\n    walk(node.left, depth + 1)\n"
    keyword = "def walk(node, depth=0):\n    if depth >= 8:\n        return\n    walk(node.left, depth=depth + 1)\n"
    reset = "def walk(node, depth=0):\n    if depth >= 8:\n        return\n    walk(node.left)\n"
    unchanged = "def walk(node, depth=0):\n    if depth >= 8:\n        return\n    walk(node.left, depth)\n"
    not_compared = "def walk(node, depth=0):\n    print(depth)\n    walk(node.left, depth + 1)\n"
    one_call_missed = (
        "def walk(node, depth=0):\n    if depth >= 8:\n        return\n    walk(node.left, depth + 1)\n    walk(node.right)\n"
    )

    assert _guard_states(guarded) == {"walk": (False, True)}
    assert _guard_states(keyword) == {"walk": (False, True)}
    for code in (reset, unchanged, not_compared, one_call_missed):
        assert _guard_states(code) == {"walk": (False, False)}, code


def test_meta_checker_reads_the_depth_parameter_itself_and_not_a_name_that_contains_it() -> None:
    code = "def walk(node, depth=0, limit=8):\n    if limit > 3:\n        return\n    walk(node.left, depth + 1)\n"

    assert _guard_states(code) == {"walk": (False, False)}
