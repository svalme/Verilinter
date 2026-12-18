"""The call argument site family: one site for each written actual argument of a call of a function or task.

A site keeps the expression of the argument and the leaf under which the elaborated design stores the formal the compiler passed
it to. The formal's width, signedness and direction are not read from the file."""
from __future__ import annotations

from pathlib import Path

from src.pkg.analysis.assignments.width_sites import WidthSiteFamily
from src.pkg.analysis.call_arguments.call_argument_sites import CallArgumentSite
from src.pkg.rules.width_and_signedness.combination_facts import leaf_key, wanted_of
from src.pkg.vocabulary.symbols.binding_style import BindingStyle
from tests.support.width_site_helpers import call_argument_sites_of, write

TEXT = """package pk;
  function automatic logic [3:0] pkg_f(input logic [3:0] x); return x; endfunction
endpackage
module top(input logic [7:0] w8, input logic [3:0] w4, input logic signed [3:0] s4, output logic [3:0] r4, output logic [7:0] r8);
  function automatic logic [3:0] f2(input logic [3:0] a = 4'd1, input logic [3:0] b = 4'd2); return a + b; endfunction
  task automatic t(input logic [3:0] a, output logic [3:0] o); o = a; endtask
  always_comb begin
    r4 = f2(w4, (w8));
    r4 = f2(.b(w4 + w4), .a());
    r4 = f2(, s4);
    r4 = pk::pkg_f($signed(w4));
    t(w8, r8[3:0]);
    r4 = $clog2(w8);
    r4 = f2();
  end
endmodule
"""


def _sites(tmp_path: Path) -> list[CallArgumentSite]:
    return call_argument_sites_of(write(tmp_path, "t.sv", TEXT))


def _by_text(tmp_path: Path) -> dict[str, CallArgumentSite]:
    return {site.expr_text: site for site in _sites(tmp_path)}


def test_an_ordered_argument_has_its_position_in_the_list(tmp_path: Path) -> None:
    found = _by_text(tmp_path)
    assert (found["w4"].style, found["w4"].argument_index, found["w4"].formal_name) == (BindingStyle.ORDERED, 0, None)
    assert found["w4"].callee == "f2"


def test_an_empty_position_counts_so_the_index_is_the_formals(tmp_path: Path) -> None:
    assert _by_text(tmp_path)["s4"].argument_index == 1  # `f2(, s4)`: the first position is left empty


def test_a_named_argument_has_the_name_of_its_formal(tmp_path: Path) -> None:
    site = _by_text(tmp_path)["w4 + w4"]
    assert (site.style, site.formal_name, site.argument_index) == (BindingStyle.NAMED, "b", None)


def test_an_argument_left_empty_and_a_call_with_none_have_no_site(tmp_path: Path) -> None:
    sites = _sites(tmp_path)
    assert not any(site.formal_name == "a" for site in sites)  # `.a()`
    assert len([site for site in sites if site.callee == "f2"]) == 4  # `w4`, `(w8)`, `w4 + w4` and `s4`; `f2()` has none


def test_a_call_of_a_system_function_has_no_site(tmp_path: Path) -> None:
    assert all(not site.callee.startswith("$") for site in _sites(tmp_path))
    assert not [site for site in _sites(tmp_path) if site.callee == "$clog2"]


def test_the_callee_is_written_as_it_is_qualified_by_a_package(tmp_path: Path) -> None:
    assert _by_text(tmp_path)["$signed(w4)"].callee == "pk::pkg_f"


def test_a_task_call_is_a_site_too(tmp_path: Path) -> None:
    assert {site.expr_text for site in _sites(tmp_path) if site.callee == "t"} == {"w8", "r8[3:0]"}


def test_the_leaf_of_an_argument_is_its_text_without_the_parentheses_around_it(tmp_path: Path) -> None:
    (site,) = [site for site in _sites(tmp_path) if site.callee == "f2" and site.argument_index == 1 and site.expr_text != "s4"]
    assert TEXT[site.argument.span[0] : site.argument.span[1]] == "w8"
    assert site.argument.is_name is True


def test_the_leaf_of_an_argument_that_is_an_expression_is_not_a_name(tmp_path: Path) -> None:
    site = _by_text(tmp_path)["w4 + w4"]
    assert TEXT[site.argument.span[0] : site.argument.span[1]] == "w4 + w4"
    assert site.argument.is_name is False


def test_an_explicit_signedness_cast_is_marked(tmp_path: Path) -> None:
    found = _by_text(tmp_path)
    assert found["$signed(w4)"].has_explicit_signedness_cast is True
    assert found["w4"].has_explicit_signedness_cast is False


def test_a_site_survives_its_payload(tmp_path: Path) -> None:
    for site in _sites(tmp_path):
        assert CallArgumentSite.from_payload(site.to_payload()) == site


def test_a_payload_of_another_family_is_refused(tmp_path: Path) -> None:
    payload = _sites(tmp_path)[0].to_payload()
    payload["family"] = WidthSiteFamily.PORT_CONNECTION
    try:
        CallArgumentSite.from_payload(payload)
    except ValueError:
        return
    raise AssertionError("a port connection payload was read as a call argument")


def test_the_argument_key_is_wanted_with_the_leaves_of_its_shape(tmp_path: Path) -> None:
    sites = _sites(tmp_path)
    wanted = wanted_of([], call_arguments=sites)
    (module,) = {site.module for site in sites}
    assert all(leaf_key(site.argument) in wanted[module] for site in sites)
    assert all(leaf_key(leaf) in wanted[module] for site in sites for leaf in site.leaves())
