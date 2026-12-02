"""How the work of the module-port pre-scan's instantiation search grows with procedural and expression size.

The module-port pre-scan walks each file to find the modules it instantiates (`instantiated_module_names`). Module
instantiations live in structural containers (compilation unit, module, interface, program, checker, generate constructs
and bind directives) and never inside procedural bodies, continuous-assignment expressions or port-connection
expressions. Growing the statements inside a procedural block or the size of an expression must therefore add no visited
nodes to the instantiation scan."""
from __future__ import annotations

import pytest

from src.pkg.parser._syntax_queries.module_ports import instantiated_module_names
from src.pkg.parser.parse import parse_text
from tests.support.pass_counting import count_calls

VISITED_CHECK = "visited_once.py:first_time"


def _procedural_body_design(statements: int) -> str:
    body = "".join(f"    y = y + a + {index};\n" for index in range(statements))
    return (
        "module top(input logic [7:0] a, output logic [7:0] y);\n"
        "  sub u_sub(.a(a), .y());\n"
        "  always_comb begin\n"
        "    y = a;\n"
        f"{body}"
        "  end\n"
        "endmodule\n"
    )


def _expression_and_port_design(terms: int) -> str:
    expr = " + ".join(f"a[{index % 8}]" for index in range(terms))
    return (
        "module top(input logic [7:0] a, output logic y);\n"
        f"  assign y = {expr};\n"
        f"  sub u_sub(.a({expr}), .y());\n"
        "endmodule\n"
    )


def _visited_nodes(source: str) -> int:
    tree = parse_text(source)
    return count_calls(lambda: instantiated_module_names(tree), [VISITED_CHECK])[VISITED_CHECK]


@pytest.fixture(scope="module")
def procedural_counts() -> dict[int, int]:
    return {size: _visited_nodes(_procedural_body_design(size)) for size in (8, 16, 32)}


@pytest.fixture(scope="module")
def expression_counts() -> dict[int, int]:
    return {size: _visited_nodes(_expression_and_port_design(size)) for size in (8, 16, 32)}


def test_instantiation_scan_does_not_grow_with_procedural_body_size(procedural_counts: dict[int, int]) -> None:
    eight, sixteen, thirty_two = (procedural_counts[size] for size in (8, 16, 32))

    assert eight == sixteen == thirty_two, (eight, sixteen, thirty_two)


def test_instantiation_scan_does_not_grow_with_expression_and_port_size(expression_counts: dict[int, int]) -> None:
    eight, sixteen, thirty_two = (expression_counts[size] for size in (8, 16, 32))

    assert eight == sixteen == thirty_two, (eight, sixteen, thirty_two)
