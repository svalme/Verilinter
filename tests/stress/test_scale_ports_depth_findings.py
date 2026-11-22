"""Proposed scale, port connection, and cycle-guard tests.

Each test verifies that a legal design generates identical finding counts across
increasing scale and port connection depths without truncation, and verifies
cycle guard immunity.

Covers:
- Row 15: Large module body scale tests (continuous wire connection chain)
- Row 16: Module instance port connection chains (up to compiler instance limit 128)
- Part B: Cycle guard verification for Scope and Context ancestry traversals
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from src.pkg.engine import analyze
from src.pkg.parser._syntax_queries.expressions.symbol_resolution import resolve_symbol_in_scope
from src.pkg.walk.context import Context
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


def _generate_large_body(count: int) -> str:
    lines = [f"  wire [7:0] w_0_w = in_i;"]
    for i in range(1, count):
        lines.append(f"  wire [7:0] w_{i}_w = w_{i-1}_w;")
    lines.append(f"  assign out_o = w_{count-1}_w;")
    body = "\n".join(lines)
    return f"{HEADER}module m(input wire [7:0] in_i, output wire [7:0] out_o);\n{body}\nendmodule\n"


def _generate_port_chain_files(depth: int, base_dir: Path) -> list[Path]:
    for f in base_dir.glob("*.sv"):
        f.unlink()
    paths = []
    for i in range(depth):
        next_mod = f"sub_{i+1}" if i + 1 < depth else ""
        sub_inst = (
            f"  {next_mod} u_sub (.in_sig_i(in_sig_i), .out_sig_o(out_sig_o));"
            if next_mod
            else "  assign out_sig_o = in_sig_i;"
        )
        code = (
            f"{HEADER}module sub_{i} (\n"
            f"  input wire [7:0] in_sig_i,\n"
            f"  output wire [7:0] out_sig_o\n"
            f");\n"
            f"{sub_inst}\n"
            f"endmodule\n"
        )
        p = base_dir / f"sub_{i}.sv"
        p.write_text(code, encoding="utf-8")
        paths.append(p)
    top_code = (
        f"{HEADER}module top (\n"
        f"  input wire [7:0] in_top_i,\n"
        f"  output wire [7:0] out_top_o\n"
        f");\n"
        f"  sub_0 u_top (.in_sig_i(in_top_i), .out_sig_o(out_top_o));\n"
        f"endmodule\n"
    )
    p_top = base_dir / "top.sv"
    p_top.write_text(top_code, encoding="utf-8")
    paths.append(p_top)
    return paths


@pytest.mark.parametrize(
    ("count", "budget_s"),
    [
        (10, 2),
        (65, 4),
        (130, 7),
        pytest.param(300, 16, marks=pytest.mark.slow, id="count_300"),
    ],
    ids=["count_10", "count_65", "count_130", "count_300"],
)
def test_large_module_body_scale_findings(tmp_path: Path, count: int, budget_s: int) -> None:
    """Row 15: Flat module body walk with sequential wire definitions scales linearly.

    Expected findings at count 10: {}. Findings at all counts equal count 10 findings.
    """
    path = tmp_path / "m.sv"
    path.write_bytes(_generate_large_body(count).encode("utf-8"))
    counts, truncations = _codes_and_truncations([path], budget_s)
    assert counts == {}
    assert truncations == []


@pytest.mark.parametrize(
    ("depth", "budget_s"),
    [
        (10, 3),
        pytest.param(65, 14, marks=pytest.mark.slow, id="depth_65"),
        pytest.param(120, 25, marks=pytest.mark.slow, id="depth_120"),
    ],
    ids=["depth_10", "depth_65", "depth_120"],
)
def test_port_connection_chain_depth_findings(tmp_path: Path, depth: int, budget_s: int) -> None:
    """Row 16: Module port connection chain evaluated up to compiler limit 128.

    Slang compiler enforces a hard instance depth ceiling of 128 (MaxInstanceDepthExceeded),
    bounding instance tests to depth 120.
    Expected findings at depth 10: {}. Findings at all depths equal depth 10 findings.
    """
    paths = _generate_port_chain_files(depth, tmp_path)
    counts, truncations = _codes_and_truncations(paths, budget_s)
    assert counts == {}
    assert truncations == []


def test_scope_symbol_resolution_cycle_guard() -> None:
    """Part B: Verify resolve_symbol_in_scope terminates safely on cyclical scopes."""
    scope1 = SimpleNamespace(parent=None, lookup=lambda name: None)
    scope2 = SimpleNamespace(parent=scope1, lookup=lambda name: None)
    scope1.parent = scope2

    target_name = "non_existent_var"
    with terminates_within(budget_s=2):
        result = resolve_symbol_in_scope(scope2, target_name)
    assert result is None

    scope_self = SimpleNamespace(parent=None, lookup=lambda name: None)
    scope_self.parent = scope_self
    with terminates_within(budget_s=2):
        result_self = resolve_symbol_in_scope(scope_self, target_name)
    assert result_self is None


def test_context_iter_ancestors_cycle_guard() -> None:
    """Part B: Verify Context.iter_ancestors terminates safely on cyclical contexts."""
    ctx1 = Context(_vnode=SimpleNamespace(), _parent=None)
    ctx2 = Context(_vnode=SimpleNamespace(), _parent=ctx1)
    ctx1._parent = ctx2

    with terminates_within(budget_s=2):
        ancestors = list(ctx2.iter_ancestors())
    assert len(ancestors) == 2

    ctx_self = Context(_vnode=SimpleNamespace(), _parent=None)
    ctx_self._parent = ctx_self
    with terminates_within(budget_s=2):
        ancestors_self = list(ctx_self.iter_ancestors())
    assert len(ancestors_self) == 1
