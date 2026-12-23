"""The part of an array that a generate loop writes, read from the selector and the loop header when the loop runs past the
expansion limit: a selector that moves by no more than its own width gives one range, and any other selector stays unknown."""
from __future__ import annotations

import pytest

from src.pkg.analysis.assignments.write_regions import write_region_of_identifier
from src.pkg.parser._syntax_queries.procedural.syntax_walks import node_syntax_children
from src.pkg.parser.parse import parse_text
from src.pkg.parser.traversal.preorder import preorder
from src.pkg.semantic.write_region import CAPPED
from src.pkg.vocabulary.generate.limits import ITERATION_LIMIT

PAST = ITERATION_LIMIT + 44


def _region(header: str, selector: str) -> tuple:
    source = f"module top(output logic [4095:0] y);\n  for ({header}) begin : g\n    assign y{selector} = 1'b0;\n  end\nendmodule\n"
    tree = parse_text(source)
    target = next(
        node
        for node in preorder(tree.root, lambda n: list(node_syntax_children(n)))
        if getattr(node, "selectors", None) and getattr(getattr(node, "identifier", None), "value", None) == "y"
    )
    return write_region_of_identifier(target, None, {})


def _up(count: int = PAST) -> str:
    return f"genvar i = 0; i < {count}; i++"


@pytest.mark.parametrize(
    ("header", "selector", "region"),
    [
        (_up(), "[i]", (("range", 0, PAST - 1),)),
        (_up(), "[i + 5]", (("range", 5, PAST + 4),)),
        (_up(), "[2 * i +: 2]", (("range", 0, 2 * PAST - 1),)),
        (_up(), "[2 * i +: 4]", (("range", 0, 2 * (PAST - 1) + 3),)),
        (_up(), "[(3 - i) * -1]", (("range", -3, PAST - 4),)),
        (f"genvar i = {PAST - 1}; i >= 0; i--", "[4 * i +: 4]", (("range", 0, 4 * PAST - 1),)),
        (f"genvar i = 0; i <= {2 * PAST}; i += 2", "[i +: 2]", (("range", 0, 2 * PAST + 1),)),
        (f"genvar i = 0; i < {PAST}; i = i + 1", "[i -: 1]", (("range", 0, PAST - 1),)),
    ],
)
def test_a_selector_that_moves_by_no_more_than_its_width_is_one_range(header: str, selector: str, region: tuple) -> None:
    assert _region(header, selector) == region


@pytest.mark.parametrize(
    ("header", "selector"),
    [
        (_up(), "[3 * i]"),  # gaps between the indices of two iterations
        (_up(), "[i % 7]"),
        (_up(), "[i * i]"),
        (_up(), "[2 * i +: 1]"),
        (f"genvar i = 0; i < {2 * PAST}; i = i + i % 2 + 1", "[i]"),  # the step depends on the value
        (f"genvar i = 0; i < {PAST}; i++", "[i : 0]"),  # a range written with both ends
    ],
)
def test_any_other_selector_stays_unknown(header: str, selector: str) -> None:
    assert _region(header, selector) == ((CAPPED,),)
