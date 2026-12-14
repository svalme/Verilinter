"""The ports of each instance are stored with the combination of the module that holds it, under the key of the instance's name.

A port connection site names its instance by the key of the name as written and reads the ports the compiler elaborated for
it in each combination. The widths are the child's own: a port that depends on a parameter has the width of each instance."""
from __future__ import annotations

from pathlib import Path

from src.pkg.elaboration.combos_slices import decode_slice, encode_slice, modules_by_file
from src.pkg.elaboration.module_combos import ModuleCombosRecord, PortBinding
from src.pkg.elaboration.width_walker import build_elaborated_widths
from src.pkg.rules.width_and_signedness.combination_facts import leaf_key, wanted_of
from src.pkg.vocabulary.symbols.port_direction import PortDirection
from tests.support.width_site_helpers import port_connection_sites_of, write

TEXT = """interface bus_if;
  logic [3:0] d;
endinterface
module child #(parameter type T = logic, parameter W = 4)(input T t, input logic [W-1:0] a, output logic [W-1:0] y, inout wire io, input logic [1:0] z = 2'b0, bus_if b);
endmodule
module top(input logic [7:0] a, output logic [3:0] y, input logic [1:0] z, inout wire io, input logic t);
  bus_if bi();
  child u0 (.a(a), .y(y), .b(bi), .*);
  child #(.W(8)) u1 [1:0] (t, a, a, io, , bi);
  generate if (1) begin : g
    child u2 (.t, .a(a[3:0]), .y, .io, .z(), .b(bi));
  end endgenerate
endmodule
"""


def _record(tmp_path: Path) -> tuple[Path, ModuleCombosRecord]:
    path = write(tmp_path, "t.sv", TEXT)
    record = build_elaborated_widths([path], with_combos=True).combos
    assert isinstance(record, ModuleCombosRecord)
    return path, record


def _ports(tmp_path: Path) -> dict[tuple[str, str], tuple[PortBinding, ...]]:
    """The ports of the instances of `top`, by scope and the text of the instance's name."""
    path, record = _record(tmp_path)
    (found,) = [found for key, found in record.modules.items() if key.name == "top"]
    (combination,) = found.combinations
    return {
        (scope, TEXT[key[0].start : key[0].end]): bindings
        for scope, instances in combination.ports.items()
        for key, bindings in instances.items()
    }


def test_the_ports_of_an_instance_are_in_the_order_its_module_declares_them(tmp_path: Path) -> None:
    ports = _ports(tmp_path)[("", "u0")]
    assert [port.port_name for port in ports] == ["t", "a", "y", "io", "z", "b"]
    assert [port.direction for port in ports] == [PortDirection.INPUT, PortDirection.INPUT, PortDirection.OUTPUT, PortDirection.INOUT, PortDirection.INPUT, None]


def test_a_port_that_names_a_parameter_has_the_width_of_each_instance(tmp_path: Path) -> None:
    ports = _ports(tmp_path)
    assert {port.port_name: port.width for port in ports[("", "u0")]}["a"] == 4
    assert {port.port_name: port.width for port in ports[("", "u1")]}["a"] == 8


def test_a_port_declared_with_a_type_parameter_says_so(tmp_path: Path) -> None:
    ports = _ports(tmp_path)[("", "u0")]
    assert [port.port_name for port in ports if port.is_type_parameter] == ["t"]


def test_an_interface_port_has_no_width_and_is_marked(tmp_path: Path) -> None:
    (interface_port,) = [port for port in _ports(tmp_path)[("", "u0")] if port.is_interface]
    assert (interface_port.port_name, interface_port.width, interface_port.signed, interface_port.direction) == ("b", None, None, None)


def test_a_port_the_wildcard_binds_keeps_the_operand_with_its_own_width(tmp_path: Path) -> None:
    ports = {port.port_name: port for port in _ports(tmp_path)[("", "u0")]}
    assert ports["io"].operand is not None and ports["io"].operand.width == 1
    assert ports["z"].operand is not None and ports["z"].operand.width == 2


def test_a_port_written_by_name_or_position_keeps_no_operand(tmp_path: Path) -> None:
    ports = _ports(tmp_path)
    assert {port.port_name: port.operand for port in ports[("", "u0")]}["a"] is None  # `.a(a)` is written, `.*` did not bind it
    assert all(port.operand is None for port in ports[("", "u1")])


def test_an_instance_in_a_generate_block_is_stored_under_its_scope(tmp_path: Path) -> None:
    assert ("g", "u2") in _ports(tmp_path)


def test_the_elements_of_an_instance_array_are_one_entry(tmp_path: Path) -> None:
    assert [scope_name for scope_name in _ports(tmp_path) if scope_name[1] == "u1"] == [("", "u1")]


def test_the_child_module_is_named_in_each_port(tmp_path: Path) -> None:
    assert {port.child.name for port in _ports(tmp_path)[("", "u0")] if port.child is not None} == {"child"}


def test_the_ports_survive_the_stored_form(tmp_path: Path) -> None:
    _path, record = _record(tmp_path)
    for modules in modules_by_file(record).values():
        payload, _hash = encode_slice(modules)
        back = decode_slice(payload)
        for key, found in modules.items():
            assert [combination.ports for combination in back[key].combinations] == [combination.ports for combination in found.combinations]


def test_only_the_instances_a_site_names_are_stored_when_the_sites_are_known(tmp_path: Path) -> None:
    path, record = _record(tmp_path)
    sites = port_connection_sites_of(path)
    wanted = wanted_of([], port_connections=[site for site in sites if site.instance_name == "u0"])
    (top,) = [key for key in record.modules if key.name == "top"]
    payload, _hash = encode_slice({top: record.modules[top]}, wanted)
    stored = [entry[-2:] for combo in payload["modules"][0]["combos"] for entries in combo.get("ports", {}).values() for entry in entries]
    assert len(stored) == 1  # `u0`: the other instances and the interface instance are not wanted


def test_the_key_of_an_instance_in_a_site_is_the_key_of_its_ports(tmp_path: Path) -> None:
    path, record = _record(tmp_path)
    sites = port_connection_sites_of(path)
    (top,) = [key for key in record.modules if key.name == "top"]
    stored = {key for combination in record.modules[top].combinations for instances in combination.ports.values() for key in instances}
    assert {leaf_key(site.instance) for site in sites} <= stored


def test_the_leaves_of_a_connected_expression_are_recorded_where_the_site_reads_them(tmp_path: Path) -> None:
    path, record = _record(tmp_path)
    (top,) = [key for key in record.modules if key.name == "top"]
    held = {key for combination in record.modules[top].combinations for entries in combination.scopes.values() for key in entries}
    # an interface is connected to an interface port (`bi`): it has no width, and the port is marked
    leaves = [leaf_key(site.expr) for site in port_connection_sites_of(path) if site.expr is not None and site.expr_text != "bi"]
    assert leaves and set(leaves) <= held


DEFAULTS = """module child(input logic [3:0] a, input logic [3:0] d = 4'h5, output logic [3:0] y);
endmodule
module top(input logic [31:0] a, output logic [3:0] y2, output logic [31:0] y);
  child u [3:0][1:0] (.a(a), .y(y));
  child v (.a(a[3:0]), .y(y2), .d());
  child w (.*, .d());
  child x (a[3:0], , y2);
  child z (.*);
endmodule
"""


def _default_ports(tmp_path: Path) -> dict[str, dict[str, PortBinding]]:
    path = write(tmp_path, "d.sv", DEFAULTS)
    record = build_elaborated_widths([path], with_combos=True).combos
    (found,) = [found for key, found in record.modules.items() if key.name == "top"]
    (combination,) = found.combinations
    return {
        DEFAULTS[key[0].start : key[0].end]: {port.port_name: port for port in bindings}
        for instances in combination.ports.values()
        for key, bindings in instances.items()
    }


def test_a_port_left_out_or_blank_takes_the_default_of_its_module(tmp_path: Path) -> None:
    ports = _default_ports(tmp_path)
    assert ports["u"]["d"].uses_default and ports["x"]["d"].uses_default and ports["z"]["a"].uses_default is False


def test_an_explicit_empty_connection_leaves_the_port_open_and_uses_no_default(tmp_path: Path) -> None:
    ports = _default_ports(tmp_path)
    assert not ports["v"]["d"].uses_default and not ports["w"]["d"].uses_default


def test_a_port_that_takes_its_default_keeps_no_operand(tmp_path: Path) -> None:
    ports = _default_ports(tmp_path)
    assert ports["z"]["d"].uses_default and ports["z"]["d"].operand is None  # `.*` found no name `d` in the instantiating scope
    assert ports["z"]["a"].operand is not None and ports["z"]["a"].operand.width == 32


def test_an_element_of_an_instance_array_knows_how_many_instances_the_array_has(tmp_path: Path) -> None:
    ports = _default_ports(tmp_path)
    assert {port.array_size for port in ports["u"].values()} == {8}  # `u [3:0][1:0]`: the dimensions multiply
    assert {port.array_size for port in ports["v"].values()} == {1}


FOUR_STATE = """module child(input bit [3:0] a, input logic [3:0] b, input int c);
endmodule
module top(input logic [3:0] a, input bit [3:0] b, input int c);
  child u (.*);
endmodule
"""


def test_a_port_and_its_operand_say_whether_they_hold_x_and_z(tmp_path: Path) -> None:
    path = write(tmp_path, "f.sv", FOUR_STATE)
    record = build_elaborated_widths([path], with_combos=True).combos
    (found,) = [found for key, found in record.modules.items() if key.name == "top"]
    (combination,) = found.combinations
    ((_key, bindings),) = [item for instances in combination.ports.values() for item in instances.items()]
    assert {port.port_name: (port.four_state, port.operand_four_state) for port in bindings} == {"a": (False, True), "b": (True, False), "c": (False, False)}


NON_INTEGRAL = """module child(input logic [3:0] a [2], input real r, input logic [3:0] v);
endmodule
module top(output logic [3:0] y [4], input logic [3:0] w);
  logic [3:0] x [2]; real q;
  child u (.a(x), .r(q), .v(y[1]));
endmodule
"""


def test_a_port_that_is_no_integral_vector_says_so_and_has_no_width(tmp_path: Path) -> None:
    path = write(tmp_path, "n.sv", NON_INTEGRAL)
    record = build_elaborated_widths([path], with_combos=True).combos
    (found,) = [found for key, found in record.modules.items() if key.name == "top"]
    (combination,) = found.combinations
    ((_key, bindings),) = [item for instances in combination.ports.values() for item in instances.items()]
    assert {port.port_name: (port.is_integral, port.width) for port in bindings} == {"a": (False, None), "r": (False, None), "v": (True, 4)}


def test_an_output_connected_to_an_element_of_an_array_records_the_element_once(tmp_path: Path) -> None:
    text = chr(10).join(["module child(output logic [3:0] y);", "endmodule", "module top;", "  logic [3:0] m [4];", "  child u (.y(m[1]));", "endmodule", ""])
    path = write(tmp_path, "e.sv", text)
    sites = port_connection_sites_of(path)
    record = build_elaborated_widths([path], with_combos=True, wanted=wanted_of([], port_connections=sites)).combos
    (found,) = [found for key, found in record.modules.items() if key.name == "top"]
    (combination,) = found.combinations
    (site,) = sites
    assert combination.scopes[""][leaf_key(site.expr)].width == 4  # the compiler's wrapper around an output has the same text and gave no entry
