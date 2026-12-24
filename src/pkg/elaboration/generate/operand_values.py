"""The width, sign and value of an operand of a generate condition that is neither a bare name nor a literal.

slang keeps no expression for the condition of a generate `if`, the selector or the items of a generate `case`, or the bounds of
a generate `for`, so there is nothing to read back. The compiler binds and evaluates a syntax node in a scope on request
(`ASTContext.evalInteger` takes an expression's syntax), so the three facts are asked of slang itself, with its own typing and
sizing rules: the value of the node, `$bits` of it, and whether `type(...)'(-1)` is below zero for its sign. The questions are
written as one-line modules parsed once for each text; the node under question is evaluated where it is written.

An operand with no value says why (`ConstantUnknownReason`): a value the compiler cannot reduce to an integer (an x or z digit,
or more than 64 bits) is `UNFOLDABLE`, a runtime value is `NOT_CONSTANT`, and an operand that reads a genvar has a different
value in each iteration (`CONFLICTING`). The compiler's diagnostics are read once before the first question, so a question
cannot add one to what the run reports.
"""
from __future__ import annotations

from collections.abc import Callable

import pyslang as sl

from ...vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason
from ..combos.model import ExpressionEntry

_MAX_INTEGER_BITS = 64  # `evalInteger` gives no value for a wider constant


class OperandEvaluator:
    """Asks the compiler for the entry of an operand. One instance for a recording keeps the parsed questions (a text is parsed
    once, whatever the number of combinations that ask it) and whether the compilation's diagnostics are already read."""

    def __init__(self) -> None:
        self._questions: dict[str, object] = {}
        self._trees: list[object] = []  # a syntax tree must outlive the nodes taken from it
        self._frozen = False  # one evaluator serves one compilation

    def entry_of(
        self, node: object, scope: object, is_genvar: Callable[[str], bool], loop_scope: object | None = None
    ) -> ExpressionEntry | None:
        """The entry of the expression `node` written in `scope`, or None when the compiler gives it no integral type.
        `is_genvar` says whether a name is a loop variable: an operand that reads one has no single value, and its width is
        asked in `loop_scope`, the scope of one iteration of the loop (the loop variable is not visible outside it)."""
        reads_genvar = _reads_a_name_where(node, is_genvar)
        where = loop_scope if reads_genvar else scope
        if where is None:
            return None
        context = sl.ASTContext(where, sl.LookupLocation.max)
        self._freeze(context)
        text = str(node).strip()
        width = context.evalInteger(self._question(f"$bits({text})"))
        if width is None or width <= 0:
            return None
        signed = context.evalInteger(self._question(f"(type({text})'(-1) < 0)")) == 1
        if reads_genvar:
            return ExpressionEntry(width, signed, None, False, ConstantUnknownReason.CONFLICTING)
        value = context.evalInteger(node)
        if value is not None:
            return ExpressionEntry(width, signed, value, False)
        unknown = width > _MAX_INTEGER_BITS or context.evalInteger(self._question(f"$isunknown({text})")) == 1
        return ExpressionEntry(width, signed, None, False, ConstantUnknownReason.UNFOLDABLE if unknown else ConstantUnknownReason.NOT_CONSTANT)

    def _freeze(self, context: object) -> None:
        if not self._frozen:
            context.getCompilation.getAllDiagnostics()
            self._frozen = True

    def _question(self, expression: str) -> object:
        found = self._questions.get(expression)
        if found is None:
            tree = sl.SyntaxTree.fromText(f"module _m; localparam _p = {expression}; endmodule")
            self._trees.append(tree)
            found = tree.root.members[0].parameter.declarators[0].initializer.expr
            self._questions[expression] = found
        return found


def _reads_a_name_where(node: object, test: Callable[[str], bool]) -> bool:
    """Whether an identifier of the expression passes `test`."""
    pending = [node]
    while pending:
        current = pending.pop()
        if current.kind == sl.SyntaxKind.IdentifierName and test(str(current.identifier.valueText)):
            return True
        pending.extend(child for child in current if isinstance(child, sl.SyntaxNode))
    return False
