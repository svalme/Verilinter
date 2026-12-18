"""Every leaf a Stage 2 judgment looks up is a leaf its site names in `leaves()`, for each family of width-check sites.

`leaves()` is what `wanted_of` asks the compiler for and what each judgment uses to place the site and to check a module the
walk's cap left incomplete. A judgment that read a leaf the site did not name would find no entry for it, so the answer would be
unknown for a reason no test shows. The check records the lookups of a design that has a site of every family."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import pytest

from src.pkg.analysis.assignments.width_judgment import LeafFact
from src.pkg.engine import analyze
from src.pkg.rules.width_and_signedness import combination_facts
from src.pkg.rules.width_and_signedness.combination_facts import leaf_key
from src.pkg.vocabulary.runs.analysis_need import AnalysisNeed
from tests.support.width_site_helpers import write

DESIGN = """module child #(parameter int W = 4)(input logic [W-1:0] a_i, output logic [W-1:0] y_o);
  assign y_o = a_i;
endmodule
module m #(parameter int W = 8, parameter bit EN = 1'b1)(
  input logic [W-1:0] a_i, input logic [3:0] n_i, input logic sel_i, output logic [W-1:0] y_o, output logic [3:0] z_o);
  logic [3:0] arr [4];
  logic [W-1:0] shifted, quotient, picked;
  logic [3:0] narrow;
  // assignment with a guard and a conditional right side
  always_comb begin
    narrow = 4'd0;
    if (EN) narrow = sel_i ? a_i : n_i;
  end
  // shift, division, comparison
  assign shifted = a_i << 2;
  assign quotient = a_i / (W - 1);
  assign picked = (a_i < W) ? a_i : '0;
  // index of an unpacked array, a bit select, an indexed part select
  assign z_o = arr[2];
  assign y_o[0] = a_i[3];
  logic [3:0] slice;
  assign slice = a_i[0 +: 4];
  // case items
  always_comb begin
    case (n_i)
      4'd1: picked = '1;
      4'(W): picked = '1;
      default: picked = '0;
    endcase
  end
  // port connection
  child #(.W(W)) u_child (.a_i(a_i), .y_o());
endmodule
"""


@pytest.fixture
def lookups(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """`{module name: [(site, keys the judgment asked for)]}` over a design with a site of every family."""
    import sys

    seen: dict[str, list] = defaultdict(list)
    current: list = [None]

    def recording(fn):
        def wrapper(site, *args, **kwargs):
            current[0] = (type(site).__name__, site, set())
            try:
                return fn(site, *args, **kwargs)
            finally:
                seen[current[0][0]].append(current[0])
                current[0] = None

        return wrapper

    original = combination_facts.facts_of

    def facts_of(combination, scope):
        inner = original(combination, scope)

        def fact(leaf) -> LeafFact | None:
            if current[0] is not None:
                current[0][2].add(leaf_key(leaf))
            return inner(leaf)

        return fact

    for name, module in list(sys.modules.items()):
        if not name.startswith("src.pkg.rules.") or not name.endswith("_stage2"):
            continue
        if getattr(module, "facts_of", None) is original:
            monkeypatch.setattr(module, "facts_of", facts_of)
        for attribute in dir(module):
            if attribute.startswith("judge_") and attribute.endswith("_site") and callable(getattr(module, attribute)):
                monkeypatch.setattr(module, attribute, recording(getattr(module, attribute)))
    path = write(tmp_path, "d.sv", DESIGN)
    analyze([path], jobs=1, use_cache=False, needs=frozenset({AnalysisNeed.ANALYSIS_LIMITS}))
    return seen


FAMILIES = [
    "AssignmentWidthSite",
    "ShiftWidthSite",
    "ComparisonWidthSite",
    "IndexWidthSite",
    "SelectWidthSite",
    "DivModSite",
    "CaseItemsSite",
    "PortConnectionSite",
]


@pytest.mark.parametrize("family", FAMILIES)
def test_a_judgment_looks_up_only_leaves_its_site_names(lookups, family: str) -> None:
    judged = lookups[family]
    assert judged, f"the design has no {family} that was judged"
    for _, site, asked in judged:
        named = {leaf_key(leaf) for leaf in site.leaves()}
        if family == "PortConnectionSite":
            named.add(leaf_key(site.instance))
        assert asked <= named, f"{family} at line {site.position.line} looked up a leaf its leaves() does not name"
