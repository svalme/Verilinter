"""Proposed depth tests for rewritten procedural and control-flow walks.

Each test verifies that a legal design generates identical finding counts across
increasing procedural nesting depths without truncation.

Covers:
- Row 10: Chained if / else if statements (clocked reset analysis)
- Row 11: Deeply nested if / else statements (branch signature extraction)
- Row 12: For-loop variable resolution in deeply nested named blocks
- Row 13: Combinational read-before-write analysis across conditional branches
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.engine import analyze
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


def _generate_if_elseif_chain(depth: int) -> str:
    branches = []
    for i in range(depth):
        cond = "rst_i" if i == 0 else f"cond_{i}_i"
        stmt = "if" if i == 0 else "else if"
        branches.append(f"    {stmt} ({cond}) begin\n      q_o <= 1'b0;\n    end")
    branches.append("    else begin\n      q_o <= d_i;\n    end")
    body = "\n".join(branches)
    signals = "".join(f"  input wire cond_{i}_i,\n" for i in range(1, depth))
    return (
        f"{HEADER}module m (\n"
        f"  input wire clk_i,\n"
        f"  input wire rst_i,\n"
        f"  input wire d_i,\n"
        f"{signals}"
        f"  output logic q_o\n"
        f");\n"
        f"  always @(posedge clk_i or posedge rst_i) begin\n"
        f"{body}\n"
        f"  end\n"
        f"endmodule\n"
    )


def _generate_nested_if_else(depth: int) -> str:
    inner = "    out_o = in_val_i;\n"
    for i in range(depth - 1, -1, -1):
        inner = (
            f"    if (c_{i}_i) begin\n"
            f"  {inner}"
            f"    end else begin\n"
            f"      out_o = 1'b0;\n"
            f"    end\n"
        )
    signals = "".join(f"  input wire c_{i}_i,\n" for i in range(depth))
    return (
        f"{HEADER}module m (\n"
        f"  input wire in_val_i,\n"
        f"{signals}"
        f"  output logic out_o\n"
        f");\n"
        f"  always_comb begin\n"
        f"{inner}"
        f"  end\n"
        f"endmodule\n"
    )


def _generate_nested_for_loops(depth: int) -> str:
    inner = "    for (int i = 0; i < 32'd4; i++) begin\n      accum_o = accum_o + i;\n    end\n"
    for i in range(depth - 1, -1, -1):
        indent = "  " * (i + 1)
        inner = f"{indent}begin : b_{i}\n{inner}{indent}end\n"
    return f"{HEADER}module m(input int in_i, output int accum_o);\n  always_comb begin\n    accum_o = in_i;\n{inner}  end\nendmodule\n"


def _generate_read_before_write_chain(depth: int) -> str:
    inner = "    tmp = in_val_i;\n    out_o = tmp;\n"
    for i in range(depth - 1, -1, -1):
        inner = f"    if (c_{i}_i) begin\n  {inner}    end\n"
    signals = "".join(f"  input wire c_{i}_i,\n" for i in range(depth))
    return (
        f"{HEADER}module m (\n"
        f"  input wire in_val_i,\n"
        f"{signals}"
        f"  output logic out_o\n"
        f");\n"
        f"  logic tmp;\n"
        f"  always_comb begin\n"
        f"    out_o = 1'b0;\n"
        f"{inner}"
        f"  end\n"
        f"endmodule\n"
    )


@pytest.mark.parametrize(
    ("depth", "budget_s"),
    [
        (10, 2),
        pytest.param(65, 11, marks=pytest.mark.slow, id="depth_65"),
        pytest.param(130, 32, marks=pytest.mark.slow, id="depth_130"),
    ],
    ids=["depth_10", "depth_65", "depth_130"],
)
def test_clocked_reset_chain_depth_findings(tmp_path: Path, depth: int, budget_s: int) -> None:
    """Row 10: Chained if / else if statements evaluate consistently up to depth 130.

    Quadratic scaling in statement traversal causes depths past 130 to exceed 60s.
    Expected findings at depth 10: {"DEEPLY_NESTED_BLOCK": 1}.
    Findings at all depths equal depth 10 findings.
    """
    counts, truncations = _codes_and_truncations(tmp_path, _generate_if_elseif_chain(depth), budget_s)
    assert counts == {"DEEPLY_NESTED_BLOCK": 1}
    assert truncations == []


@pytest.mark.parametrize(
    ("depth", "budget_s"),
    [
        (10, 2),
        pytest.param(65, 33, marks=pytest.mark.slow, id="depth_65"),
        pytest.param(130, 150, marks=pytest.mark.slow, id="depth_130"),
    ],
    ids=["depth_10", "depth_65", "depth_130"],
)
def test_branch_signature_depth_findings(tmp_path: Path, depth: int, budget_s: int) -> None:
    """Row 11: Deeply nested if / else statements extract branch signatures up to depth 130.

    Quadratic scaling in branch path extraction causes depths past 130 to exceed 60s.
    Expected findings at depth 10: {"DEEPLY_NESTED_BLOCK": 2}.
    Findings at all depths equal depth 10 findings.
    """
    counts, truncations = _codes_and_truncations(tmp_path, _generate_nested_if_else(depth), budget_s)
    assert counts == {"DEEPLY_NESTED_BLOCK": 2}
    assert truncations == []


@pytest.mark.parametrize(
    ("depth", "budget_s"),
    [
        (10, 2),
        (65, 2),
        (130, 4),
        pytest.param(300, 14, marks=pytest.mark.slow, id="depth_300"),
        pytest.param(900, 88, marks=pytest.mark.slow, id="depth_900"),
    ],
    ids=["depth_10", "depth_65", "depth_130", "depth_300", "depth_900"],
)
def test_nested_block_loop_var_depth_findings(tmp_path: Path, depth: int, budget_s: int) -> None:
    """Row 12: Loop variable resolution within nested block scopes scales up to depth 900.

    Expected findings at depth 10: {"DEEPLY_NESTED_BLOCK": 1, "NO_FOR_LOOP": 1}.
    Findings at all depths equal depth 10 findings.
    """
    counts, truncations = _codes_and_truncations(tmp_path, _generate_nested_for_loops(depth), budget_s)
    assert counts == {"DEEPLY_NESTED_BLOCK": 1, "NO_FOR_LOOP": 1}
    assert truncations == []


@pytest.mark.parametrize(
    ("depth", "budget_s"),
    [
        (10, 2),
        pytest.param(65, 14, marks=pytest.mark.slow, id="depth_65"),
        pytest.param(130, 46, marks=pytest.mark.slow, id="depth_130"),
    ],
    ids=["depth_10", "depth_65", "depth_130"],
)
def test_read_before_write_depth_findings(tmp_path: Path, depth: int, budget_s: int) -> None:
    """Row 13: Combinational read-before-write analysis evaluates across branches up to depth 130.

    Branch combinatorial path state accumulates quadratically, bounding practical execution at 130.
    Expected findings at depth 10: {"DEEPLY_NESTED_BLOCK": 1}.
    Findings at all depths equal depth 10 findings.
    """
    counts, truncations = _codes_and_truncations(tmp_path, _generate_read_before_write_chain(depth), budget_s)
    assert counts == {"DEEPLY_NESTED_BLOCK": 1}
    assert truncations == []
