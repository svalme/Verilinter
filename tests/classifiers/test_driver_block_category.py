"""`driver_block_category` names what owns the writes of a driver block, as a `DriverKind` member."""
from __future__ import annotations

from types import SimpleNamespace

import pyslang as sl
import pytest

from src.pkg.classifiers.block_kind import classify_block_kind, driver_block_category
from src.pkg.semantic.driver_kind import DriverKind

_BLOCKS = (
    "AlwaysBlock", "AlwaysFFBlock", "AlwaysCombBlock", "AlwaysLatchBlock", "InitialBlock", "FinalBlock",
    "ContinuousAssign", "TaskDeclaration",
)


def _first_block(body: str):
    tree = sl.SyntaxTree.fromText(f"module m(input logic clk, a, d, output logic q, r); {body} endmodule")
    found = []

    def walk(node) -> None:
        if node.kind.name in _BLOCKS:
            found.append(node)
        for child in node:
            if child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    return found[0]


CASES = [
    ("always_ff @(posedge clk) q <= d;", DriverKind.SEQUENTIAL),
    ("always @(posedge clk) q <= d;", DriverKind.SEQUENTIAL),
    ("always_comb q = d;", DriverKind.COMBINATIONAL),
    ("always @(a or d) q = d;", DriverKind.COMBINATIONAL),
    ("always_latch if (a) q = d;", DriverKind.ALWAYS),
    ("always #5 q = ~q;", DriverKind.ALWAYS),
    ("initial q = 0;", DriverKind.INITIAL),
    ("assign r = d;", DriverKind.CONTINUOUS),
    ("assign r = a ? d : 1'bz;", DriverKind.TRISTATE_CONTINUOUS),
    ("task t; q = d; endtask", DriverKind.TASK),
    ("final $display(\"done\");", DriverKind.OTHER),
]


@pytest.mark.parametrize(("body", "kind"), CASES)
def test_each_block_is_named_by_a_driver_kind_member(body: str, kind: DriverKind) -> None:
    category = driver_block_category(SimpleNamespace(raw=_first_block(body)))

    assert category is kind


@pytest.mark.parametrize(("body", "kind"), CASES)
def test_what_the_classifier_reports_is_a_driver_kind_member_or_nothing(body: str, kind: DriverKind) -> None:
    result = classify_block_kind(_first_block(body))

    assert result.value is None or isinstance(result.value, DriverKind)
    if result.has_value:
        assert result.value is kind
