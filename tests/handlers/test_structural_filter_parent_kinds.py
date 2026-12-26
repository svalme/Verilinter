"""The structural-name filter tries only the predicates that can say yes under the kind of an identifier's parent.

Every default predicate reads the parent of the identifier and answers no under any parent kind but its own, so an identifier
under another kind (almost every identifier) needs no predicate but the one that asks about the call around it. The filter
reads the parent kind once and tries the predicates listed for it. The tests compare it with trying every predicate, at every
identifier of a source with each construct and of the breadth sources, and check that no predicate says yes under a kind it
does not list."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.handlers.identifier_name.structural_reference_filter import (
    DEFAULT_STRUCTURAL_NAME_PREDICATES,
    StructuralReferenceFilter,
)
from src.pkg.parser.node_access import kind_of
from src.pkg.parser.parse import parse_file
from src.pkg.parser.syntax import PREDICATE_PARENT_KINDS, parent_of
from src.pkg.parser.syntax_kinds import IDENTIFIER_NAME_KIND
from src.pkg.parser.traversal.preorder import preorder
from src.pkg.parser._syntax_queries.procedural.syntax_walks import syntax_children

SOURCE = """
package pkg; typedef int my_t; function automatic int f(int x); return x; endfunction endpackage
module leaf #(parameter P = 1) (input logic a); endmodule
module chk (input logic a); endmodule
bind leaf chk c0 (.a(a));
class base; endclass
class derived extends base; endclass
class pderived extends pkg::base_t; endclass
module top (input logic clk, input logic [3:0] a, b);
  import pkg::*;
  typedef struct packed { logic p; logic q; } s_t;
  my_t v; pkg::my_t w; s_t s; logic [3:0] arr; int n;
  task t0; endtask
  function void g(); endfunction
  extern function int proto(int z);
  leaf #(.P(1)) u (.a(s.p));
  defparam u.P = 2;
  covergroup cg @(posedge clk); cpx: coverpoint a; cpy: coverpoint b; crs: cross cpx, cpy; endgroup
  initial begin : blk
    t0;
    n = pkg::f(2);
    n = $bits(s) + $size(arr);
    disable blk;
    disable top.blk;
    arr = '{default: 0};
    s = '{p: 1'b1, q: 1'b0};
    n = s.p + pkg::P1 + a[0] + g();
  end
endmodule
"""


def _identifiers(path: Path) -> list[object]:
    return [node for node in preorder(parse_file(str(path)).root, syntax_children) if kind_of(node) == IDENTIFIER_NAME_KIND]


@pytest.fixture(scope="module")
def identifiers(tmp_path_factory: pytest.TempPathFactory) -> list[object]:
    path = tmp_path_factory.mktemp("src") / "design.sv"
    path.write_text(SOURCE, encoding="utf-8")
    found = _identifiers(path)
    for source in sorted(Path(__file__).resolve().parents[1].joinpath("breadth").rglob("*.sv"))[::6]:
        found.extend(_identifiers(source))
    return found


def test_the_filter_agrees_with_trying_every_predicate_at_every_identifier(identifiers: list[object]) -> None:
    structural = StructuralReferenceFilter()
    assert len(identifiers) > 300
    hits = 0
    for raw in identifiers:
        expected = any(predicate(raw) for predicate in DEFAULT_STRUCTURAL_NAME_PREDICATES)
        hits += expected
        assert structural.is_structural_reference(raw) is expected
    assert hits >= 15, "the sources did not reach the structural names"


def test_no_predicate_says_yes_under_a_parent_kind_it_does_not_list(identifiers: list[object]) -> None:
    said_yes: dict[str, int] = {}
    for raw in identifiers:
        for predicate, kinds in PREDICATE_PARENT_KINDS.items():
            if predicate(raw):
                said_yes[predicate.__name__] = said_yes.get(predicate.__name__, 0) + 1
                assert kind_of(parent_of(raw)) in kinds, (predicate.__name__, kind_of(parent_of(raw)))
    assert len(said_yes) >= 7, said_yes


def test_every_default_predicate_is_listed_or_asks_about_the_call() -> None:
    unlisted = {p.__name__ for p in DEFAULT_STRUCTURAL_NAME_PREDICATES if p not in PREDICATE_PARENT_KINDS}
    assert unlisted == {"is_type_query_argument"}


def test_a_predicate_given_by_the_caller_is_tried_for_every_identifier() -> None:
    seen: list[object] = []

    def custom(raw: object) -> bool:
        seen.append(raw)
        return False

    filter_ = StructuralReferenceFilter(predicates=[custom, *DEFAULT_STRUCTURAL_NAME_PREDICATES])
    for raw in (object(), None):
        filter_.is_structural_reference(raw, None)
    assert len(seen) == 2
