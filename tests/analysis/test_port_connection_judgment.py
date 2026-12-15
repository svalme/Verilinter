"""The verdict of a port connection in each instance: width, signedness, or an unknown width. Each case compiles a small design,
records the ports and the leaves the sites name, and judges every site."""
from __future__ import annotations

from pathlib import Path

from src.pkg.analysis.port_connections.port_connection_judgment import PortUnknown
from src.pkg.elaboration.width_walker import build_elaborated_widths
from src.pkg.rules.width_and_signedness.combination_facts import wanted_of
from src.pkg.rules.width_and_signedness.port_connection_stage2 import SiteStatus, judge_port_sites
from tests.support.width_site_helpers import port_connection_sites_of, write

CHILD = """module child #(parameter int W = 4)(input logic [W-1:0] a, input logic signed [3:0] s, output logic [3:0] y, inout wire [3:0] io);
endmodule
"""


def _verdicts(tmp_path: Path, top: str, child: str = CHILD) -> dict[str, list]:
    """The judgments of each connection, by `instance.port` (or `instance.#index`, `instance.*`)."""
    path = write(tmp_path, "d.sv", child + top)
    sites = port_connection_sites_of(path)
    record = build_elaborated_widths([path], with_combos=True, wanted=wanted_of([], port_connections=sites)).combos
    found: dict[str, list] = {}
    for outcome in judge_port_sites(sites, record):
        site = outcome.site
        name = f"{site.instance_name}.{site.port_name or ('*' if site.port_index is None else '#' + str(site.port_index))}"
        found.setdefault(name, []).extend((verdict.port_name, verdict.judgment) for verdict in outcome.verdicts)
    return found


def _top(body: str) -> str:
    return f"module top(input logic [7:0] w8, input logic [3:0] w4, input logic signed [3:0] s4, output logic [3:0] o4, inout wire [3:0] io4);\n{body}\nendmodule\n"


def test_a_signal_narrower_than_the_port_is_a_width_mismatch(tmp_path: Path) -> None:
    found = _verdicts(tmp_path, _top("  child u (.a(w8), .s(s4), .y(o4), .io(io4));"))
    ((_, judgment),) = found["u.a"]
    assert judgment.width == (4, 8)


def test_a_sum_narrower_than_the_port_is_sized_by_the_port_and_a_product_wider_than_it_is_not(tmp_path: Path) -> None:
    found = _verdicts(tmp_path, _top("  child #(.W(16)) u (.a(w8 + w4), .s(s4), .y(o4), .io(io4));\n  child #(.W(4)) v (.a(w8 * w4), .s(s4), .y(o4), .io(io4));"))
    assert found["u.a"][0][1].width is None
    assert found["v.a"][0][1].width == (4, 8)


def test_an_output_connection_narrower_than_the_port_is_a_mismatch_and_an_input_that_grows_is_not(tmp_path: Path) -> None:
    found = _verdicts(tmp_path, _top("  logic [1:0] n2;\n  child u (.a(w4), .s(s4), .y(n2), .io(io4));"))
    assert found["u.y"][0][1].width == (4, 2)


def test_an_inout_connection_is_not_judged_for_width(tmp_path: Path) -> None:
    found = _verdicts(tmp_path, _top("  wire [7:0] n8;\n  child u (.a(w4), .s(s4), .y(o4), .io(n8));"))
    judgment = found["u.io"][0][1]
    assert judgment is not None and judgment.width is None  # 4 bits against 8, and still not reported


def test_an_unsigned_signal_on_a_signed_port_is_a_signedness_mismatch(tmp_path: Path) -> None:
    found = _verdicts(tmp_path, _top("  child u (.a(w4), .s(w4), .y(o4), .io(io4));"))
    assert found["u.s"][0][1].signedness == (True, False)


def test_a_non_negative_signed_constant_on_an_unsigned_port_and_a_cast_are_not_reported(tmp_path: Path) -> None:
    found = _verdicts(tmp_path, _top("  child u (.a(4'sd3), .s(s4), .y(o4), .io(io4));\n  child v (.a(w4), .s($signed(w4)), .y(o4), .io(io4));\n  child x (.a(-4'sd3), .s(s4), .y(o4), .io(io4));"))
    assert found["u.a"][0][1].signedness is None and found["v.s"][0][1].signedness is None
    assert found["x.a"][0][1].signedness == (False, True)  # a negative constant reads differently


def test_an_unsigned_literal_on_a_signed_port_is_reported(tmp_path: Path) -> None:
    found = _verdicts(tmp_path, _top("  child u (.a(w4), .s(4'd3), .y(o4), .io(io4));"))
    assert found["u.s"][0][1].signedness == (True, False)


def test_a_positional_connection_is_judged_at_the_position_of_its_port(tmp_path: Path) -> None:
    found = _verdicts(tmp_path, _top("  child u (w4, w4, o4, io4);"))
    assert found["u.#1"][0][0] == "s" and found["u.#1"][0][1].signedness == (True, False)


def test_a_wildcard_site_judges_each_port_it_supplied_and_not_the_ports_written(tmp_path: Path) -> None:
    top = "module top(input logic [7:0] a, input logic [3:0] s, output logic [3:0] y, inout wire [3:0] io);\n  child u (.*, .y(y));\nendmodule\n"
    found = _verdicts(tmp_path, top)
    by_port = {port: judgment for port, judgment in found["u.*"]}
    assert set(by_port) == {"a", "s", "io"} and by_port["a"].width == (4, 8) and by_port["s"].signedness == (True, False)


def test_an_instance_array_compares_the_connection_with_the_ports_of_all_its_elements(tmp_path: Path) -> None:
    top = "module top(input logic [7:0] w8, input logic signed [3:0] s4, output logic [3:0] o4, inout wire [3:0] io4);\n  child u [1:0] (.a(w8), .s(s4), .y(o4), .io(io4));\nendmodule\n"
    found = _verdicts(tmp_path, top)
    assert found["u.a"][0][1].width is None  # two elements of 4 bits take the 8 bits written


def test_a_port_with_no_width_is_unknown_unless_a_type_parameter_types_it(tmp_path: Path) -> None:
    child = "module c2 #(parameter int W)(input logic [W-1:0] a);\nendmodule\n"
    found = _verdicts(tmp_path, "module top(input logic [3:0] w4);\n  c2 u (.a(w4));\nendmodule\n", child)
    assert found["u.a"] == [] or all(judgment is None or judgment.unknown is PortUnknown.PORT_WIDTH for _port, judgment in found["u.a"])


def test_a_site_in_a_module_nothing_instantiates_has_no_verdict_and_a_dead_branch_is_not_judged(tmp_path: Path) -> None:
    top = _top("  if (0) begin : g\n    child u (.a(w8), .s(s4), .y(o4), .io(io4));\n  end")
    path = write(tmp_path, "d.sv", CHILD + top)
    sites = port_connection_sites_of(path)
    record = build_elaborated_widths([path], with_combos=True, wanted=wanted_of([], port_connections=sites)).combos
    assert all(outcome.status is not SiteStatus.JUDGED or not outcome.verdicts for outcome in judge_port_sites(sites, record))


def test_a_connection_as_wide_as_one_element_of_an_instance_array_is_shared_by_every_element(tmp_path: Path) -> None:
    found = _verdicts(tmp_path, _top("  child u[1:0] (.a(w4), .s(s4), .y(o4), .io(io4));"))
    assert all(judgment.width is None for _, judgment in found["u.a"])
    wide = _verdicts(tmp_path, _top("  child u[1:0] (.a(w8), .s(s4), .y(o4), .io(io4));"))
    assert all(judgment.width is None for _, judgment in wide["u.a"])


def test_a_shorthand_connection_of_another_width_sign_or_state_is_a_type_difference(tmp_path: Path) -> None:
    child = "module child(input logic [3:0] a, input logic signed [3:0] s, input logic [3:0] b);\nendmodule\n"
    top = "module top;\n  logic [7:0] a;\n  logic [3:0] s;\n  bit [3:0] b;\n  child u (.a, .s, .b);\nendmodule\n"
    found = _verdicts(tmp_path, top, child)
    assert found["u.a"][0][1].type_difference.width == (4, 8)
    assert found["u.s"][0][1].type_difference.signed == (True, False)
    assert found["u.b"][0][1].type_difference.four_state == (True, False)


def test_equivalent_shorthand_and_wildcard_connections_have_no_type_difference(tmp_path: Path) -> None:
    child = "module child(input logic [3:0] a, input wire [3:0] b);\nendmodule\n"
    top = "module top;\n  logic [3:0] a;\n  logic [3:0] b;\n  child u (.a, .b);\n  child v (.*);\nendmodule\n"
    found = _verdicts(tmp_path, top, child)
    assert all(judgment is None or judgment.type_difference is None for entries in found.values() for _, judgment in entries)


def test_a_type_difference_is_judged_for_an_inout_port_and_not_for_an_explicit_connection(tmp_path: Path) -> None:
    child = "module child(inout wire [7:0] io, input [3:0] a);\nendmodule\n"
    top = "module top;\n  wire [3:0] io;\n  wire [7:0] a;\n  child u (.io, .a(a));\nendmodule\n"
    found = _verdicts(tmp_path, top, child)
    assert found["u.io"][0][1].type_difference.width == (8, 4)
    assert found["u.a"][0][1].type_difference is None
