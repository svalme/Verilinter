"""The operands of a generate condition, a loop bound or the default of an overridden parameter, as entries of the combination
they are evaluated in.

slang evaluates the condition of a generate `if`, the selector of a generate `case` and the bounds of a generate `for` when
it builds the block, and keeps no expression for them, so the walk of a body never sees them. A comparison written there
(`if (P == 8'd3)`) would then have no stored width, sign or value and no rule could judge it. This module builds the entries
for the operands that a site can name by their text: a bare name that stands for a parameter, an enum member or a genvar, and
a sized literal. Any other operand (a select, a call, a concatenation) gets no entry, which is what it had before.

The entries belong to the scope that holds the generate construct, not to the blocks it makes.

A parameter that an instantiation overrides has the value it was given for its initializer, and the default written in its
declaration is never bound, so its operands are built here too (`default_entries`). Without them a combination would hold the
operands of a default when the instance walked first took the default and not when it overrode it, and the replay of a stored
combination (which gives every parameter its value) would not match the whole run.
"""
from __future__ import annotations

from collections.abc import Callable

import pyslang as sl

from ...source_keys.keys import SourceKey, source_key
from ...vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason
from ..combos.model import ExpressionEntry
from ..symbol_origin import origin_of
from .operand_values import OperandEvaluator
from ..type_origin import TypeOrigin

_INTEGER_BASES = {"b": 2, "o": 8, "d": 10, "h": 16}
_GENVAR_ENTRY = ExpressionEntry(32, True, None, False, ConstantUnknownReason.CONFLICTING)  # an integer, a different value in each iteration
_CONSTANT_KINDS = frozenset({sl.SymbolKind.Parameter, sl.SymbolKind.EnumValue})


def integer_of(value: object) -> int | None:
    """The integer a constant value holds, or None when it has none or has an x or z digit."""
    if value is None or value.hasUnknown():
        return None
    integer = value.value
    return int(integer) if isinstance(integer, sl.SVInt) else None


def constant_entry(
    width: int, signed: bool, value: object, from_value: bool, ranges: tuple[tuple[int, int], ...] = ()
) -> ExpressionEntry:
    """The entry of an expression of the given type whose compiler value is `value` (None when nothing evaluated it).

    A constant the entry cannot hold says why: a value that is unset is not a constant expression (`NOT_CONSTANT`), one with an
    x or z digit or that is not an integer (a real, a string) is a constant the compiler could not reduce to an integer
    (`UNFOLDABLE`)."""
    number = integer_of(value)
    if number is not None:
        return ExpressionEntry(width, signed, number, from_value, None, ranges)
    unfoldable = value is not None and bool(value)  # a set value that is not an integer, or has an x or z digit
    reason = ConstantUnknownReason.UNFOLDABLE if unfoldable else ConstantUnknownReason.NOT_CONSTANT
    return ExpressionEntry(width, signed, None, from_value, reason, ranges)


def condition_expressions(symbol: object) -> list[object]:
    """The expressions the generate construct that made `symbol` evaluates, as syntax.

    `symbol` is a generate block or the array of a generate loop. A block of an `if` or `else` has the condition of its `if`;
    a block of a `case` item has the selector and the expressions of every item of the case; the array of a loop has its initial value, stop condition and step. The blocks
    that a loop makes have none: they are the iterations."""
    syntax = symbol.syntax
    if syntax is None:
        return []
    if symbol.kind == sl.SymbolKind.GenerateBlockArray:
        if syntax.kind != sl.SyntaxKind.LoopGenerate:
            return []
        return [part for part in (syntax.initialExpr, syntax.stopExpr, syntax.iterationExpr) if part is not None]
    parent = syntax.parent
    if parent is None:
        return []
    if parent.kind == sl.SyntaxKind.ElseClause:
        parent = parent.parent
        if parent is None:
            return []
    if parent.kind == sl.SyntaxKind.IfGenerate:
        return [parent.condition]
    if parent.kind in (sl.SyntaxKind.StandardCaseItem, sl.SyntaxKind.DefaultCaseItem):
        case = parent.parent
        if case is not None and case.kind == sl.SyntaxKind.CaseGenerate:
            return [case.condition, *_item_expressions(case)]
    return []


def _item_expressions(case: object) -> list[object]:
    """The expressions that the items of a generate `case` list, in source order (a `default` item lists none)."""
    return [
        expression
        for item in case.items
        for expression in getattr(item, "expressions", ())
        if isinstance(expression, sl.SyntaxNode)  # the commas of the list are tokens
    ]


def _is_evaluable_operand(node: object) -> bool:
    """Whether `node` is an expression the compiler can be asked about: not the name of a called function, and not a bare name or
    a literal (those have their own entries)."""
    if not isinstance(node, sl.ExpressionSyntax) or node.kind == sl.SyntaxKind.SystemName:
        return False
    parent = node.parent
    return parent is None or parent.kind != sl.SyntaxKind.InvocationExpression


def _literal_entry(node: object) -> ExpressionEntry | None:
    """The entry of a sized based literal such as `8'd3` or `4'sb1010`: its size, its sign and its value."""
    size, base, digits = str(node.size.valueText), str(node.base.valueText).lower().lstrip("'"), str(node.value.valueText)
    if not size.isdigit():
        return None
    signed = base.startswith("s")  # the base token is `'d`, `'sd`: the `s` comes before the base letter
    radix = _INTEGER_BASES.get(base[-1:])
    width = int(size)
    if radix is None or width == 0:
        return None
    try:
        value = int(digits.replace("_", ""), radix)
    except ValueError:
        return ExpressionEntry(width, signed, None, False, ConstantUnknownReason.UNFOLDABLE)  # an x, z or ? digit: a width and no value
    value &= (1 << width) - 1
    if signed and value >> (width - 1):
        value -= 1 << width
    return ExpressionEntry(width, signed, value, False)


def _name_entry(name: str, scope: object, loop_variable: str | None) -> ExpressionEntry | None:
    """The entry of a bare name: a parameter or enum member with the value this instance gave it, or the genvar of the loop."""
    if loop_variable is not None and name == loop_variable:
        return _GENVAR_ENTRY  # its value is a different one in each iteration
    found = scope.lookupName(name)
    if found is None:
        return None
    if found.kind == sl.SymbolKind.Genvar:
        return _GENVAR_ENTRY
    if found.kind not in _CONSTANT_KINDS:
        return None
    declared = found.type
    if declared is None or not declared.isIntegral:
        return None
    from_value = origin_of(found) is TypeOrigin.FROM_VALUE
    return constant_entry(declared.bitWidth, bool(declared.isSigned), found.value, from_value)


def condition_entries(
    symbol: object,
    manager: sl.SourceManager,
    evaluator: OperandEvaluator | None = None,
    wanted: Callable[[tuple[SourceKey, bool]], bool] | None = None,
) -> list[tuple[tuple[SourceKey, bool], ExpressionEntry]]:
    """The keys and entries of the operands of the generate construct that made `symbol`, in source order. With an `evaluator`
    an operand that is not a bare name or a literal has the entry the compiler gives it, when `wanted` (a reader looks it up)
    says its key is needed; the compiler is not asked about the others."""
    loop_variable = None
    if symbol.kind == sl.SymbolKind.GenerateBlockArray and symbol.syntax is not None:
        loop_variable = str(symbol.syntax.identifier.valueText)
    loop_scope = None  # the first iteration: the genvar is visible there
    if loop_variable is not None:
        loop_scope = next((member for member in symbol if member.kind == sl.SymbolKind.GenerateBlock), None)
    return _entries_of(condition_expressions(symbol), symbol.parentScope, loop_variable, manager, evaluator, loop_scope, wanted)


def default_entries(
    parameter: object,
    manager: sl.SourceManager,
    evaluator: OperandEvaluator | None = None,
    wanted: Callable[[tuple[SourceKey, bool]], bool] | None = None,
) -> list[tuple[tuple[SourceKey, bool], ExpressionEntry]]:
    """The keys and entries of the operands of the default value written in the declaration of `parameter`."""
    syntax = parameter.syntax
    initializer = getattr(syntax, "initializer", None)
    expression = getattr(initializer, "expr", None)
    if expression is None:
        return []
    return _entries_of([expression], parameter.parentScope, None, manager, evaluator, None, wanted)


def _entries_of(
    expressions: list[object],
    scope: object,
    loop_variable: str | None,
    manager: sl.SourceManager,
    evaluator: OperandEvaluator | None = None,
    loop_scope: object | None = None,
    wanted: Callable[[tuple[SourceKey, bool]], bool] | None = None,
) -> list[tuple[tuple[SourceKey, bool], ExpressionEntry]]:
    found: list[tuple[tuple[SourceKey, bool], ExpressionEntry]] = []

    def is_genvar(name: str) -> bool:
        if name == loop_variable:
            return True
        symbol = scope.lookupName(name)
        return symbol is not None and symbol.kind == sl.SymbolKind.Genvar

    def visit(node: object) -> None:
        kind = node.kind
        if kind == sl.SyntaxKind.IdentifierName:
            parent = node.parent
            if parent is not None and parent.kind in (sl.SyntaxKind.ScopedName, sl.SyntaxKind.InvocationExpression):
                return  # `pkg::K` and the name of a called function are not bare names
            entry = _name_entry(str(node.identifier.valueText), scope, loop_variable)
            is_name = True
        elif kind == sl.SyntaxKind.IntegerVectorExpression:
            entry = _literal_entry(node)
            is_name = False
        elif kind == sl.SyntaxKind.IntegerLiteralExpression:
            digits = str(node.literal.valueText).replace("_", "")
            entry = ExpressionEntry(32, True, int(digits), False) if digits.isdigit() else None  # an unsized decimal literal is a signed 32-bit integer
            is_name = False
        elif evaluator is not None and _is_evaluable_operand(node):
            is_name = node.kind == sl.SyntaxKind.ScopedName  # `pkg::K` is one named value
            key = source_key(manager, node.sourceRange)
            if key is None or (wanted is not None and not wanted((key, is_name))):
                return
            entry = evaluator.entry_of(node, scope, is_genvar, loop_scope)
        else:
            return
        key = source_key(manager, node.sourceRange)
        if entry is not None and key is not None:
            found.append(((key, is_name), entry))

    # the syntax of one expression is a finite tree: no node is reached twice
    pending = list(reversed(expressions))
    while pending:
        node = pending.pop()
        visit(node)
        pending.extend(reversed([child for child in node if isinstance(child, sl.SyntaxNode)]))
    return found
