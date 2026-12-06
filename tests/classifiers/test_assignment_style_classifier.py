"""`classify_assignment_style` states a style from the operator of a procedural assignment; loop control and `assign` state none."""
from __future__ import annotations

import pyslang as sl
import pytest

from src.pkg.classifiers.assignment_style import AssignmentStyle
from src.pkg.classifiers.assignment_style import classify_assignment_style
from src.pkg.classifiers.classification import Classification, Statedness


def _assignments(body: str) -> list[Classification[str]]:
    tree = sl.SyntaxTree.fromText(f"module m(input logic clk, d, output logic q, r); logic [3:0] i, x; {body} endmodule")
    found = []

    def walk(node) -> None:
        if node.kind.name.endswith("AssignmentExpression") or node.kind.name == "PostincrementExpression":
            found.append(classify_assignment_style(node))
        for child in node:
            if child is not None and isinstance(child, sl.SyntaxNode):
                walk(child)

    walk(tree.root)
    return found


def test_blocking_operator_states_a_blocking_style() -> None:
    [result] = _assignments("always_comb q = d;")

    assert result.status is Statedness.STATED
    assert result.value is AssignmentStyle.BLOCKING


def test_nonblocking_operator_states_a_nonblocking_style() -> None:
    [result] = _assignments("always_ff @(posedge clk) q <= d;")

    assert result.status is Statedness.STATED
    assert result.value is AssignmentStyle.NONBLOCKING


def test_compound_assignment_is_blocking() -> None:
    [result] = _assignments("always_comb begin x = 0; x += 1; end")[1:]

    assert result.value is AssignmentStyle.BLOCKING


def test_loop_header_assignments_state_no_style() -> None:
    results = _assignments("always_ff @(posedge clk) for (i = 0; i < 4; i = i + 1) x[i] <= d;")

    assert [r.status for r in results] == [Statedness.SILENT, Statedness.SILENT, Statedness.STATED]
    assert results[2].value is AssignmentStyle.NONBLOCKING


def test_loop_body_assignment_with_the_same_operator_states_its_style() -> None:
    results = _assignments("always_comb for (i = 0; i < 4; i++) x = i;")

    assert [r.value for r in results if r.is_stated] == [AssignmentStyle.BLOCKING]


def test_loop_generate_header_states_no_style() -> None:
    results = _assignments("genvar g; for (g = 0; g < 2; g = g + 1) begin : b end")

    assert results and all(r.status is Statedness.SILENT for r in results)


def test_continuous_assign_states_no_style() -> None:
    assert [r.status for r in _assignments("assign r = d;")] == [Statedness.SILENT]
