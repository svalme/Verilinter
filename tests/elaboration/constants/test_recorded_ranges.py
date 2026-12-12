"""The packed ranges of a named vector are stored with its entry, as they are in each instance.

A select is judged against the range of the vector it indexes, and a width that names a parameter has one range in each
instance. The range is read from the resolved type, so a typedef gives what a written range gives."""
from __future__ import annotations

import json
from pathlib import Path

from src.pkg.elaboration.combos_slices import decode_slice, encode_slice, modules_by_file
from src.pkg.elaboration.module_combos import Combination, ExpressionEntry, ModuleCombosRecord
from src.pkg.elaboration.width_walker import build_elaborated_widths
from src.pkg.vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason
from tests.support.width_site_helpers import write

TEXT = """typedef logic [3:0] word_t;
module sc #(parameter int N = 8)(input logic [N-1:0] v, input word_t t, input logic [10:5] w, input logic [2:0][15:0] p, input logic s);
  logic y;
  always_comb y = v[0] ^ t[0] ^ w[5] ^ p[0][0] ^ s;
endmodule
module top(input logic [7:0] a, input logic [3:0] b, input logic [3:0] c, input logic [10:5] d, input logic [2:0][15:0] e, input logic f);
  sc #(.N(8)) u8 (.v(a), .t(c), .w(d), .p(e), .s(f));
  sc #(.N(4)) u4 (.v(b), .t(c), .w(d), .p(e), .s(f));
endmodule
"""


def _ranges(tmp_path: Path) -> dict[str, list[tuple[tuple[int, int], ...]]]:
    """For each bare name of module `sc` that has a stored entry, its ranges in each combination, ordered by parameters."""
    path = write(tmp_path, "r.sv", TEXT)
    record = build_elaborated_widths([path], with_combos=True).combos
    assert isinstance(record, ModuleCombosRecord)
    (found,) = [found for key, found in record.modules.items() if key.name == "sc"]
    source = path.read_text(encoding="utf-8")
    result: dict[str, list] = {}
    for combination in sorted(found.combinations, key=lambda item: item.params):
        names = {}
        for entries in combination.scopes.values():
            for (key, is_name), entry in entries.items():
                if is_name and entry is not None and key.path.endswith("r.sv"):
                    names[source[key.start : key.end].split("[")[0]] = entry.ranges  # a name inside a select is keyed by the whole access
        for name, ranges in names.items():
            result.setdefault(name, []).append(ranges)
    return result


def test_a_vector_whose_width_names_a_parameter_has_its_range_in_each_instance(tmp_path: Path) -> None:
    assert _ranges(tmp_path)["v"] == [((3, 0),), ((7, 0),)]


def test_a_typedef_gives_the_range_of_the_type_it_names(tmp_path: Path) -> None:
    assert _ranges(tmp_path)["t"] == [((3, 0),), ((3, 0),)]


def test_a_range_that_does_not_start_at_zero_keeps_its_bounds(tmp_path: Path) -> None:
    assert _ranges(tmp_path)["w"][0] == ((10, 5),)


def test_a_vector_with_two_packed_dimensions_lists_them_outermost_first(tmp_path: Path) -> None:
    assert _ranges(tmp_path)["p"][0] == ((2, 0), (15, 0))


def test_a_scalar_has_no_range(tmp_path: Path) -> None:
    assert _ranges(tmp_path)["s"][0] == ()


def test_two_answers_with_the_same_width_and_other_ranges_leave_nothing_known() -> None:
    combination = Combination(())
    key = ("k", True)
    combination.add("", key, ExpressionEntry(8, False, None, False, ConstantUnknownReason.NOT_CONSTANT, ((7, 0),)))
    combination.add("", key, ExpressionEntry(8, False, None, False, ConstantUnknownReason.NOT_CONSTANT, ((8, 1),)))

    assert combination.scopes[""][key] is None


def test_the_ranges_survive_the_stored_form(tmp_path: Path) -> None:
    path = write(tmp_path, "r.sv", TEXT)
    record = build_elaborated_widths([path], with_combos=True).combos
    (modules,) = modules_by_file(record).values()
    payload, _ = encode_slice(modules)
    again = decode_slice(json.loads(json.dumps(payload)))

    stored = {entry.ranges for found in again.values() for item in found.combinations for entries in item.scopes.values() for entry in entries.values() if entry}
    assert ((10, 5),) in stored and ((2, 0), (15, 0)) in stored


def test_a_named_constant_keeps_no_range(tmp_path: Path) -> None:
    text = """module sc #(parameter int N = 8, parameter [7:0] M = 8'd3, parameter P = 4)(input logic [7:0] v, output logic y);
  localparam int L = N;
  always_comb y = v[L - 1] ^ v[N - 1] ^ v[M[0]] ^ v[P - 1];
endmodule
module top(input logic [7:0] v, output logic y);
  sc #(.N(8), .P(8)) u (.v(v), .y(y));
endmodule
"""
    path = write(tmp_path, "k.sv", text)
    record = build_elaborated_widths([path], with_combos=True).combos
    (found,) = [found for key, found in record.modules.items() if key.name == "sc"]
    source = path.read_bytes().decode("utf-8")
    named = {
        source[key.start : key.end]: entry.ranges
        for item in found.combinations
        for entries in item.scopes.values()
        for (key, is_name), entry in entries.items()
        if is_name and entry is not None
    }

    assert named["N"] == () and named["L"] == () and named["M"] == () and named["P"] == ()
