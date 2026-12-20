"""Proposed depth tests for rewritten expression walks.

Each test verifies that a legal design generates identical finding counts across
increasing expression depths without truncation.

Covers:
- Row 2: Deeply indexed array selections (element_select)
- Row 3: Deeply nested ternary operators (conditional expressions)
- Row 4: Constant evaluation sums across parameters
- Row 6: Localparam topological worklist dependency chains
- Row 9: Deeply nested $bits system function calls

Note: Row 1 (unwrap_parentheses) and Row 7 (nested function calls) are covered
by the neighbor test suite in Verilinter/tests/stress/test_expression_nesting_depth_findings.py.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline.engine import analyze
from tests.support.termination import terminates_within

HEADER = "`timescale 1ns/1ps\n`default_nettype none\n"


def _codes_and_truncations(tmp_path: Path, text: str, budget_s: int) -> tuple[dict[str, int], list[dict]]:
    path = tmp_path / "m.sv"
    path.write_bytes(text.encode("utf-8"))
    with terminates_within(budget_s=budget_s):
        result = analyze([path])
    counts: dict[str, int] = {}
    for diagnostic in result.diagnostics:
        code = diagnostic["code"]
        counts[code] = counts.get(code, 0) + 1
    return counts, result.truncations


def _generate_nested_selects(depth: int) -> str:
    dims = " [1]" * depth
    selects = "[0]" * depth
    return f"{HEADER}module m(input wire{dims} arr_i, output wire out_o);\n  assign out_o = arr_i{selects};\nendmodule\n"


def _generate_nested_ternary(depth: int) -> str:
    expr = "1'b0"
    for _ in range(depth):
        expr = f"(c_i ? 1'b1 : {expr})"
    return f"{HEADER}module m(input wire c_i, output wire out_o);\n  assign out_o = {expr};\nendmodule\n"


def _generate_param_sum(count: int) -> str:
    params = [f"  localparam int P_{i} = {i};" for i in range(count)]
    terms = " + ".join(f"P_{i}" for i in range(count))
    return (
        f"{HEADER}module m(output wire [31:0] bus_o);\n"
        + "\n".join(params)
        + f"\n  localparam int TOTAL = {terms};\n  assign bus_o = TOTAL;\nendmodule\n"
    )


def _generate_localparam_chain(count: int) -> str:
    lines = [f"  localparam int P_0 = 1;"]
    for i in range(1, count):
        lines.append(f"  localparam int P_{i} = P_{i-1} + 1;")
    lines.append(f"  assign bus_o = P_{count-1};")
    return f"{HEADER}module m(output wire [31:0] bus_o);\n" + "\n".join(lines) + "\nendmodule\n"


def _generate_nested_bits(depth: int) -> str:
    expr = "32'd0"
    for _ in range(depth):
        expr = f"$bits({expr} + 32'd1)"
    return f"{HEADER}module m(output logic signed [31:0] sig_o);\n  assign sig_o = {expr};\nendmodule\n"


@pytest.mark.parametrize(
    ("depth", "budget_s"),
    [
        (10, 2),
        (65, 2),
        (130, 2),
        (300, 3),
        pytest.param(900, 25, marks=pytest.mark.slow, id="depth_900"),
    ],
    ids=["depth_10", "depth_65", "depth_130", "depth_300", "depth_900"],
)
def test_element_select_unwrapping_depth_findings(tmp_path: Path, depth: int, budget_s: int) -> None:
    """Row 2: element_select unwrapping yields clean results up to depth 900.

    Dimension size is bounded to 1 to avoid exceeding total packed bit limit.
    Expected findings at depth 10: {}. Findings at all depths equal depth 10 findings.
    """
    counts, truncations = _codes_and_truncations(tmp_path, _generate_nested_selects(depth), budget_s)
    assert counts == {}
    assert truncations == []


@pytest.mark.parametrize(
    ("depth", "budget_s"),
    [
        (10, 2),
        (65, 6),
        pytest.param(130, 18, marks=pytest.mark.slow, id="depth_130"),
        pytest.param(300, 65, marks=pytest.mark.slow, id="depth_300"),
    ],
    ids=["depth_10", "depth_65", "depth_130", "depth_300"],
)
def test_nested_ternary_depth_findings(tmp_path: Path, depth: int, budget_s: int) -> None:
    """Row 3: Chained ternary operators evaluate without truncation up to depth 300.

    Depth 900 reaches the front-end parser recursion limit in Slang and is excluded.
    Expected findings at depth 10: {}. Findings at all depths equal depth 10 findings.
    """
    counts, truncations = _codes_and_truncations(tmp_path, _generate_nested_ternary(depth), budget_s)
    assert counts == {}
    assert truncations == []


@pytest.mark.parametrize(
    ("count", "budget_s"),
    [
        (10, 2),
        (65, 5),
        pytest.param(130, 11, marks=pytest.mark.slow, id="count_130"),
        pytest.param(300, 40, marks=pytest.mark.slow, id="count_300"),
    ],
    ids=["count_10", "count_65", "count_130", "count_300"],
)
def test_parameter_arithmetic_sum_depth_findings(tmp_path: Path, count: int, budget_s: int) -> None:
    """Row 4: Constant evaluation sums across multi-term parameter expressions up to 300 terms.

    Depth 900 exceeds 60s in constant evaluation and is excluded.
    Expected findings at count 10: {}. Findings at all counts equal count 10 findings.
    """
    counts, truncations = _codes_and_truncations(tmp_path, _generate_param_sum(count), budget_s)
    assert counts == {}
    assert truncations == []


@pytest.mark.parametrize(
    ("count", "budget_s"),
    [
        (10, 2),
        (65, 3),
        (130, 9),
        pytest.param(300, 15, marks=pytest.mark.slow, id="count_300"),
    ],
    ids=["count_10", "count_65", "count_130", "count_300"],
)
def test_localparam_worklist_depth_findings(tmp_path: Path, count: int, budget_s: int) -> None:
    """Row 6: Topological worklist dependencies resolve consistently up to 300 parameters.

    Expected findings at count 10: {}. Findings at all counts equal count 10 findings.
    """
    counts, truncations = _codes_and_truncations(tmp_path, _generate_localparam_chain(count), budget_s)
    assert counts == {}
    assert truncations == []


@pytest.mark.parametrize(
    ("depth", "budget_s"),
    [
        (10, 2),
        (65, 2),
        (130, 4),
        (250, 7),
        (300, 8),
    ],
    ids=["depth_10", "depth_65", "depth_130", "depth_250", "depth_300"],
)
def test_nested_bits_call_depth_findings(tmp_path: Path, depth: int, budget_s: int) -> None:
    """Row 9: Deeply nested $bits system function calls evaluate up to parser depth 300.

    Expected findings at depth 10: {}. Findings at all depths equal depth 10 findings.
    """
    counts, truncations = _codes_and_truncations(tmp_path, _generate_nested_bits(depth), budget_s)
    assert counts == {}
    assert truncations == []
