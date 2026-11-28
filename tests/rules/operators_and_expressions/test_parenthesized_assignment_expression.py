"""PARENTHESIZED_ASSIGNMENT_EXPRESSION and ASSIGNEQEXPR split an assignment used as an expression by what the
language says: parenthesized in procedural code is accepted, anything else is rejected."""
from __future__ import annotations

import pyslang
import pytest

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.parse import parse_text
from src.pkg.rules.register_rules import rule_runner
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker

# (body of a module, ASSIGNEQEXPR findings, PARENTHESIZED_ASSIGNMENT_EXPRESSION findings)
CASES = {
    "bare in an if condition": ("always @* if (e = b) o = 1;", 1, 0),
    "parenthesized in an if condition": ("always @* if ((e = b)) o = 1;", 0, 1),
    "bare in a while condition": ("always @* while (e = b) o = 0;", 1, 0),
    "parenthesized in a while condition": ("always @* while ((e = b)) o = 0;", 0, 1),
    "chained without parentheses": ("always @* o = e = b;", 1, 0),
    "chained with parentheses": ("always @* o = (e = b);", 0, 1),
    "bare in a ternary condition": ("always @* o = e = b ? 1'b1 : 1'b0;", 1, 0),
    "parenthesized in a ternary condition": ("always @* o = (e = b) ? 1'b1 : 1'b0;", 0, 1),
    "bare call argument": ("function int f1(int a); return a; endfunction always @* f = f1(e = b);", 1, 0),
    "parenthesized in an initial block": ("initial if ((e = 1'b1)) f = 1;", 0, 1),
    "parenthesized in a continuous assign": ("assign w = (e = b);", 1, 0),
    "parenthesized in an event expression": ("always @((e = b)) o = 1;", 1, 0),
    "parenthesized in a procedural assign": ("always @* begin assign o = (e = b); end", 1, 0),
    "parenthesized in a procedural force": ("always @* begin force o = (e = b); end", 1, 0),
    "parenthesized with a timing control": ("always @* if ((e = #1 b)) o = 1;", 1, 0),
    "for loop header": ("always @* for (int i = 0; i < 2; i = i + 1) o = 1;", 0, 0),
    "statement level": ("always @* o = b;", 0, 0),
}
MODULE = "module m(input b, input c, output wire w, output logic o); logic e, f; {body} endmodule"


def _counts(body: str) -> tuple[int, int]:
    symbol_table = SymbolTable()
    walker = Walker(dispatch)
    tree = parse_text(MODULE.format(body=body))
    walker.walk(tree.root, tree, Context(scope=symbol_table.global_scope), symbol_table)
    codes = [d["code"] for d in rule_runner.run(walker.results)]
    return codes.count("ASSIGNEQEXPR"), codes.count("PARENTHESIZED_ASSIGNMENT_EXPRESSION")


@pytest.mark.parametrize("name", sorted(CASES))
def test_each_assignment_goes_to_the_rule_for_what_the_language_says(name: str) -> None:
    body, defects, risks = CASES[name]
    assert _counts(body) == (defects, risks)


@pytest.mark.parametrize("name", sorted(CASES))
def test_the_defect_rule_reports_what_slang_rejects(name: str) -> None:
    body, defects, _ = CASES[name]
    compilation = pyslang.Compilation()
    compilation.addSyntaxTree(pyslang.SyntaxTree.fromText(MODULE.format(body=body)))
    engine = pyslang.DiagnosticEngine(compilation.sourceManager)
    errors = [d for d in compilation.getAllDiagnostics() if engine.getSeverity(d.code, d.location).name == "Error"]
    assert bool(errors) == bool(defects)
