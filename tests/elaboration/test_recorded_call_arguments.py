"""The formal each actual argument of a call is passed to is stored with the combination of the module that holds the call, under
the key of the actual's text.

The compiler wraps an input in an implicit conversion to the formal's type and an output in an assignment, so the formal's width
is not the width of the expression the author wrote. A call site names its argument by the key of the text as written and reads the
formal the compiler bound it to in each combination."""
from __future__ import annotations

from pathlib import Path

from src.pkg.elaboration.combos_slices import decode_slice, encode_slice, modules_by_file
from src.pkg.elaboration.call_bindings import NO_FORMAL
from src.pkg.elaboration.module_combos import ArgumentBinding, Combination, ModuleCombosRecord
from src.pkg.elaboration.width_walker import build_elaborated_widths
from src.pkg.vocabulary.symbols.port_direction import PortDirection
from tests.support.width_site_helpers import write

TEXT = """package pk;
  function automatic logic [3:0] pkg_f(input logic [3:0] x); return x; endfunction
endpackage
module top #(parameter W = 4)(input logic [7:0] w8, input logic [3:0] w4, input logic signed [3:0] s4, input logic [W-1:0] pw, output logic [3:0] r4, output logic [7:0] r8);
  function automatic logic [3:0] f4(input logic [3:0] a, output logic [7:0] o8, inout logic [3:0] io);
    o8 = 0; return a;
  endfunction
  function automatic logic [3:0] fw(input logic [W-1:0] a, input logic [3:0] b = 4'd1); return a[3:0] + b; endfunction
  function automatic real fr(input real a); return a; endfunction
  task automatic t(input logic [3:0] a, output logic [3:0] o); o = a; endtask
  logic [7:0] o8; logic [3:0] io; real rv;
  always_comb begin
    r4 = f4(.io(io), .a(w8), .o8(o8));
    r4 = fw(pw);
    r4 = pk::pkg_f(s4);
    t(w8, r8[3:0]);
    r4 = $clog2(w8);
    rv = fr(rv);
  end
  generate if (1) begin : g
    always_comb r4 = fw(w4 + w4);
  end endgenerate
endmodule
"""


def _record(tmp_path: Path) -> ModuleCombosRecord:
    record = build_elaborated_widths([write(tmp_path, "t.sv", TEXT)], with_combos=True).combos
    assert isinstance(record, ModuleCombosRecord)
    return record


def _arguments(tmp_path: Path) -> dict[tuple[str, str], ArgumentBinding | None]:
    """The formals of the calls in `top`, by generate scope and the text of the actual argument."""
    record = _record(tmp_path)
    (found,) = [found for key, found in record.modules.items() if key.name == "top"]
    (combination,) = found.combinations
    return {
        (scope, TEXT[key[0].start : key[0].end]): binding
        for scope, actuals in combination.arguments.items()
        for key, binding in actuals.items()
    }


def test_an_actual_argument_has_the_formal_the_callee_declares(tmp_path: Path) -> None:
    arguments = _arguments(tmp_path)
    assert arguments[("", "pw")] == ArgumentBinding("a", PortDirection.INPUT, 4, False)
    assert arguments[("", "s4")] == ArgumentBinding("x", PortDirection.INPUT, 4, False)


def test_a_named_argument_is_placed_by_the_compiler_on_the_formal_it_names(tmp_path: Path) -> None:
    arguments = _arguments(tmp_path)
    assert arguments[("", "io")] == ArgumentBinding("io", PortDirection.INOUT, 4, False)
    assert arguments[("", "o8")] == ArgumentBinding("o8", PortDirection.OUTPUT, 8, False)


def test_an_output_actual_that_is_a_select_is_keyed_by_its_whole_text(tmp_path: Path) -> None:
    assert _arguments(tmp_path)[("", "r8[3:0]")] == ArgumentBinding("o", PortDirection.OUTPUT, 4, False)


def test_an_argument_the_call_leaves_out_has_no_entry(tmp_path: Path) -> None:
    texts = {text for _scope, text in _arguments(tmp_path)}
    assert "4'd1" not in texts  # the default of `b` is written in the callee


def test_the_argument_of_a_system_call_is_stored_with_no_formal(tmp_path: Path) -> None:
    record = _record(tmp_path)
    (found,) = [found for key, found in record.modules.items() if key.name == "top"]
    (combination,) = found.combinations
    system = [binding for key, binding in combination.arguments[""].items() if TEXT[key[0].start : key[0].end] == "w8" and binding == NO_FORMAL]
    assert len(system) == 1  # `$clog2(w8)`: the other two `w8` are passed to formals


def test_two_calls_written_with_the_same_text_are_two_entries_because_a_key_holds_the_place(tmp_path: Path) -> None:
    record = _record(tmp_path)
    (found,) = [found for key, found in record.modules.items() if key.name == "top"]
    (combination,) = found.combinations
    keys = [key for key in combination.arguments[""] if TEXT[key[0].start : key[0].end] == "w8"]
    assert len(keys) == 3  # `f4(.a(w8))`, `t(w8, ...)` and `$clog2(w8)`


def test_a_formal_that_is_not_an_integral_vector_says_so(tmp_path: Path) -> None:
    binding = _arguments(tmp_path)[("", "rv")]  # `fr(rv)`: a real has no bit width
    assert binding is not None and (binding.width, binding.signed, binding.is_integral) == (None, None, False)


def test_two_formals_that_differ_for_one_key_leave_nothing_known() -> None:
    combination = Combination(())
    key = ("k", True)
    combination.add_argument("", key, ArgumentBinding("a", PortDirection.INPUT, 4, False))
    combination.add_argument("", key, ArgumentBinding("a", PortDirection.INPUT, 4, False))
    assert combination.arguments[""][key] == ArgumentBinding("a", PortDirection.INPUT, 4, False)
    combination.add_argument("", key, ArgumentBinding("a", PortDirection.INPUT, 8, False))
    assert combination.arguments[""][key] is None


def test_a_call_in_a_generate_block_is_stored_under_its_scope(tmp_path: Path) -> None:
    assert ("g", "w4 + w4") in _arguments(tmp_path)


def test_the_arguments_survive_the_stored_form(tmp_path: Path) -> None:
    record = _record(tmp_path)
    for modules in modules_by_file(record).values():
        payload, _hash = encode_slice(modules)
        back = decode_slice(payload)
        for key, found in modules.items():
            assert [combination.arguments for combination in back[key].combinations] == [combination.arguments for combination in found.combinations]


def test_only_the_arguments_a_site_names_are_stored_when_the_sites_are_known(tmp_path: Path) -> None:
    record = _record(tmp_path)
    (top,) = [key for key in record.modules if key.name == "top"]
    (combination,) = record.modules[top].combinations
    wanted_key = next(key for actuals in combination.arguments.values() for key in actuals if TEXT[key[0].start : key[0].end] == "pw")
    payload, _hash = encode_slice({top: record.modules[top]}, {top: {wanted_key}})
    stored = [entry for combo in payload["modules"][0]["combos"] for entries in combo.get("arguments", {}).values() for entry in entries]
    assert len(stored) == 1
