"""The places no elaborated instance holds are collected for the limits report, apart from the findings.

A select, comparison or assignment in a generate branch that the parameter values switch off is not elaborated, so the rules
that judge each instance skip it. The analysis keeps the place (module, file, line) in `AnalysisResult.limits`, not in the
diagnostics, so the output, the JSON and the exit code do not change.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from src.pkg.elaboration.limits.skipped_places import places_outside_modules, skipped_places, spelled_outside_places, spelled_places
from src.pkg.pipeline.engine import analyze
from src.pkg.source_keys.keys import ModuleKey, SourceKey

HOLDER = """module holder #(parameter bit EN = 1'b%s) (input logic [3:0] a_i, output logic [3:0] y_o);
  if (EN) begin : g_on
    assign y_o = a_i[6];
  end else begin : g_off
    assign y_o = a_i;
  end
endmodule
module top (input logic [3:0] a_i, output logic [3:0] y_o);
  holder u_h (.a_i(a_i), .y_o(y_o));
endmodule
"""


def _write(tmp_path: Path, text: str, name: str = "design.sv") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_a_place_in_a_branch_the_parameters_switch_off_is_kept_with_its_module_and_line(tmp_path: Path) -> None:
    path = _write(tmp_path, HOLDER % "0")

    result = analyze([path], jobs=1, use_cache=False)

    assert [(module, line) for module, _, line in result.limits.skipped_places] == [("holder", 3)]


def test_the_branch_an_instance_selects_is_judged_and_the_other_branch_is_the_skipped_one(tmp_path: Path) -> None:
    path = _write(tmp_path, HOLDER % "1")

    result = analyze([path], jobs=1, use_cache=False)

    assert [(module, line) for module, _, line in result.limits.skipped_places] == [("holder", 5)]


def test_the_branch_the_design_takes_is_not_counted_as_skipped(tmp_path: Path) -> None:
    path = _write(tmp_path, HOLDER % "0")

    result = analyze([path], jobs=1, use_cache=False)

    assert all(line != 5 for _, _, line in result.limits.skipped_places)


def test_a_module_with_no_elaborated_instance_is_listed_as_its_own_gap_not_as_a_place(tmp_path: Path) -> None:
    text = (
        "module dead(input logic [7:0] a, output logic [3:0] b);\n  assign b = a;\nendmodule\n"
        "module top(input logic [7:0] a, output logic [3:0] b);\n  if (1'b0) begin : g\n    dead u(.a(a), .b(b));\n"
        "  end else begin : h\n    assign b = a[3:0];\n  end\nendmodule\n"
    )

    result = analyze([_write(tmp_path, text)], jobs=1, use_cache=False)

    assert all(module != "dead" for module, _, _ in result.limits.skipped_places)
    assert [name for name, *_ in result.limits.unelaborated_modules] == ["dead"]


def test_the_places_are_not_findings(tmp_path: Path) -> None:
    result = analyze([_write(tmp_path, HOLDER % "0")], jobs=1, use_cache=False)

    assert not any("SKIPPED" in d["code"] or "NOT_CHECKED" in d["code"] or "ELABORATED" in d["code"] for d in result.diagnostics)


def _key(name: str) -> ModuleKey:
    return ModuleKey(name, SourceKey("f.sv", 0, 1))


def _outcome(module: object, line: int, status: str = "dead") -> SimpleNamespace:
    return SimpleNamespace(status=status, site=SimpleNamespace(module=module, position=SimpleNamespace(path="f.sv", line=line)))


def test_a_module_the_cap_cut_short_is_not_counted_here() -> None:
    key = _key("m")
    record = SimpleNamespace(modules={key: SimpleNamespace(limited=True, never_built=False)})

    assert skipped_places([_outcome(key, 3)], record) == frozenset()


def test_a_judged_site_and_a_site_outside_any_module_are_not_counted() -> None:
    key = _key("m")
    record = SimpleNamespace(modules={key: SimpleNamespace(limited=False, never_built=False)})

    assert skipped_places([_outcome(key, 3, "judged"), _outcome(None, 4)], record) == frozenset()


def test_a_design_with_no_elaborated_module_says_nothing_about_a_place() -> None:
    assert skipped_places([_outcome(_key("m"), 3)], SimpleNamespace(modules={})) == frozenset()


def test_two_sites_on_one_line_make_one_place() -> None:
    key = _key("m")
    record = SimpleNamespace(modules={key: SimpleNamespace(limited=False, never_built=False)})

    assert skipped_places([_outcome(key, 3), _outcome(key, 3), _outcome(key, 9)], record) == {("m", "f.sv", 3), ("m", "f.sv", 9)}


def test_the_places_are_spelled_with_the_users_file_and_sorted() -> None:
    places = spelled_places({("n", "g.sv", 1), ("m", "f.sv", 9), ("m", "f.sv", 3)}, lambda path: "dir/" + path)

    assert places == (("m", "dir/f.sv", 3), ("m", "dir/f.sv", 9), ("n", "dir/g.sv", 1))


PACKAGE = """package p;
  function automatic logic f(input logic [3:0] v, input int n);
    logic [3:0] w;
    w = v;
    if (n == 2) return w[2];
    return 1'b0;
  endfunction
endpackage
module top (input logic [3:0] a_i, output logic y_o);
  assign y_o = a_i[1];
endmodule
"""


def test_the_sites_of_a_package_function_are_places_outside_every_module(tmp_path: Path) -> None:
    result = analyze([_write(tmp_path, PACKAGE)], jobs=1, use_cache=False)

    assert [line for _, line in result.limits.outside_places] == [4, 5]
    assert result.limits.skipped_places == ()


def test_a_design_of_modules_alone_has_no_place_outside_a_module(tmp_path: Path) -> None:
    result = analyze([_write(tmp_path, HOLDER % "0")], jobs=1, use_cache=False)

    assert result.limits.outside_places == ()


def test_the_places_outside_modules_are_not_findings(tmp_path: Path) -> None:
    result = analyze([_write(tmp_path, PACKAGE)], jobs=1, use_cache=False)

    assert not any("OUTSIDE" in d["code"] for d in result.diagnostics)


def test_only_a_site_with_no_module_is_a_place_outside_modules() -> None:
    key = _key("m")
    outcomes = [_outcome(None, 4, "no_module"), _outcome(key, 6, "dead"), _outcome(key, 7, "judged")]

    assert places_outside_modules(outcomes) == {("f.sv", 4)}


def test_two_sites_on_one_line_outside_modules_make_one_place() -> None:
    outcomes = [_outcome(None, 4, "no_module"), _outcome(None, 4, "no_module"), _outcome(None, 9, "no_module")]

    assert places_outside_modules(outcomes) == {("f.sv", 4), ("f.sv", 9)}


def test_the_places_outside_modules_are_spelled_with_the_users_file_and_sorted() -> None:
    assert spelled_outside_places({("g.sv", 1), ("f.sv", 9), ("f.sv", 3)}, lambda path: "dir/" + path) == (
        ("dir/f.sv", 3),
        ("dir/f.sv", 9),
        ("dir/g.sv", 1),
    )


LITERAL_INDEX = """module lit (input logic [7:0] m_i [4], output logic [7:0] y_o);
  assign y_o = m_i[2];
endmodule
"""

LITERAL_INDEX_IN_BRANCH = """module lit #(parameter bit EN = 1'b0) (input logic [7:0] m_i [4], output logic [7:0] y_o);
  if (EN) begin : g_on
    assign y_o = m_i[2];
  end else begin : g_off
    assign y_o = 8'd0;
  end
endmodule
"""


def test_a_literal_index_in_a_plain_module_is_not_a_place_no_instance_holds(tmp_path: Path) -> None:
    result = analyze([_write(tmp_path, LITERAL_INDEX)], jobs=1, use_cache=False)

    assert result.limits.skipped_places == ()


def test_a_literal_index_in_a_branch_the_parameters_switch_off_is_still_a_skipped_place(tmp_path: Path) -> None:
    result = analyze([_write(tmp_path, LITERAL_INDEX_IN_BRANCH)], jobs=1, use_cache=False)

    assert [(module, line) for module, _, line in result.limits.skipped_places] == [("lit", 3)]


def test_a_shift_of_two_literals_in_a_plain_module_is_not_a_skipped_place(tmp_path: Path) -> None:
    text = """module sh (output logic [31:0] y_o);
  assign y_o = 1 << 31;
endmodule
"""

    result = analyze([_write(tmp_path, text)], jobs=1, use_cache=False)

    assert result.limits.skipped_places == ()


def test_a_site_in_a_module_that_was_never_built_is_not_a_skipped_place() -> None:
    key = _key("m")
    record = SimpleNamespace(modules={key: SimpleNamespace(limited=False, never_built=True)})

    assert skipped_places([_outcome(key, 3)], record) == frozenset()
