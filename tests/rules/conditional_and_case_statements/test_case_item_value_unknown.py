"""CASE_ITEM_VALUE_UNKNOWN says where a case item names a constant the compiler could not reduce to an integer.

The rule makes an analysis-limit claim: the label is legal, and the finding says that the duplicate, overlap and coverage
judgments did not compare it. A label that reads a runtime signal is a condition and is not reported.
"""
from __future__ import annotations

from src.pkg.analysis.assignments.width_judgment import LeafFact
from src.pkg.analysis.case_coverage.case_items import CaseItemsSite, PatternItem, ValueItem
from src.pkg.analysis.case_coverage.case_items_judgment import judge_case_items
from src.pkg.analysis.expressions.width_shapes import Leaf
from src.pkg.source_keys.keys import SourcePosition
from src.pkg.vocabulary.expressions.case_style import CaseStyle
from src.pkg.vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason
from tests.support.assignment_width_helpers import _diagnostics

CODE = "CASE_ITEM_VALUE_UNKNOWN"
UNKNOWN_VALUE = "NO_DUPLICATE_CASE_ITEM"


def _case(label_items: str, header: str = "", style: str = "casez", body: str = "") -> str:
    return (
        f"module m {header}(input logic [3:0] s, input logic ready, output logic y);\n  localparam logic [3:0] WILD = 4'b1?0?;\n"
        f"  localparam logic [3:0] PLAIN = 4'b1101;\n{body}  always_comb {style} (s)\n{label_items}\n    default: y = 1'b0;\n  endcase\nendmodule\n"
    )


def test_a_label_naming_a_wildcard_parameter_is_reported() -> None:
    found = _diagnostics(_case("    WILD: y = 1'b1;\n    4'b0000: y = 1'b0;"), CODE)

    assert len(found) == 1
    assert found[0]["instances"] == [{"parameters": {}, "instances": ["m"]}]


def test_a_label_naming_a_parameter_with_plain_digits_is_not_reported() -> None:
    assert _diagnostics(_case("    PLAIN: y = 1'b1;\n    4'b0000: y = 1'b0;"), CODE) == []


def test_a_label_written_as_a_wildcard_literal_is_not_reported() -> None:
    assert _diagnostics(_case("    4'b1?0?: y = 1'b1;\n    4'b0000: y = 1'b0;"), CODE) == []


def test_several_unknown_labels_of_one_case_are_one_finding() -> None:
    found = _diagnostics(_case("    WILD: y = 1'b1;\n    WILD: y = 1'b0;\n    4'b0000: y = 1'b0;"), CODE)

    assert len(found) == 1


def test_each_case_statement_with_an_unknown_label_has_its_own_finding() -> None:
    text = _case("    WILD: y = 1'b1;\n    4'b0000: y = 1'b0;", body="  logic z;\n  always_comb casez (s)\n    WILD: z = 1'b1;\n    4'b0001: z = 1'b0;\n    default: z = 1'b0;\n  endcase\n")

    assert len(_diagnostics(text, CODE)) == 2


def test_a_label_that_reads_a_runtime_signal_is_not_reported() -> None:
    text = (
        "module m (input logic [3:0] s, input logic ready, output logic y);\n  always_comb case (1'b1)\n"
        "    ready: y = 1'b1;\n    s[0]: y = 1'b0;\n    default: y = 1'b0;\n  endcase\nendmodule\n"
    )

    assert _diagnostics(text, CODE) == []


def test_a_case_with_one_label_has_nothing_to_compare_it_with() -> None:
    assert _diagnostics(_case("    WILD: y = 1'b1;"), CODE) == []


def test_a_wildcard_label_does_not_stop_the_other_labels_being_compared() -> None:
    items = "    WILD: y = 1'b1;\n    4'd3: y = 1'b0;\n    4'd3: y = 1'b1;"
    text = _case(items)

    assert len(_diagnostics(text, CODE)) == 1
    assert len(_diagnostics(text, UNKNOWN_VALUE)) == 1


def test_an_instance_that_overrides_the_parameter_with_a_wildcard_is_named() -> None:
    leaf = (
        "module leaf #(parameter logic [3:0] P = 4'd1)(input logic [3:0] s, output logic y);\n"
        "  always_comb casez (s)\n    P: y = 1'b1;\n    4'd0: y = 1'b0;\n    default: y = 1'b0;\n  endcase\nendmodule\n"
        "module top(input logic [3:0] s, output logic y, output logic z);\n"
        "  leaf #(.P(4'b1?0?)) wild (.s(s), .y(y));\n  leaf #(.P(4'd3)) plain (.s(s), .y(z));\nendmodule\n"
    )

    found = _diagnostics(leaf, CODE)

    assert len(found) == 1
    assert [entry["instances"] for entry in found[0]["instances"]] == [["top.wild"]]


def test_a_label_in_a_branch_no_instance_elaborates_is_not_reported() -> None:
    text = (
        "module m #(parameter bit EN = 1'b0)(input logic [3:0] s, output logic y);\n  localparam logic [3:0] WILD = 4'b1?0?;\n"
        "  if (EN) begin : g\n    always_comb casez (s)\n      WILD: y = 1'b1;\n      4'b0000: y = 1'b0;\n      default: y = 1'b0;\n    endcase\n"
        "  end else begin : h\n    assign y = 1'b0;\n  end\nendmodule\n"
    )

    assert _diagnostics(text, CODE) == []


def _leaf(name: str) -> Leaf:
    return Leaf(name, (0, 1), True, None)


def _site(*items: ValueItem | PatternItem) -> CaseItemsSite:
    return CaseItemsSite(SourcePosition("f.sv", 1, 1, 0), None, CaseStyle.CASEZ, tuple(items))


def _value(name: str) -> ValueItem:
    leaf = _leaf(name)
    return ValueItem(leaf, leaf, (leaf,))


def test_the_judgment_counts_only_the_names_the_compiler_could_not_reduce() -> None:
    facts = {
        "wild": LeafFact(4, False, None, False, ConstantUnknownReason.UNFOLDABLE),
        "ready": LeafFact(1, False, None, False, ConstantUnknownReason.NOT_CONSTANT),
        "plain": LeafFact(4, False, 5),
    }
    site = _site(_value("wild"), _value("ready"), _value("plain"), PatternItem(_leaf("lit"), 4, "0000"))

    judgment = judge_case_items(site, lambda leaf: facts.get(leaf.path))

    assert judgment is not None and judgment.unknown_items == 1


def test_a_name_with_no_entry_in_the_instance_is_not_counted() -> None:
    site = _site(_value("absent"), PatternItem(_leaf("lit"), 4, "0000"), PatternItem(_leaf("lit2"), 4, "0001"))

    judgment = judge_case_items(site, lambda leaf: None)

    assert judgment is not None and judgment.unknown_items == 0
