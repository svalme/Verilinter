"""The site collector asks a family only at the node kinds the family lists, and that loses no site.

`SiteFamilySpec.kinds` is a claim for each family: at a node of any other kind the family has no site. A kind missing from
the list is a lost site and a lost finding, and nothing else would notice, so the collector is compared with one that asks
every family at every node, on the breadth files of two of the families' folders and one source that reaches the rest."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.parser.parse import parse_file
from src.pkg.pipeline import site_collector
from src.pkg.pipeline.site_families import ALL_FAMILIES, SITE_FAMILIES
from src.pkg.pipeline.workers import lint_single_tree

BREADTH = Path(__file__).resolve().parents[1] / "breadth"
FOLDERS = ("arrays_and_indexing", "operators_and_expressions")  # the other folders of the families' rules were compared once, with the same result

# One source with a site of every family the folders above reach little: a declaration with an initializer, a port connection,
# a call argument and an array-new initializer.
MIXED = """
package p; function automatic logic [3:0] f(input logic [3:0] a); return a; endfunction endpackage
module leaf(input logic [3:0] i, output logic [3:0] o); assign o = i; endmodule
module top(input logic [7:0] w, output logic [3:0] y);
  logic [3:0] n = w;
  int arr[];
  initial arr = new[4](arr);
  logic [3:0] t;
  leaf u(.i(w), .o(t));
  always_comb y = p::f(w) + t + n;
endmodule
"""


def _every_family_at_every_node(self, vnode, ctx):
    visit = self._visit
    visit.at(vnode, ctx)
    for spec in self._specs:
        self._sites[spec.family].extend(spec.sites_at(visit))


class _NoRules:
    """A rule runner that reports nothing, so the time goes to the walk and the collector, which are what is compared."""

    def check(self, *_args, **_kwargs) -> list:
        return []


def _payloads(path: Path) -> list[dict]:
    tree = parse_file(path)
    return lint_single_tree(str(path), tree, rule_runner_inst=_NoRules(), site_families=ALL_FAMILIES).width_sites


def _files() -> list[Path]:
    return sorted(path for folder in FOLDERS for path in (BREADTH / folder).glob("*.sv") if path.is_file())


def test_the_breadth_files_of_the_site_rules_are_found() -> None:
    assert len(_files()) >= 10


def test_asking_by_kind_finds_the_sites_that_asking_everywhere_finds(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    mixed = tmp_path / "mixed.sv"
    mixed.write_text(MIXED, encoding="utf-8")
    files = [*_files(), mixed]
    by_kind = {path: _payloads(path) for path in files}
    monkeypatch.setattr(site_collector.WidthSiteCollector, "observe", _every_family_at_every_node)
    everywhere = {path: _payloads(path) for path in files}
    assert {path: payloads for path, payloads in by_kind.items() if payloads != everywhere[path]} == {}
    assert sum(len(payloads) for payloads in by_kind.values()) > 30
    assert len(by_kind[mixed]) >= 5


def test_every_family_lists_at_least_one_kind() -> None:
    assert all(spec.kinds for spec in SITE_FAMILIES)


def test_a_family_is_not_asked_at_nodes_it_has_no_site_at(tmp_path: Path) -> None:
    """The asks of a family follow the nodes of its kinds, not the nodes of the file: a file with many nodes and no shift,
    division, comparison or case statement asks those families nothing."""
    from tests.support.pass_counting import count_calls

    lines = "".join(f"  assign y{i} = a + {i};\n" for i in range(40))
    decls = "".join(f"  wire [7:0] y{i};\n" for i in range(40))
    path = tmp_path / "plain.sv"
    path.write_text(f"module m(input wire [7:0] a);\n{decls}{lines}endmodule\n", encoding="utf-8")
    tree = parse_file(path)
    names = [f"site_families.py:{name}" for name in ("_shifts", "_div_mods", "_comparisons", "_case_items", "_selects", "_assignments")]
    counts = count_calls(lambda: lint_single_tree(str(path), tree, rule_runner_inst=_NoRules(), site_families=ALL_FAMILIES), names)
    assert counts["site_families.py:_shifts"] == counts["site_families.py:_div_mods"] == 0
    assert counts["site_families.py:_comparisons"] == counts["site_families.py:_case_items"] == counts["site_families.py:_selects"] == 0
    assert counts["site_families.py:_assignments"] >= 40
