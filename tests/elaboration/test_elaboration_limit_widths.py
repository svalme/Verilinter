"""A width the walk could not establish because of the body cap is never replaced by an estimate that a rule trusts.

Past the cap the record holds the widths of the bodies walked and says nothing of the others. A width rule must not make a
definite comparison on a width that depends on the unwalked bodies, and must keep every finding that does not: a width
that cannot depend on a parameter, a sign, and a connection that a walked body recorded. The cap is lowered for the tests.
"""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from src.pkg.elaboration import width_walker
from src.pkg.elaboration.elaborated_widths import ElaboratedWidths
from src.pkg.elaboration.limit_effects import LimitEffects
from src.pkg.elaboration.width_payload import from_payload, to_payload
from src.pkg.engine import analyze
from src.pkg.vocabulary.findings.rule_selection import RuleSelection

CAP = 20

DECLARATIONS = """  logic [N-1:0] wide, wide2;
  logic [M-1:0] big, big2;
  logic signed [N-1:0] swide;
  logic [3:0] four, narrow, a4, b4, sum4, u4;
  logic signed [3:0] s4;
  logic [7:0] eight, sink;
  logic cmp;
"""

# The parameter M is 8 in every body the capped tree walks, and 4 in the bodies deeper than the cap reaches, so the walk
# alone gives every M-sized name one width that the skipped bodies do not share.
# rule -> (a body whose finding depends on the width of a parameter-sized name, a body that cannot depend on a parameter,
#          what the dependent body gives when the width is elaborated at N = 8)
CASES = {
    "ASSIGNMENT_WIDTH_MISMATCH": ("assign narrow = wide;", "assign four = eight;", 1),
    "COMPARISON_WIDTH_MISMATCH": ("assign cmp = (wide == 4'd3);", "assign cmp = (four == eight);", 1),
    "ARITHMETIC_RESULT_TRUNCATION": ("assign sink = big * big2;", "assign sum4 = a4 * b4;", 1),
    "COMPARISON_ALWAYS_CONSTANT": ("assign cmp = (big > 255);", "assign cmp = (four > 15);", 1),
    "SHIFT_AMOUNT_OUT_OF_RANGE": ("assign wide2 = wide << 5;", "assign sum4 = four << 5;", 0),
    "FULL_PARALLEL_CASE_NOT_HELD": (
        "// synopsys full_case\n  always_comb case (wide) 1'b0: sink = 8'd1; endcase",
        "// synopsys full_case\n  always_comb case (u4) 4'd0: sink = 8'd1; endcase",
        1,
    ),
}
# the sign of a width the walk did not establish is still the language's, so this finding stays whatever the cap
SIGN_CASE = ("COMPARISON_SIGNEDNESS_MISMATCH", "assign cmp = (swide < wide);", "assign cmp = (s4 < u4);")

ALL_CODES = frozenset([*CASES, SIGN_CASE[0]])


def _tree(bodies: list[str]) -> str:
    """A module that instantiates itself twice with other parameter values: more distinct bodies than the cap."""
    body = "\n".join(f"  {text}" for text in bodies)
    return (
        "module t #(parameter int unsigned N = 1, parameter int unsigned M = 8) (output logic y);\n"
        f"{DECLARATIONS}{body}\n"
        "  if (N != 0) begin : g\n"
        "    t #(.N(N * 2), .M(N > 2000000 ? 4 : 8)) l (.y(y));\n"
        "    t #(.N(N * 2 + 1), .M(N > 2000000 ? 4 : 8)) r (.y(y));\n"
        "  end\n"
        "endmodule\n"
        "module top (output logic y);\n"
        "  t #(.N(1), .M(8)) u (.y(y));\n"
        "endmodule\n"
    )


def _plain(bodies: list[str]) -> str:
    """The same module, instantiated once with N = 8: every width is established by the walk."""
    body = "\n".join(f"  {text}" for text in bodies)
    return (
        "module t #(parameter int unsigned N = 1, parameter int unsigned M = 8) (output logic y);\n"
        f"{DECLARATIONS}{body}\n"
        "endmodule\n"
        "module top (output logic y);\n"
        "  t #(.N(8), .M(8)) u (.y(y));\n"
        "endmodule\n"
    )


def _counts(path: Path, text: str, codes: frozenset[str]) -> dict[str, int]:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    result = analyze([path], jobs=1, use_cache=False, rule_selection=RuleSelection(enabled_codes=codes))
    counts = dict.fromkeys(codes, 0)
    for diagnostic in result.diagnostics:
        if diagnostic["code"] in counts:
            counts[diagnostic["code"]] += 1
    return counts


@pytest.fixture(scope="module")
def capped() -> Iterator[None]:
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(width_walker, "_MAX_BODIES_PER_MODULE", CAP)
        yield


@pytest.fixture(scope="module")
def dependent_in_capped(capped: None, tmp_path_factory: pytest.TempPathFactory) -> dict[str, int]:
    bodies = [case[0] for case in CASES.values()] + [SIGN_CASE[1]]
    return _counts(tmp_path_factory.mktemp("dep") / "t.sv", _tree(bodies), ALL_CODES | {"ELABORATION_LIMIT"})


@pytest.fixture(scope="module")
def free_in_capped(capped: None, tmp_path_factory: pytest.TempPathFactory) -> dict[str, int]:
    bodies = [case[1] for case in CASES.values()] + [SIGN_CASE[2]]
    return _counts(tmp_path_factory.mktemp("free") / "t.sv", _tree(bodies), ALL_CODES | {"ELABORATION_LIMIT"})


@pytest.fixture(scope="module")
def dependent_elaborated(tmp_path_factory: pytest.TempPathFactory) -> dict[str, int]:
    bodies = [case[0] for case in CASES.values()] + [SIGN_CASE[1]]
    return _counts(tmp_path_factory.mktemp("plain") / "t.sv", _plain(bodies), ALL_CODES)


@pytest.fixture(scope="module")
def free_elaborated(tmp_path_factory: pytest.TempPathFactory) -> dict[str, int]:
    bodies = [case[1] for case in CASES.values()] + [SIGN_CASE[2]]
    return _counts(tmp_path_factory.mktemp("plainfree") / "t.sv", _plain(bodies), ALL_CODES)


@pytest.mark.parametrize("code", sorted(CASES))
def test_a_width_that_depends_on_the_unwalked_bodies_makes_no_finding(code: str, dependent_in_capped: dict[str, int]) -> None:
    assert dependent_in_capped[code] == 0


@pytest.mark.parametrize("code", sorted(CASES))
def test_a_width_that_cannot_depend_on_a_parameter_keeps_its_finding_in_the_same_module(code: str, free_in_capped: dict[str, int]) -> None:
    assert free_in_capped[code] == 1


def test_the_sign_of_a_width_the_walk_did_not_establish_keeps_its_finding(
    dependent_in_capped: dict[str, int], free_in_capped: dict[str, int]
) -> None:
    assert dependent_in_capped[SIGN_CASE[0]] == 1
    assert free_in_capped[SIGN_CASE[0]] == 1


@pytest.mark.parametrize("code", sorted(CASES))
def test_the_same_bodies_with_every_width_established_follow_the_elaborated_widths(
    code: str, dependent_elaborated: dict[str, int]
) -> None:
    assert dependent_elaborated[code] == CASES[code][2]


@pytest.mark.parametrize("code", sorted(CASES))
def test_the_parameter_free_bodies_report_when_every_width_is_established(code: str, free_elaborated: dict[str, int]) -> None:
    assert free_elaborated[code] == 1


def test_the_warning_stays_visible_whatever_the_rules_do(dependent_in_capped: dict[str, int], free_in_capped: dict[str, int]) -> None:
    assert dependent_in_capped["ELABORATION_LIMIT"] == 1
    assert free_in_capped["ELABORATION_LIMIT"] == 1


# a module that takes its parameter value from the capped module, and one that takes nothing from it
BELOW = """module leaf #(parameter int unsigned V = 1) (input logic a);
  logic [V-1:0] x;
  logic [3:0] n;
  assign n = x;
endmodule
module steady (input logic a);
  logic [3:0] four;
  logic [7:0] eight;
  assign four = eight;
endmodule
module t #(parameter int unsigned N = 1) (output logic y);
  leaf #(.V(N)) lf (.a(y));
  steady st (.a(y));
  if (N != 0) begin : g
    t #(.N(N * 2)) l (.y(y));
    t #(.N(N * 2 + 1)) r (.y(y));
  end
endmodule
module top (output logic y);
  t #(.N(1)) u (.y(y));
endmodule
"""


def test_a_module_below_the_capped_one_is_affected_only_when_it_takes_a_parameter_value_from_it(
    capped: None, tmp_path: Path
) -> None:
    path = tmp_path / "below.sv"
    path.write_bytes(BELOW.encode("utf-8"))
    result = analyze([path], jobs=1, use_cache=False, rule_selection=RuleSelection(enabled_codes=frozenset({"ASSIGNMENT_WIDTH_MISMATCH"})))
    lines = [d["line"] for d in result.diagnostics if d["code"] == "ASSIGNMENT_WIDTH_MISMATCH"]

    assert lines == [BELOW.splitlines().index("  assign four = eight;") + 1]  # `steady` reports; `leaf` gets its value from `t`


def test_the_widths_the_walk_established_stay_in_the_record_and_are_marked(capped: None, tmp_path: Path) -> None:
    from src.pkg.elaboration.width_walker import build_elaborated_widths

    path = tmp_path / "t.sv"
    text = _tree(["assign narrow = wide;", "assign four = eight;"])
    path.write_bytes(text.encode("utf-8"))
    record = build_elaborated_widths([path])
    wide = text.index("= wide;") + 2
    eight = text.index("= eight;") + 2

    assert len(record.widths_at(path, wide, wide + 4).widths) > 1  # the widths of the bodies walked are kept
    assert record.widths_at(path, eight, eight + 5).widths == {8}
    assert record.limit_effects.affects_expression(((str(path), wide, wide + 4), True), (str(path), wide, wide + 4)) is not None


# a connection that only a skipped body holds, and one that every body holds
CROSS_TOP = """module top (output logic y);
  for (genvar i = 0; i < 21; i++) begin : g
    p #(.W(i + 1)) u (.y(y));
  end
endmodule
"""
CROSS_CHILD = """module c (input logic [7:0] a, input logic [3:0] b, output logic y);
  assign y = a[0] & b[0];
endmodule
module p #(parameter int W = 1) (output logic y);
  logic [3:0] four;
  logic [W-1:0] wsig;
  c uc_always (.a(four), .b(four), .y());
  if (W == 1) begin : only_first
    c uc_skipped (.a(four), .b(four), .y());
  end
endmodule
"""


def _connection_lines(root: Path) -> list[int]:
    root.mkdir(parents=True, exist_ok=True)
    (root / "a_top.sv").write_bytes(CROSS_TOP.encode("utf-8"))
    (root / "b_child.sv").write_bytes(CROSS_CHILD.encode("utf-8"))
    selection = RuleSelection(enabled_codes=frozenset({"PORT_CONNECTION_WIDTH_MISMATCH"}))
    result = analyze([root / "a_top.sv", root / "b_child.sv"], jobs=1, use_cache=False, rule_selection=selection)
    return sorted({d["line"] for d in result.diagnostics if d["code"] == "PORT_CONNECTION_WIDTH_MISMATCH"})


def test_a_connection_no_walked_body_recorded_is_not_judged_on_an_estimate_but_a_recorded_one_is(
    capped: None, tmp_path: Path
) -> None:
    lines = CROSS_CHILD.splitlines()
    always = lines.index("  c uc_always (.a(four), .b(four), .y());") + 1

    assert _connection_lines(tmp_path) == [always]


def test_with_every_body_walked_the_same_connection_is_judged_on_its_elaborated_widths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(width_walker, "_MAX_BODIES_PER_MODULE", 10_000)  # the module-wide cap fixture may still be active
    lines = CROSS_CHILD.splitlines()
    always = lines.index("  c uc_always (.a(four), .b(four), .y());") + 1
    skipped = lines.index("    c uc_skipped (.a(four), .b(four), .y());") + 1

    assert _connection_lines(tmp_path) == [always, skipped]


def test_the_marks_of_the_cap_survive_the_store() -> None:
    record = ElaboratedWidths()
    record.limit_effects.add_affected("t", "b_child.sv", 0, 300)
    record.limit_effects.add_parameter_free((("b_child.sv", 10, 14), False))

    restored = from_payload(to_payload(record)).limit_effects

    assert restored.affects_module("t") and not restored.affects_module("u")
    assert restored.affects_expression((("b_child.sv", 40, 44), True), ("b_child.sv", 40, 44))
    assert not restored.affects_expression((("b_child.sv", 10, 14), False), ("b_child.sv", 10, 14))
    assert not restored.affects_expression((("other.sv", 40, 44), True), ("other.sv", 40, 44))
    assert isinstance(restored, LimitEffects)


# The index width is compared with the size of the array, which a parameter can set. That comparison runs only once the
# assignment's two sides have known and equal widths, and an expression that holds a select into such an array is itself
# unresolved where the walk stopped, so the assignment is never reached: the sized array is skipped without a guard of its
# own (the mutation of removing the width mark makes the first test below fail).
INDEX_TREE = """module t #(parameter int unsigned N = 16) (output logic y);
  logic [3:0] sized_by_n [0:N-1];
  logic [3:0] fixed_size [0:15];
  logic [1:0] idx;
  logic [3:0] d;
  assign d = sized_by_n[idx];
  assign d = fixed_size[idx];
  if (N != 0) begin : g
    t #(.N(N * 2)) l (.y(y));
    t #(.N(N * 2 + 1)) r (.y(y));
  end
endmodule
module top (output logic y);
  t #(.N(16)) u (.y(y));
endmodule
"""


def _index_lines(path: Path, text: str = INDEX_TREE) -> list[int]:
    path.write_bytes(text.encode("utf-8"))
    selection = RuleSelection(enabled_codes=frozenset({"ARRAY_INDEX_WIDTH_TOO_NARROW"}))
    result = analyze([path], jobs=1, use_cache=False, rule_selection=selection)
    return sorted(d["line"] for d in result.diagnostics if d["code"] == "ARRAY_INDEX_WIDTH_TOO_NARROW")


def test_an_index_into_an_array_sized_by_a_parameter_is_not_judged_where_the_walk_stopped_but_a_fixed_array_is(
    capped: None, tmp_path: Path
) -> None:
    fixed = INDEX_TREE.splitlines().index("  assign d = fixed_size[idx];") + 1

    assert _index_lines(tmp_path / "t.sv") == [fixed]


def test_the_same_indexes_are_both_judged_when_the_walk_covers_every_body(tmp_path: Path) -> None:
    plain = INDEX_TREE.replace("    t #(.N(N * 2)) l (.y(y));\n    t #(.N(N * 2 + 1)) r (.y(y));\n", "")
    lines = plain.splitlines()
    sized = lines.index("  assign d = sized_by_n[idx];") + 1
    fixed = lines.index("  assign d = fixed_size[idx];") + 1

    assert _index_lines(tmp_path / "t.sv", plain) == [sized, fixed]


# a concatenated target has the sum of its parts' widths: unresolved when one part is sized by a parameter
CONCAT_DEPENDENT = "assign {wide, four} = 13'd0;"
CONCAT_FREE = "assign {four, a4} = 9'd0;"


def test_a_concatenated_target_with_a_part_sized_by_an_unwalked_parameter_is_not_judged_but_a_fixed_one_is(
    capped: None, tmp_path: Path
) -> None:
    counts = _counts(tmp_path / "t.sv", _tree([CONCAT_DEPENDENT, CONCAT_FREE]), frozenset({"ASSIGNMENT_WIDTH_MISMATCH"}))

    assert counts["ASSIGNMENT_WIDTH_MISMATCH"] == 1


def test_the_same_concatenated_targets_are_both_judged_when_every_width_is_established(tmp_path: Path) -> None:
    counts = _counts(tmp_path / "t.sv", _plain([CONCAT_DEPENDENT, CONCAT_FREE]), frozenset({"ASSIGNMENT_WIDTH_MISMATCH"}))

    assert counts["ASSIGNMENT_WIDTH_MISMATCH"] == 2


def _lines_of(path: Path, text: str, code: str) -> list[int]:
    path.write_bytes(text.encode("utf-8"))
    result = analyze([path], jobs=1, use_cache=False, rule_selection=RuleSelection(enabled_codes=frozenset({code, "ELABORATION_LIMIT"})))
    return sorted(d["line"] for d in result.diagnostics if d["code"] == code)


def test_limited_and_independent_findings_sit_side_by_side_in_one_capped_module(capped: None, tmp_path: Path) -> None:
    """One module, both kinds of body: the report follows the width each statement depends on, not the module."""
    bodies = [
        "assign narrow = wide;",  # depends on N: skipped
        "assign four = eight;",  # fixed widths: reported
        "assign cmp = (wide == 4'd3);",  # depends on N: skipped
        "assign cmp = (four == eight);",  # fixed widths: reported
    ]
    text = _tree(bodies)
    lines = text.splitlines()
    fixed = [lines.index("  assign four = eight;") + 1]
    fixed_comparison = [lines.index("  assign cmp = (four == eight);") + 1]

    assert _lines_of(tmp_path / "t.sv", text, "ASSIGNMENT_WIDTH_MISMATCH") == fixed
    assert _lines_of(tmp_path / "t.sv", text, "COMPARISON_WIDTH_MISMATCH") == fixed_comparison


def test_a_parameter_no_body_changes_is_still_treated_as_limited(capped: None, tmp_path: Path) -> None:
    """The boundary of the over-approximation. `M` is passed unchanged through every instantiation, so no skipped body can
    give it another value, but the analysis does not follow a value through a recursive instantiation: a name sized by a
    parameter of a capped module is limited, and no finding is made on it. The rule is conservative, never wrong in the
    other direction."""
    text = (
        "module t #(parameter int unsigned N = 1, parameter int unsigned M = 8) (output logic y);\n"
        "  logic [M-1:0] big;\n"
        "  logic [3:0] narrow;\n"
        "  assign narrow = big;\n"
        "  if (N != 0) begin : g\n"
        "    t #(.N(N * 2), .M(M)) l (.y(y));\n"
        "    t #(.N(N * 2 + 1), .M(M)) r (.y(y));\n"
        "  end\n"
        "endmodule\n"
        "module top (output logic y);\n"
        "  t #(.N(1), .M(8)) u (.y(y));\n"
        "endmodule\n"
    )

    assert _lines_of(tmp_path / "t.sv", text, "ASSIGNMENT_WIDTH_MISMATCH") == []
