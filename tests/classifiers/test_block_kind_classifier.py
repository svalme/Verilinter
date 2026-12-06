"""`classify_block_kind` states a kind from a keyword, implies one from a sensitivity list, and is silent otherwise."""
from __future__ import annotations

import pyslang as sl
import pytest

from src.pkg.semantic.driver_kind import DriverKind
from src.pkg.classifiers.block_kind import classify_block_kind
from src.pkg.classifiers.classification import Classification, Statedness

_BLOCKS = ("AlwaysBlock", "AlwaysFFBlock", "AlwaysCombBlock", "AlwaysLatchBlock", "InitialBlock", "FinalBlock", "ContinuousAssign")


def _classify(body: str) -> Classification[str]:
    tree = sl.SyntaxTree.fromText(f"module m(input logic clk, a, d, output logic q, r); {body} endmodule")
    found = []

    def walk(node) -> None:
        if node.kind.name in _BLOCKS:
            found.append(node)
        for child in node:
            if child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    return classify_block_kind(found[0])


@pytest.mark.parametrize(
    ("body", "kind"),
    [
        ("always_ff @(posedge clk) q <= d;", DriverKind.SEQUENTIAL),
        ("always_comb q = d;", DriverKind.COMBINATIONAL),
        ("always_latch if (a) q = d;", DriverKind.ALWAYS),
        ("initial q = 0;", DriverKind.INITIAL),
        ("assign r = d;", DriverKind.CONTINUOUS),
        ("assign r = a ? d : 1'bz;", DriverKind.TRISTATE_CONTINUOUS),
    ],
)
def test_a_keyword_states_the_kind(body: str, kind: str) -> None:
    result = _classify(body)

    assert result.status is Statedness.STATED
    assert result.value == kind


@pytest.mark.parametrize(
    ("body", "kind"),
    [
        ("always @(posedge clk) q <= d;", DriverKind.SEQUENTIAL),
        ("always @(posedge clk or negedge a) q <= d;", DriverKind.SEQUENTIAL),
        ("always @(a or d) q = d;", DriverKind.COMBINATIONAL),
        ("always @* q = d;", DriverKind.COMBINATIONAL),
        ("always @(*) q = d;", DriverKind.COMBINATIONAL),
    ],
)
def test_a_plain_always_implies_a_kind_from_its_sensitivity_list(body: str, kind: str) -> None:
    result = _classify(body)

    assert result.status is Statedness.IMPLIED
    assert result.value == kind
    assert not result.is_stated
    assert result.has_value


@pytest.mark.parametrize("body", ["always #5 q = ~q;", "always q = d;", "always wait (a) q = d;", "final q = 0;"])
def test_a_block_with_no_sensitivity_list_and_no_keyword_has_no_kind(body: str) -> None:
    result = _classify(body)

    assert result.status is Statedness.SILENT
    assert result.value is None
    assert not result.has_value
