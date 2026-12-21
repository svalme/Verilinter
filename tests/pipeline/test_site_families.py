"""The registry of Stage 2 site families: one entry for each family, and a collector that looks only at the families it is asked for."""
from __future__ import annotations

from src.pkg.analysis.assignments.width_sites import WidthSiteFamily
from src.pkg.parser.parse import parse_text
from src.pkg.pipeline.site_families import ALL_FAMILIES, SITE_FAMILIES
from src.pkg.pipeline.workers import lint_single_tree

SOURCE = """
module m #(parameter W = 4) (input logic [W-1:0] a, output logic [3:0] y);
  logic [7:0] wide;
  always_comb begin
    wide = a;
    if (a == 4'd1) y = a << 1; else y = wide[3:0] / 2;
  end
endmodule
"""


def test_every_family_has_exactly_one_entry_in_the_order_of_the_stored_payloads() -> None:
    assert [spec.family for spec in SITE_FAMILIES] == list(WidthSiteFamily)
    assert ALL_FAMILIES == frozenset(WidthSiteFamily)


def _families_collected(families: set[WidthSiteFamily]) -> set[str]:
    result = lint_single_tree("m.sv", parse_text(SOURCE, name="m.sv"), site_families=frozenset(families))
    return {payload["family"] for payload in result.width_sites}


def test_a_family_not_asked_for_collects_nothing() -> None:
    assert _families_collected(set()) == set()
    assert _families_collected({WidthSiteFamily.SHIFT}) == {"shift"}
    assert _families_collected({WidthSiteFamily.COMPARISON, WidthSiteFamily.DIV_MOD}) == {"comparison", "div_mod"}


def test_all_families_collect_each_family_the_source_holds() -> None:
    found = _families_collected(set(WidthSiteFamily))
    assert {"assignment", "comparison", "shift", "div_mod", "select"} <= found
