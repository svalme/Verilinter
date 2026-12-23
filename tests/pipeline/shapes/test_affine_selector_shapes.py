"""How the work of reading a generate loop's selector from its header grows with the number of iterations.

A loop that runs past the expansion limit is not listed iteration by iteration. The selector and the header are read once, so
a loop of ten thousand iterations costs the same number of constant evaluations as one of three hundred."""
from __future__ import annotations

from src.pkg.analysis.assignments.write_regions import write_region_of_identifier
from src.pkg.parser._syntax_queries.procedural.syntax_walks import node_syntax_children
from src.pkg.parser.parse import parse_text
from src.pkg.parser.traversal.preorder import preorder
from src.pkg.semantic.write_region import CAPPED
from tests.support.pass_counting import count_calls

EVALUATION = "constant_evaluation.py:evaluate_constant_expression"


def _evaluations(iterations: int) -> tuple[int, tuple]:
    source = (
        f"module top(output logic [{iterations * 2}:0] y);\n"
        f"  for (genvar i = 0; i < {iterations}; i++) begin : g\n    assign y[2 * i +: 2] = 2'b0;\n  end\nendmodule\n"
    )
    tree = parse_text(source)
    target = next(
        node
        for node in preorder(tree.root, lambda n: list(node_syntax_children(n)))
        if getattr(node, "selectors", None) and getattr(getattr(node, "identifier", None), "value", None) == "y"
    )
    found: list[tuple] = []
    counts = count_calls(lambda: found.append(write_region_of_identifier(target, None, {})), [EVALUATION])
    return counts[EVALUATION], found[0]


def test_the_evaluations_do_not_grow_with_the_iterations() -> None:
    small, region_small = _evaluations(300)
    large, region_large = _evaluations(30000)

    assert CAPPED not in {step[0] for step in region_small + region_large}
    assert small == large
