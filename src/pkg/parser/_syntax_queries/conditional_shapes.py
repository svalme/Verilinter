"""Conditional/case-statement and block-statement shape predicates: `if`/`else`
structure, begin/end wrapping, constant-condition detection, and the
`full_case`/`parallel_case` pragma comment check."""

from collections.abc import Iterator
from enum import StrEnum
from pathlib import Path

from ..syntax_kinds import (
    CASE_TOKEN_KINDS,
    CONDITIONAL_EXPRESSION_KIND,
    CONDITIONAL_STATEMENT_KIND,
    DEFAULT_CASE_ITEM_KIND,
    ELSE_CLAUSE_KIND,
    EMPTY_STATEMENT_KIND,
    GENERATE_BLOCK_KIND,
    IF_GENERATE_KIND,
    LOGICAL_AND_EXPRESSION_KIND,
    LOGICAL_OR_EXPRESSION_KIND,
    MACRO_USAGE_KIND,
    PARALLEL_BLOCK_STATEMENT_KIND,
    STANDARD_CASE_ITEM_KIND,
    UNBASED_UNSIZED_LITERAL_EXPRESSION_KIND,
)
from ..types import SyntaxNode, SyntaxTree
from ..traversal.visited_once import VisitedOnce
from .node_chain import chain_value
from ...caching.tags import cache_tag
from .node_kind_checks import is_block_statement, is_conditional_statement
from .expressions.operand_shapes import unwrap_parentheses
from .literals import constant_integer_value
from ..node_access import kind_of

_CHAIN_TAG = cache_tag("else_if_chain", __name__)


def procedural_block_statement(raw: object) -> SyntaxNode | None:
    statement = getattr(raw, "statement", None)
    return statement if isinstance(statement, SyntaxNode) else None


def is_else_if_continuation(raw: object) -> bool:
    """True for a conditional statement written as the `else if` of another conditional statement.

    The syntax tree puts it inside the previous statement's `else` clause, but the language writes `if ... else if
    ... else if ...` as one chain of alternatives: the `else if` is another branch of the same decision, not a
    decision nested inside it. `else begin if ... end` is not a continuation; it is a nested statement."""
    if not is_conditional_statement(raw):
        return False
    clause = getattr(raw, "parent", None)
    return kind_of(clause) == ELSE_CLAUSE_KIND and is_conditional_statement(getattr(clause, "parent", None))


def _chain_info(raw: object, cache: object | None = None) -> tuple[object, int, bool]:
    """`(head, position, earlier_block)` of a conditional statement in its `if ... else if ...` chain: the first `if`, the
    place of the statement in the chain (1 for the head and for a statement that is not part of a chain), and whether an
    earlier statement of the chain has a `begin ... end` block as its branch.

    A link's answer is its predecessor's with one more step, so with a `cache` (the module cache, or a context that holds
    one) each link is worked out once and a link reads the answer of the one before it: a chain of `n` links costs `n`
    steps for all its statements together, and not `n(n+1)/2` for a question asked once per statement."""

    def up(node: object) -> object | None:
        return node.parent.parent if is_else_if_continuation(node) else None  # type: ignore[attr-defined]

    def step(node: object, previous: object, above: tuple[object, int, bool]) -> tuple[object, int, bool]:
        return (above[0], above[1] + 1, above[2] or is_block_statement(getattr(previous, "statement", None)))

    # the head of the chain is where the walk ends: it is the first link, at place 1, with no block before it
    return chain_value(raw, cache, _CHAIN_TAG, lambda head: (head, 1, False), step, up)


def is_later_branch_block_of_chain(raw: object, cache: object | None = None) -> bool:
    """True for a `begin ... end` block that is a branch of an `if ... else if ... else` chain when an earlier branch
    of the same chain is also a block.

    A chain is one decision, and its branches sit at the same nesting level, so a rule that reports a block at a
    level would report every branch block of one chain. The first branch that is a block stands for the chain. A
    block that is the `then` or `else` branch of a conditional that is not part of a longer chain is not a later
    branch: the two branches of a plain `if ... else` are each reported."""
    parent = getattr(raw, "parent", None)
    if is_conditional_statement(parent) and getattr(parent, "statement", None) == raw:
        conditional, is_else_branch = parent, False
    elif kind_of(parent) == ELSE_CLAUSE_KIND and is_conditional_statement(getattr(parent, "parent", None)):
        conditional, is_else_branch = parent.parent, True
    else:
        return False
    if is_else_branch and is_block_statement(getattr(conditional, "statement", None)) and is_else_if_continuation(conditional):
        return True
    return _chain_info(conditional, cache)[2]


def chain_head_of_branch_block(raw: object, cache: object | None = None) -> object | None:
    """The first `if` of the `if ... else if ... else` chain that a `begin ... end` block is a branch of, or None when
    the block is not a branch of a chain of two or more conditional statements.

    A plain `if ... else` is not a chain: its two branches are separate places, so neither has a head to point at."""
    parent = getattr(raw, "parent", None)
    if is_conditional_statement(parent) and getattr(parent, "statement", None) == raw:
        conditional = parent
    elif kind_of(parent) == ELSE_CLAUSE_KIND and is_conditional_statement(getattr(parent, "parent", None)):
        conditional = parent.parent
    else:
        return None
    else_clause = getattr(conditional, "elseClause", None)
    continues = is_conditional_statement(getattr(else_clause, "clause", None))
    if not continues and not is_else_if_continuation(conditional):
        return None
    return _chain_info(conditional, cache)[0]


def else_if_chain_position(raw: object, cache: object | None = None) -> int:
    """The place of a conditional statement in its `if ... else if ...` chain: 1 for the first `if` (or for a
    statement that is not part of a chain), 2 for the first `else if`, and so on."""
    return _chain_info(raw, cache)[1]


def plain_condition(raw: object) -> SyntaxNode | None:
    """The condition of an `if` statement or a `c ? a : b` expression when it is one plain expression, else None: a predicate
    with a `matches` pattern or several conditions joined by `&&&` is not read."""
    if kind_of(raw) not in (CONDITIONAL_STATEMENT_KIND, CONDITIONAL_EXPRESSION_KIND):
        return None
    conditions = [item for item in getattr(getattr(raw, "predicate", None), "conditions", ()) if isinstance(item, SyntaxNode)]
    if len(conditions) != 1 or getattr(conditions[0], "matchesClause", None) is not None:
        return None
    expr = getattr(conditions[0], "expr", None)
    return expr if isinstance(expr, SyntaxNode) else None


def guarded_arm(raw: object, child: object) -> bool | None:
    """Which arm of the conditional `raw` the node `child` (a direct child of it) is: True for the arm taken when the condition
    holds (the `?` arm, the statement of an `if`), False for the other (the `:` arm, the `else`), None for the condition itself
    or anything else."""
    if kind_of(raw) == CONDITIONAL_EXPRESSION_KIND:
        when_true, when_false = getattr(raw, "left", None), getattr(raw, "right", None)
    elif kind_of(raw) == CONDITIONAL_STATEMENT_KIND:
        when_true, when_false = getattr(raw, "statement", None), getattr(raw, "elseClause", None)
    else:
        return None
    if when_true is not None and child.sourceRange == when_true.sourceRange:
        return True
    if when_false is not None and child.sourceRange == when_false.sourceRange:
        return False
    return None


def short_circuit_guard(raw: object, child: object) -> tuple[SyntaxNode, bool] | None:
    """The left operand of `&&` or `||` and the value it has when the right operand `child` is evaluated: True for `&&` (the
    right operand is not evaluated when the left one is false), False for `||` (not evaluated when the left one is true). None
    for the left operand itself and for any other node."""
    if kind_of(raw) == LOGICAL_AND_EXPRESSION_KIND:
        when = True
    elif kind_of(raw) == LOGICAL_OR_EXPRESSION_KIND:
        when = False
    else:
        return None
    left, right = getattr(raw, "left", None), getattr(raw, "right", None)
    if not isinstance(left, SyntaxNode) or right is None or child.sourceRange != right.sourceRange:
        return None
    return left, when


def conditional_statement_has_else(raw: object) -> bool:
    return getattr(raw, "elseClause", None) is not None


def conditional_statement_body(raw: object) -> SyntaxNode | None:
    statement = getattr(raw, "statement", None)
    return statement if isinstance(statement, SyntaxNode) else None


def is_else_clause_node(raw: object) -> bool:
    return kind_of(raw) == ELSE_CLAUSE_KIND


def else_clause_body(raw: object) -> SyntaxNode | None:
    clause = getattr(raw, "clause", None)
    return clause if isinstance(clause, SyntaxNode) else None


def conditional_statement_else_body(raw: object) -> SyntaxNode | None:
    else_clause = getattr(raw, "elseClause", None)
    if else_clause is None:
        return None
    return else_clause_body(else_clause)


def is_unwrapped_if_body(raw: object) -> bool:
    """True if the `if` branch of a conditional statement, or of a generate `if`, is a single
    statement or module item not wrapped in begin/end. A generate branch that opens `begin ... end`
    is a generate block and counts as wrapped."""
    if kind_of(raw) == IF_GENERATE_KIND:
        body = getattr(raw, "block", None)
        return isinstance(body, SyntaxNode) and kind_of(body) != GENERATE_BLOCK_KIND
    if not is_conditional_statement(raw):
        return False
    body = conditional_statement_body(raw)
    return isinstance(body, SyntaxNode) and not is_block_statement(body)


def is_unwrapped_else_body(raw: object) -> bool:
    """True if an ElseClauseSyntax's body is a single statement not wrapped in
    begin/end and not itself an `else if` chain (procedural or generate). A
    generate `else` that opens `begin ... end` is a generate block and counts
    as wrapped."""
    if not is_else_clause_node(raw):
        return False
    body = else_clause_body(raw)
    return (
        isinstance(body, SyntaxNode)
        and not is_block_statement(body)
        and kind_of(body) not in (GENERATE_BLOCK_KIND, IF_GENERATE_KIND)
        and not is_conditional_statement(body)
    )


def is_parallel_block_statement(raw: object) -> bool:
    return kind_of(raw) == PARALLEL_BLOCK_STATEMENT_KIND


def iter_statement_nodes(raw: SyntaxNode) -> Iterator[SyntaxNode]:
    if not is_block_statement(raw):
        yield raw
        return

    items = getattr(raw, "items", None)
    if items is None:
        return

    for child in items:
        if isinstance(child, SyntaxNode):
            yield child


def expression_statement_expression(raw: object) -> SyntaxNode | None:
    expr = getattr(raw, "expr", None)
    return expr if isinstance(expr, SyntaxNode) else None


class CasePragma(StrEnum):
    """A synthesis directive written in the line before a case keyword. The values are the words written there."""

    FULL_CASE = "full_case"
    PARALLEL_CASE = "parallel_case"


def has_full_parallel_case_pragma(raw: object, tree: SyntaxTree) -> bool:
    return bool(case_pragma_names(raw, tree))


def case_pragma_names(raw: object, tree: SyntaxTree) -> frozenset[CasePragma]:
    """Which of `full_case` and `parallel_case` the line before a case keyword names (a tool pragma, not part of the
    standard)."""
    if kind_of(raw) not in CASE_TOKEN_KINDS:
        return frozenset()
    location = getattr(raw, "location", None)
    if location is None:
        return frozenset()

    source_manager = tree.sourceManager
    try:
        source = source_manager.getSourceText(location.buffer)
    except (UnicodeDecodeError, Exception):
        full_path = source_manager.getFullPath(location.buffer) if source_manager else None
        if full_path and Path(full_path).is_file():
            source = Path(full_path).read_text(encoding="utf-8", errors="replace")
        else:
            return frozenset()
    line_number = source_manager.getLineNumber(location)
    lines = source.splitlines()
    if line_number <= 1 or line_number - 2 >= len(lines):
        return frozenset()

    preceding_line = lines[line_number - 2].lower()
    return frozenset(pragma for pragma in CasePragma if pragma.value in preceding_line)


def _block_holds_macro_usage(raw: object) -> bool:
    """True when a macro was used inside the block and expanded to nothing: pyslang keeps the usage as
    directive trivia on the `end` token."""
    for token in (getattr(raw, "begin", None), getattr(raw, "end", None)):
        for trivia in getattr(token, "trivia", ()) or ():
            syntax = getattr(trivia, "syntax", None)
            syntax = syntax() if callable(syntax) else syntax
            if kind_of(syntax) == MACRO_USAGE_KIND:
                return True
    return False


def is_empty_conditional_or_case_branch(raw: object) -> bool:
    """True if `raw` is an empty `begin...end` block or a bare `;`
    (`EmptyStatementSyntax`) sitting directly in an if/else/case-item branch
    position -- `ConditionalStatementSyntax.statement`, `ElseClauseSyntax.clause`,
    or a case item's `.clause`. Needs no ancestor walk, same one-level-up
    `.parent` check style as `is_unsized_literal_in_flagged_value_context`.
    """
    kind = kind_of(raw)
    if kind == EMPTY_STATEMENT_KIND:
        is_empty = True
    elif is_block_statement(raw):
        items = getattr(raw, "items", None)
        is_empty = next(iter(items), None) is None if items is not None else True
        # A block whose only content is a macro that expands to nothing is source code, not an empty branch.
        is_empty = is_empty and not _block_holds_macro_usage(raw)
    else:
        return False
    if not is_empty:
        return False

    parent = getattr(raw, "parent", None)
    parent_kind = kind_of(parent)
    if parent_kind == CONDITIONAL_STATEMENT_KIND:
        return getattr(parent, "statement", None) is raw
    if parent_kind == ELSE_CLAUSE_KIND:
        return getattr(parent, "clause", None) is raw
    if parent_kind in (STANDARD_CASE_ITEM_KIND, DEFAULT_CASE_ITEM_KIND):
        return getattr(parent, "clause", None) is raw
    return False
