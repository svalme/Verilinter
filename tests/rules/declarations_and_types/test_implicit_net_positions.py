"""NO_IMPLICIT_NET and UNDECLARED_VARIABLE split an undeclared name by what the language does at its first use:
where a net is declared implicitly the name is a legal implicit net, anywhere else the language rejects it."""
from __future__ import annotations

import pyslang
import pytest

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.parse import parse_text
from src.pkg.rules.declarations_and_types.no_implicit_net import NoImplicitNetRule
from src.pkg.rules.declarations_and_types.undeclared_variable import UndeclaredVariableRule
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.dispatch import dispatch
from src.pkg.walk.walker import Walker

PRELUDE = "module c(input i, output o); endmodule\nmodule c2(input [1:0] i, output [1:0] o); endmodule\n"
MODULE = "module m(input a, input [1:0] av, output wire w); {body} endmodule"

# body of a module using the undeclared name x; "implicit" when the language makes a net, "undeclared" when it rejects it
CASES = {
    "left side of a continuous assign": ("assign x = a;", "implicit"),
    "name in a concatenation on the left side": ("wire y; assign {x, y} = av;", "implicit"),
    "named port connection": ("c u(.i(a), .o(x));", "implicit"),
    "ordered port connection": ("c u(a, x);", "implicit"),
    "input port connection": ("c u(.i(x), .o());", "implicit"),
    "name in a port connection expression": ("c u(.i(a & x), .o());", "implicit"),
    "concatenation in a port connection": ("wire y; c2 u(.i(av), .o({x, y}));", "implicit"),
    "gate terminal": ("not g(x, a);", "implicit"),
    "left side with a strength": ("assign (strong0, weak1) x = a;", "implicit"),
    "left side with a delay": ("assign #1 x = a;", "implicit"),
    "first use on the left, later on the right": ("assign x = a; assign w = x;", "implicit"),
    "right side of a continuous assign": ("assign w = x;", "undeclared"),
    "operand on the right side": ("assign w = x & a;", "undeclared"),
    "select on the left side": ("assign x[0] = a;", "undeclared"),
    "select in a port connection": ("c u(.i(a), .o(x[0]));", "undeclared"),
    "undeclared index of a known select": ("logic [1:0] k; c u(.i(k[x]), .o());", "undeclared"),
    "gate terminal select": ("not g(x[0], a);", "undeclared"),
    "procedural left side": ("always @* x = a;", "undeclared"),
    "procedural right side": ("reg r; always @* r = x;", "undeclared"),
    "net declaration initializer": ("wire q = x;", "undeclared"),
    "first use on the right, later on the left": ("assign w = x; assign x = a;", "undeclared"),
}


def _kinds(body: str) -> tuple[int, int]:
    """`(NO_IMPLICIT_NET findings, UNDECLARED_VARIABLE findings)` for the module body."""
    symbol_table = SymbolTable()
    tree = parse_text(PRELUDE + MODULE.format(body=body))
    Walker(dispatch).walk(tree.root, tree, Context(scope=symbol_table.global_scope), symbol_table)
    return len(NoImplicitNetRule().run(symbol_table)), len(UndeclaredVariableRule().run(symbol_table))


def _slang_rejects(body: str) -> bool:
    compilation = pyslang.Compilation()
    compilation.addSyntaxTree(pyslang.SyntaxTree.fromText(PRELUDE + MODULE.format(body=body)))
    engine = pyslang.DiagnosticEngine(compilation.sourceManager)
    return any(engine.getSeverity(d.code, d.location).name == "Error" for d in compilation.getAllDiagnostics())


@pytest.mark.parametrize("name", sorted(CASES))
def test_an_undeclared_name_goes_to_the_rule_for_what_the_language_does(name: str) -> None:
    body, outcome = CASES[name]
    implicit, undeclared = _kinds(body)
    if outcome == "implicit":
        assert (implicit, undeclared) == (1, 0)
    else:
        assert (implicit, undeclared) == (0, 1)


@pytest.mark.parametrize("name", sorted(CASES))
def test_the_outcome_is_what_slang_does(name: str) -> None:
    body, outcome = CASES[name]
    assert _slang_rejects(body) == (outcome == "undeclared")


def test_a_name_declared_before_its_first_use_is_neither() -> None:
    assert _kinds("wire x; assign w = x & a;") == (0, 0)
