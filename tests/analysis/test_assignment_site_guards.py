"""Stage 1 guards of assignment width-check sites: the conditions an assignment sits under, and the condition of a `?:` right side."""
from __future__ import annotations

from pathlib import Path

from src.pkg.analysis.assignments.width_sites import AssignmentWidthSite
from src.pkg.analysis.expressions.width_shapes.model import ConditionalShape, Leaf
from tests.support.width_site_helpers import sites_of, write

GUARDED = """module m #(parameter bit EN = 1'b0)(input logic sel_i);
  logic [3:0] y; logic [7:0] w;
  always_comb begin
    if (EN) y = w;
    else y = 4'd1;
    case (sel_i)
      1'b0: y = w;
      default: y = 4'd2;
    endcase
    if (sel_i) begin
      if (EN) y = EN ? w : 4'd3;
    end
  end
  assign w = EN ? 8'd1 : 8'd2;
endmodule
"""


def _site_on_line(sites: list[AssignmentWidthSite], line: int) -> AssignmentWidthSite:
    return next(site for site in sites if site.position.line == line)


def test_an_assignment_in_an_if_arm_records_the_condition_and_the_arm(tmp_path: Path) -> None:
    sites = sites_of(write(tmp_path, "g.sv", GUARDED))
    taken, other = _site_on_line(sites, 4), _site_on_line(sites, 5)
    assert [guard.when for guard in taken.guards] == [True]
    assert [guard.when for guard in other.guards] == [False]
    assert taken.guards[0].condition == other.guards[0].condition


def test_a_case_item_gives_no_guard(tmp_path: Path) -> None:
    sites = sites_of(write(tmp_path, "g.sv", GUARDED))
    assert _site_on_line(sites, 7).guards == () and _site_on_line(sites, 8).guards == ()


def test_guards_are_listed_innermost_first(tmp_path: Path) -> None:
    site = _site_on_line(sites_of(write(tmp_path, "g.sv", GUARDED)), 11)
    assert [guard.when for guard in site.guards] == [True, True]
    assert site.guards[0].condition != site.guards[1].condition


def test_a_conditional_right_side_keeps_its_condition_and_is_not_a_guard(tmp_path: Path) -> None:
    site = _site_on_line(sites_of(write(tmp_path, "g.sv", GUARDED)), 14)
    assert site.guards == ()
    assert isinstance(site.rhs, ConditionalShape) and isinstance(site.rhs.condition, Leaf)


def test_guards_and_conditions_survive_the_stored_form(tmp_path: Path) -> None:
    for site in sites_of(write(tmp_path, "g.sv", GUARDED)):
        assert AssignmentWidthSite.from_payload(site.to_payload()) == site
