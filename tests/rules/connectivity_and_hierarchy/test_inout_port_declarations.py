"""NO_INOUT_INTERNAL and NO_NON_ANSI_INOUT_PORT split the inout declarations in a module body by what the language
says: a name that is not a port is rejected, a name in the non-ANSI port list is accepted."""
from __future__ import annotations

import pyslang
import pytest

from src.pkg.handlers.register_handlers import *  # noqa: F401,F403
from src.pkg.parser.parse import parse_text
from src.pkg.rules.connectivity_and_hierarchy.drivers.no_inout_internal import NoInternalInoutRule
from src.pkg.rules.connectivity_and_hierarchy.drivers.no_non_ansi_inout_port import NoNonAnsiInoutPortRule
from src.pkg.parser._syntax_queries.shared import raw_node_children
from src.pkg.parser.traversal.preorder import preorder
from src.pkg.semantic.symbol_table import SymbolTable
from src.pkg.walk.context import Context
from tests.support.fakes import FakeVNode

# (module text, findings of NO_INOUT_INTERNAL, findings of NO_NON_ANSI_INOUT_PORT)
CASES = {
    "name in the non-ANSI port list": ("module m(bus); inout bus; endmodule", 0, 1),
    "typed name in the port list": ("module m(bus); inout wire [3:0] bus; endmodule", 0, 1),
    "name not in the port list": ("module m(a); input a; inout b; endmodule", 1, 0),
    "ANSI header plus a body declaration": ("module m(input a, inout c); inout d; endmodule", 1, 0),
    "no port list": ("module m; inout e; endmodule", 1, 0),
    "one of two names is not a port": ("module m(p); inout p, q; endmodule", 1, 0),
    "ANSI inout header": ("module m(inout wire q); endmodule", 0, 0),
    "non-ANSI input": ("module m(a); input a; endmodule", 0, 0),
}


def _findings(rule: object, source: str) -> int:
    """How many nodes of the source the node rule applies to."""
    tree = parse_text(source)
    context = Context(scope=SymbolTable().global_scope)
    return sum(
        int(rule.applies(FakeVNode(node), context))
        for node in preorder(tree.root, raw_node_children)
        if isinstance(node, rule.target_node_types)
    )


@pytest.mark.parametrize("name", sorted(CASES))
def test_each_declaration_goes_to_the_rule_for_what_the_language_says(name: str) -> None:
    source, defects, conventions = CASES[name]
    assert _findings(NoInternalInoutRule(), source) == defects
    assert _findings(NoNonAnsiInoutPortRule(), source) == conventions


@pytest.mark.parametrize("name", sorted(CASES))
def test_the_defect_rule_reports_what_slang_rejects(name: str) -> None:
    source, defects, _ = CASES[name]
    compilation = pyslang.Compilation()
    compilation.addSyntaxTree(pyslang.SyntaxTree.fromText(source))
    engine = pyslang.DiagnosticEngine(compilation.sourceManager)
    errors = [d for d in compilation.getAllDiagnostics() if engine.getSeverity(d.code, d.location).name == "Error"]
    assert bool(errors) == bool(defects)
