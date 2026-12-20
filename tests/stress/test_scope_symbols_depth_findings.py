"""Proposed depth tests for rewritten scope and symbol walks.

Each test verifies that a legal design generates identical finding counts across
increasing scope hierarchy depths without truncation.

Covers:
- Row 5: Scope chain hierarchical name lookup (resolve_symbol_in_scope)
- Row 8: Hierarchical instance path defparam overrides (up to compiler instance limit 128)

Note:
- Row 7 (nested function calls) is covered by Verilinter/tests/stress/test_expression_nesting_depth_findings.py.
- Row 14 (iter_ancestors) is covered by Verilinter/tests/stress/test_nesting_depth_findings.py.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.pipeline.engine import analyze
from tests.support.termination import terminates_within

HEADER = "`timescale 1ns/1ps\n`default_nettype none\n"


def _codes_and_truncations(paths: list[Path], budget_s: int) -> tuple[dict[str, int], list[dict]]:
    with terminates_within(budget_s=budget_s):
        result = analyze(paths)
    counts: dict[str, int] = {}
    for diagnostic in result.diagnostics:
        code = diagnostic["code"]
        counts[code] = counts.get(code, 0) + 1
    return counts, result.truncations


def _generate_nested_scopes(depth: int) -> str:
    opens = "".join(f"    begin : b_{i}\n" for i in range(depth))
    closes = "".join(f"    end\n" for _ in range(depth))
    return (
        f"{HEADER}module m (input wire [7:0] top_var_i, output logic [7:0] y_o);\n"
        f"  always_comb begin\n"
        f"{opens}"
        f"      y_o = top_var_i;\n"
        f"{closes}"
        f"  end\n"
        f"endmodule\n"
    )


def _generate_defparam_files(depth: int, base_dir: Path) -> list[Path]:
    for f in base_dir.glob("*.sv"):
        f.unlink()
    paths = []
    for i in range(depth):
        next_inst = (
            f"  sub_{i+1} u_sub();"
            if i + 1 < depth
            else "  parameter int VAL = 1;\n  wire signed [31:0] dummy_w = VAL;\n  wire [31:0] dummy2_w = dummy_w;"
        )
        code = f"{HEADER}module sub_{i};\n{next_inst}\nendmodule\n"
        p = base_dir / f"sub_{i}.sv"
        p.write_text(code, encoding="utf-8")
        paths.append(p)
    defparam_path = ".".join("u_sub" for _ in range(depth - 1)) + ".VAL"
    top_code = (
        f"{HEADER}module top;\n"
        f"  sub_0 u_sub();\n"
        f"  defparam top.{defparam_path} = 2;\n"
        f"endmodule\n"
    )
    p_top = base_dir / "top.sv"
    p_top.write_text(top_code, encoding="utf-8")
    paths.append(p_top)
    return paths


@pytest.mark.parametrize(
    ("depth", "budget_s"),
    [
        (10, 2),
        (65, 2),
        (130, 4),
        pytest.param(300, 14, marks=pytest.mark.slow, id="depth_300"),
        pytest.param(900, 87, marks=pytest.mark.slow, id="depth_900"),
    ],
    ids=["depth_10", "depth_65", "depth_130", "depth_300", "depth_900"],
)
def test_scope_chain_lookup_depth_findings(tmp_path: Path, depth: int, budget_s: int) -> None:
    """Row 5: Hierarchical symbol resolution across nested block scopes scales up to depth 900.

    Expected findings at depth 10: {"DEEPLY_NESTED_BLOCK": 1}.
    Findings at all depths equal depth 10 findings.
    """
    path = tmp_path / "m.sv"
    path.write_bytes(_generate_nested_scopes(depth).encode("utf-8"))
    counts, truncations = _codes_and_truncations([path], budget_s)
    assert counts == {"DEEPLY_NESTED_BLOCK": 1}
    assert truncations == []


@pytest.mark.parametrize(
    ("depth", "budget_s"),
    [
        (10, 2),
        (65, 8),
        pytest.param(120, 17, marks=pytest.mark.slow, id="depth_120"),
    ],
    ids=["depth_10", "depth_65", "depth_120"],
)
def test_hierarchical_defparam_depth_findings(tmp_path: Path, depth: int, budget_s: int) -> None:
    """Row 8: Hierarchical defparam override path walk evaluated up to compiler limit 128.

    Slang compiler enforces a hard instance depth ceiling of 128 (MaxInstanceDepthExceeded),
    bounding instance tests to depth 120.
    Expected findings at depth 10: {"ASSIGNMENT_SIGNEDNESS_MISMATCH": 1, "NO_DEFPARAM": 1, "NO_WRITE_ONLY_VARIABLE": 1}.
    Findings at all depths equal depth 10 findings.
    """
    paths = _generate_defparam_files(depth, tmp_path)
    counts, truncations = _codes_and_truncations(paths, budget_s)
    assert counts == {"ASSIGNMENT_SIGNEDNESS_MISMATCH": 1, "NO_DEFPARAM": 1, "NO_WRITE_ONLY_VARIABLE": 1}
    assert truncations == []
