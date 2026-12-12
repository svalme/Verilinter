"""The per-module record of expression widths: one entry per distinct width-relevant parameter combination."""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pkg.elaboration.combos_slices import decode_slice, encode_slice, modules_by_file
from src.pkg.elaboration.module_combos import ExpressionEntry, ModuleCombosRecord
from src.pkg.vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason
from src.pkg.elaboration.width_walker import build_elaborated_widths
from tests.support.width_site_helpers import leaves_of, sites_of, write

PARAMETERIZED = """module leaf #(parameter int N = 4)(input logic [N-1:0] a, output logic [3:0] c);
  assign c = a;
endmodule
module top;
  logic [1:0] a2; logic [7:0] a8; logic [3:0] c2, c8;
  leaf #(.N(2)) u_small(.a(a2), .c(c2));
  leaf #(.N(8)) u_large(.a(a8), .c(c8));
  leaf #(.N(8)) u_large2(.a(a8), .c(c8));
endmodule
"""


def combos_of(path: Path, **options: object) -> ModuleCombosRecord:
    record = build_elaborated_widths([path], with_combos=True, **options)
    assert record.combos is not None
    return record.combos


def module_named(record: ModuleCombosRecord, name: str):
    (found,) = [found for key, found in record.modules.items() if key.name == name]
    return found


def widths_of_combination(combination) -> set[int]:
    return {entry[0] for entries in combination.scopes.values() for entry in entries.values() if entry is not None}


def test_combos_are_off_unless_asked(tmp_path: Path) -> None:
    path = write(tmp_path, "p.sv", PARAMETERIZED)
    assert build_elaborated_widths([path]).combos is None


def test_combos_need_the_expressions(tmp_path: Path) -> None:
    path = write(tmp_path, "p.sv", PARAMETERIZED)
    with pytest.raises(ValueError):
        build_elaborated_widths([path], with_expressions=False, with_combos=True)


def test_one_combination_per_distinct_width_parameter_value(tmp_path: Path) -> None:
    leaf = module_named(combos_of(write(tmp_path, "p.sv", PARAMETERIZED)), "leaf")
    assert sorted(combination.params for combination in leaf.combinations) == [(("N", "2"),), (("N", "8"),)]
    assert len(leaf.instances) == 3
    by_instance = {path: leaf.combinations[index].params for path, index in leaf.instances.items()}
    assert by_instance == {
        "top.u_small": (("N", "2"),),
        "top.u_large": (("N", "8"),),
        "top.u_large2": (("N", "8"),),
    }


def test_widths_follow_the_combination(tmp_path: Path) -> None:
    leaf = module_named(combos_of(write(tmp_path, "p.sv", PARAMETERIZED)), "leaf")
    small, large = sorted(leaf.combinations, key=lambda combination: combination.params)
    # 32 is the parameter `N` itself (an int declared with a value)
    assert widths_of_combination(small) == {2, 4, 32}
    assert widths_of_combination(large) == {8, 4, 32}


def test_sixty_four_identical_instances_store_one_combination(tmp_path: Path) -> None:
    instances = "\n".join(f"  leaf u{index}(.a(a), .c(c));" for index in range(64))
    text = (
        "module leaf #(parameter int N = 4)(input logic [N-1:0] a, output logic [3:0] c); assign c = a; endmodule\n"
        f"module top; logic [3:0] a, c;\n{instances}\nendmodule\n"
    )
    leaf = module_named(combos_of(write(tmp_path, "many.sv", text)), "leaf")
    assert len(leaf.combinations) == 1
    assert len(leaf.instances) == 64
    assert set(leaf.instances.values()) == {0}


def test_a_parameter_that_cannot_change_a_width_adds_no_combination(tmp_path: Path) -> None:
    text = (
        "module leaf #(parameter int DEPTH = 4)(input logic [3:0] a, output logic [3:0] c);\n"
        "  assign c = a;\nendmodule\n"
        "module top; logic [3:0] a, c;\n  leaf #(.DEPTH(2)) u1(.a(a), .c(c));\n  leaf #(.DEPTH(9)) u2(.a(a), .c(c));\nendmodule\n"
    )
    leaf = module_named(combos_of(write(tmp_path, "inv.sv", text)), "leaf")
    assert len(leaf.combinations) == 1
    assert len(leaf.instances) == 2


def test_widths_are_nested_under_the_generate_scope(tmp_path: Path) -> None:
    text = (
        "module g #(parameter int N = 3)(output logic [3:0] y);\n"
        "  for (genvar i = 0; i < N; i++) begin : g_loop\n    logic [i+2:0] x;\n    assign y = x;\n  end\n"
        "endmodule\nmodule top; logic [3:0] y; g u(.y(y)); endmodule\n"
    )
    found = module_named(combos_of(write(tmp_path, "g.sv", text)), "g")
    (combination,) = found.combinations
    loop_scopes = sorted(scope for scope in combination.scopes if scope.startswith("g_loop"))
    assert loop_scopes == ["g_loop[0]", "g_loop[1]", "g_loop[2]"]
    x_widths = [
        sorted({entry[0] for entry in combination.scopes[scope].values() if entry and entry[0] != 4})
        for scope in loop_scopes
    ]
    assert x_widths == [[3], [], [5]]


def test_the_leaves_of_a_site_are_found_in_the_record(tmp_path: Path) -> None:
    path = write(tmp_path, "p.sv", PARAMETERIZED)
    leaf = module_named(combos_of(path), "leaf")
    sites = [site for site in sites_of(path) if site.module.name == "leaf"]
    assert sites
    for combination in leaf.combinations:
        found = {key for entries in combination.scopes.values() for key in entries}
        for site in sites:
            for shape in (site.lhs, site.rhs):
                for site_leaf in leaves_of(shape):
                    assert any(key.start == site_leaf.span[0] and key.end == site_leaf.span[1] and is_name == site_leaf.is_name
                               for key, is_name in found)


def test_constants_are_the_compilers_per_combination(tmp_path: Path) -> None:
    text = (
        "module leaf #(parameter int P = 1)(output logic [7:0] c);\n  localparam int Q = P - 3;\n  assign c = Q;\nendmodule\n"
        "module top; logic [7:0] c1, c2; leaf #(.P(1)) a(.c(c1)); leaf #(.P(9)) b(.c(c2)); endmodule\n"
    )
    leaf = module_named(combos_of(write(tmp_path, "k.sv", text)), "leaf")
    constants = {
        combination.params: sorted(entry[2] for entries in combination.scopes.values() for entry in entries.values() if entry and entry[2] is not None)
        for combination in leaf.combinations
    }
    assert -2 in constants[(("P", "1"),)]
    assert 6 in constants[(("P", "9"),)]


def _leaf_digest(tmp_path: Path, text: str) -> tuple[str, int]:
    """The digest of the combinations of `leaf` and its instance count, for `text` written to one fixed file (the key of
    an expression holds its path, so two variants are compared at the same path)."""
    record = combos_of(write(tmp_path, "p.sv", text))
    leaf = module_named(record, "leaf")
    (modules,) = modules_by_file(record).values()
    return encode_slice({key: found for key, found in modules.items() if key.name == "leaf"})[1], len(leaf.instances)


def test_the_digest_ignores_instances(tmp_path: Path) -> None:
    more = PARAMETERIZED.replace(
        "  leaf #(.N(8)) u_large2(.a(a8), .c(c8));\n",
        "  leaf #(.N(8)) u_large2(.a(a8), .c(c8));\n  leaf #(.N(8)) u_large3(.a(a8), .c(c8));\n",
    )
    (one, one_instances), (other, other_instances) = _leaf_digest(tmp_path, PARAMETERIZED), _leaf_digest(tmp_path, more)
    assert other_instances == one_instances + 1
    assert one == other


def test_the_digest_changes_when_a_combination_changes(tmp_path: Path) -> None:
    assert _leaf_digest(tmp_path, PARAMETERIZED)[0] != _leaf_digest(tmp_path, PARAMETERIZED.replace(".N(8)", ".N(6)"))[0]


def test_one_header_text_holds_each_modules_own_widths(tmp_path: Path) -> None:
    write(tmp_path, "body.svh", "assign c = a;\n")
    text = (
        "module one(input logic [7:0] a, output logic [3:0] c);\n`include \"body.svh\"\nendmodule\n"
        "module two(input logic [2:0] a, output logic [3:0] c);\n`include \"body.svh\"\nendmodule\n"
        "module top; logic [7:0] a1; logic [2:0] a2; logic [3:0] c1, c2; one u1(.a(a1), .c(c1)); two u2(.a(a2), .c(c2)); endmodule\n"
    )
    record = combos_of(write(tmp_path, "h.sv", text), include_dirs=[str(tmp_path)])
    one, two = module_named(record, "one"), module_named(record, "two")
    header_widths = lambda found: {  # noqa: E731
        entry[0] for entries in found.combinations[0].scopes.values() for (key, _), entry in entries.items()
        if entry and key.path.endswith("body.svh") and key.start == 11
    }
    assert header_widths(one) == {8}
    assert header_widths(two) == {3}


def test_leaves_a_macro_wrote_are_recorded_under_their_macro_key(tmp_path: Path) -> None:
    text = (
        "`define SUM(x, y) (x + y)\n"
        "module m #(parameter int N = 4)(input logic [N-1:0] a, input logic [N-1:0] b, output logic [N:0] c);\n"
        "  assign c = `SUM(a, b);\nendmodule\nmodule top; logic [3:0] a, b; logic [4:0] c; m u(.a(a), .b(b), .c(c)); endmodule\n"
    )
    path = write(tmp_path, "mac.sv", text)
    found = module_named(combos_of(path), "m")
    recorded = {key for entries in found.combinations[0].scopes.values() for key, _ in entries}
    expanded = [site_leaf for site in sites_of(path) if site.module.name == "m" for site_leaf in leaves_of(site.rhs) if site_leaf.call_site]
    assert expanded
    for site_leaf in expanded:
        assert any(key.call_site == site_leaf.call_site and (key.start, key.end) == site_leaf.span for key in recorded)


def test_two_answers_for_one_key_keep_what_they_agree_on() -> None:
    from src.pkg.elaboration.module_combos import Combination
    from src.pkg.source_keys.keys import SourceKey

    key = (SourceKey("f.sv", 1, 2), True)
    combination = Combination(())
    combination.add("", key, ExpressionEntry(32, True, 0, False))
    combination.add("", key, ExpressionEntry(32, True, 1, False))
    assert combination.scopes[""][key] == ExpressionEntry(32, True, None, False, ConstantUnknownReason.CONFLICTING)
    combination.add("", key, ExpressionEntry(16, True, 1, False))
    assert combination.scopes[""][key] is None
    combination.add("", key, ExpressionEntry(32, True, 0, False))
    assert combination.scopes[""][key] is None


def test_a_generate_block_no_instance_elaborates_records_nothing(tmp_path: Path) -> None:
    text = (
        "module g #(parameter bit ON = 0)(output logic [3:0] y);\n"
        "  if (ON) begin : gen_on\n    logic [9:0] wide;\n    assign y = wide;\n  end\n"
        "  else begin : gen_off\n    logic [2:0] narrow;\n    assign y = narrow;\n  end\n"
        "endmodule\nmodule top; logic [3:0] y; g u(.y(y)); endmodule\n"
    )
    (combination,) = module_named(combos_of(write(tmp_path, "dead.sv", text)), "g").combinations
    assert "gen_on" not in combination.scopes
    assert widths_of_combination(combination) >= {3, 4}
    assert 10 not in widths_of_combination(combination)
    assert all(entry is not None for entries in combination.scopes.values() for entry in entries.values())


def test_a_declared_name_with_a_value_has_the_declared_width(tmp_path: Path) -> None:
    text = (
        "module m #(parameter int W = 4)();\n"
        "  logic [W-1:0] v = 0;\n  wire [2:0] n = 3'b101;\n  logic [7:0] no_value;\n  localparam logic [W:0] P = 1;\n"
        "endmodule\nmodule top; m #(.W(6)) u(); m #(.W(2)) w(); endmodule\n"
    )
    path = write(tmp_path, "d.sv", text)
    found = module_named(combos_of(path), "m")
    names = {text[key.start : key.end]: key for combination in found.combinations for entries in combination.scopes.values() for key, is_name in entries if is_name}
    assert {"v", "n", "P"} <= set(names)
    assert "no_value" not in names
    widths = {
        combination.params: {
            text[key.start : key.end]: entry[0]
            for entries in combination.scopes.values() for (key, is_name), entry in entries.items()
            if is_name and entry and text[key.start : key.end] in ("v", "n", "P")
        }
        for combination in found.combinations
    }
    assert widths[(("W", "6"),)] == {"v": 6, "n": 3, "P": 7}
    assert widths[(("W", "2"),)] == {"v": 2, "n": 3, "P": 3}


def test_the_left_side_of_an_initializer_site_is_found_in_the_record(tmp_path: Path) -> None:
    path = write(tmp_path, "i.sv", "module m; logic [3:0] a = 4'd1; logic [7:0] b = a; endmodule\n")
    found = module_named(combos_of(path), "m")
    recorded = {key for combination in found.combinations for entries in combination.scopes.values() for key in entries}
    sites = sites_of(path)
    assert sites
    for site in sites:
        left = site.lhs
        assert any(key.start == left.span[0] and key.end == left.span[1] and is_name == left.is_name for key, is_name in recorded)


def test_a_constant_whose_type_came_from_its_value_is_marked(tmp_path: Path) -> None:
    text = (
        "module m #(parameter P = 5, parameter int Q = 5, parameter logic [3:0] R = 5)(output logic [7:0] c);\n"
        "  localparam L = P + 1;\n  assign c = P + Q + R + L;\nendmodule\n"
        "module top; logic [7:0] c; m u(.c(c)); endmodule\n"
    )
    (combination,) = module_named(combos_of(write(tmp_path, "o.sv", text)), "m").combinations
    marked = {
        text[key.start : key.end]: entry[3]
        for entries in combination.scopes.values() for (key, is_name), entry in entries.items()
        if is_name and entry and text[key.start : key.end] in ("P", "Q", "R", "L") and key.start > text.index("assign")
    }
    assert marked == {"P": True, "Q": False, "R": False, "L": True}


def test_a_parameter_has_its_value_in_every_instance_wherever_it_is_used(tmp_path: Path) -> None:
    text = (
        "module m #(parameter int P = 3, parameter int Z = 1)(input logic e, output logic [7:0] c);\n"
        "  localparam integer Q = Z ? 32 : 16;\n  always_comb begin\n    c = e ? Q : P;\n  end\nendmodule\n"
        "module top; logic [7:0] c1, c2, c3;\n  m #(.P(5), .Z(1)) a(.e(1'b1), .c(c1));\n  m #(.P(7), .Z(0)) b(.e(1'b1), .c(c2));\n  m #(.P(9), .Z(1)) d(.e(1'b1), .c(c3));\nendmodule\n"
    )
    found = module_named(combos_of(write(tmp_path, "pv.sv", text)), "m")
    use = text.index("c = e")
    values = {}
    for combination in found.combinations:
        constants = {
            text[key.start : key.end]: entry[2]
            for entries in combination.scopes.values() for (key, is_name), entry in entries.items()
            if is_name and entry and key.start > use and text[key.start : key.end] in ("Q", "P")
        }
        values[dict(combination.params).get("Z")] = values.get(dict(combination.params).get("Z"), []) + [constants]
    assert all(constants["Q"] is not None and constants["P"] is not None for group in values.values() for constants in group)
    assert sorted({constants["Q"] for group in values.values() for constants in group}) == [16, 32]
    assert sorted(constants["P"] for group in values.values() for constants in group) == [5, 7, 9]
