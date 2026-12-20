"""The parameters of a module that an instance may override are decided in two places, and both must give the answer of the compiler.

`ParameterFlow` and the module scope of the symbol table both take them from `overridable_parameter_names`, which reads the
syntax of the definition. 
Each header is legal. The expected list is the one the compiler reports."""
from __future__ import annotations

import pyslang as sl
import pytest

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.elaboration.combos.parameter_invariance import _declared_parameters
from src.pkg.parser.parse import parse_text
from src.pkg.resolvers.module_resolver import ModuleResolver
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from src.pkg.walk.walker import Walker

TAIL = "\nmodule top; m u (); endmodule\n"

HEADERS = {
    "all value parameters": ("#(parameter int A = 1, B = 2, C = 3)", ""),
    "an untyped parameter": ("#(N = 1)", ""),
    "a signed ranged parameter": ("#(parameter signed [3:0] S = 1, parameter U = 2)", ""),
    "a local parameter ends the list's overridable part": ("#(parameter int A = 1, localparam int L = 2)", ""),
    "a type parameter is overridable": ("#(parameter int A = 1, parameter type T = logic, parameter int B = 3)", ""),
    "a local parameter and a type parameter": (
        "#(parameter int A1 = 1, A2 = 2, localparam int L1 = 1, L2 = 2, parameter type T = logic, int B = 3, C = 4)", "",
    ),
    "a name after a local parameter continues it": ("#(parameter int A = 1, localparam int L = 2, int B = 3)", ""),
    "a body parameter beside a parameter port list": ("#(parameter int A = 1)", "parameter int BODY = 1;"),
    "a body parameter beside an empty parameter port list": ("#()", "parameter int P = 1;"),
    "a body parameter with no parameter port list": ("", "parameter int P1 = 1, P2 = 2; localparam int Q = 3;"),
    "a body type parameter with no parameter port list": ("", "parameter int P = 1; parameter type T = logic;"),
}


def _compiler_names(source: str) -> tuple[list[str], object]:
    compilation = sl.Compilation()
    compilation.addSyntaxTree(sl.SyntaxTree.fromText(source + TAIL))
    assert not list(compilation.getAllDiagnostics()), "the header must be legal"
    top = next(inst for inst in compilation.getRoot().topInstances if inst.name == "top")
    instance = next(member for member in top.body if member.kind == sl.SymbolKind.Instance and member.name == "u")
    return [parameter.name for parameter in instance.body.parameters if not parameter.isLocalParam], instance.body.definition.syntax


def _symbol_table_names(source: str) -> list[str]:
    tree = parse_text(source)
    symbol_table = SymbolTable()
    Walker(dispatch).walk(tree.root, tree, Context(scope=symbol_table.global_scope), symbol_table)
    scope = ModuleResolver(symbol_table).scope("m")
    return list(scope.overridable_parameters)


CASES = [pytest.param(header, body, id=name) for name, (header, body) in HEADERS.items()]


@pytest.mark.parametrize(("header", "body"), CASES)
def test_the_symbol_table_lists_the_parameters_an_instance_may_override_as_the_compiler_does(header: str, body: str) -> None:
    source = f"module m {header} (); {body} endmodule"
    compiler_names, _syntax = _compiler_names(source)

    assert _symbol_table_names(source) == compiler_names


@pytest.mark.parametrize(("header", "body"), CASES)
def test_the_syntax_of_the_definition_lists_them_as_the_compiler_does(header: str, body: str) -> None:
    source = f"module m {header} (); {body} endmodule"
    compiler_names, syntax = _compiler_names(source)

    assert list(_declared_parameters(syntax)[0]) == compiler_names


def _legal_compilation(source: str) -> sl.Compilation:
    compilation = sl.Compilation()
    compilation.addSyntaxTree(sl.SyntaxTree.fromText(source))
    return compilation
