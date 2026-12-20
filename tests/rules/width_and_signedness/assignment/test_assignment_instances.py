"""One finding for an assignment site that fails in some instances, with the instances named in a separate field."""
from __future__ import annotations

from pathlib import Path

from src.pkg.pipeline.engine import analyze
from src.pkg.output import format_text
from src.pkg.vocabulary.findings.rule_selection import RuleSelection

TWO_INSTANCES = """module child #(parameter int W = 8)(input logic [7:0] a, output logic [W-1:0] o);
  assign o = a;
endmodule
module top(input logic [7:0] a, output logic [7:0] x, output logic [3:0] y, output logic [3:0] z);
  child #(.W(8)) fits (.a(a), .o(x));
  child #(.W(4)) narrow (.a(a), .o(y));
  child #(.W(4)) narrow2 (.a(a), .o(z));
endmodule
"""
CODE = "ASSIGNMENT_TRUNCATION"


def _run(path: Path, **options):
    return analyze([path], jobs=1, rule_selection=RuleSelection(enabled_codes=frozenset({CODE})), **options)


def test_a_site_that_fails_in_some_instances_is_one_finding_that_names_them(tmp_path: Path) -> None:
    path = tmp_path / "design.sv"
    path.write_text(TWO_INSTANCES, encoding="utf-8")
    findings = [d for d in _run(path, use_cache=False).diagnostics if d["code"] == CODE]

    assert len(findings) == 1
    assert findings[0]["message"] == "Assignment right-hand side is wider than its target, causing implicit truncation"
    assert findings[0]["instances"] == [{"parameters": {"W": "4"}, "instances": ["top.narrow", "top.narrow2"]}]


def test_the_text_output_names_the_instances_and_leaves_the_message_alone(tmp_path: Path) -> None:
    path = tmp_path / "design.sv"
    path.write_text(TWO_INSTANCES, encoding="utf-8")
    text = format_text([d for d in _run(path, use_cache=False).diagnostics if d["code"] == CODE])

    assert "implicit truncation (W=4 in top.narrow, top.narrow2)" in text


def test_a_site_that_fails_in_no_instance_has_no_finding(tmp_path: Path) -> None:
    path = tmp_path / "design.sv"
    path.write_text(TWO_INSTANCES.replace(".W(4)", ".W(8)"), encoding="utf-8")

    assert [d for d in _run(path, use_cache=False).diagnostics if d["code"] == CODE] == []


def test_a_stored_run_without_a_width_rule_is_not_reused_by_a_run_that_enables_one(tmp_path: Path) -> None:
    path = tmp_path / "design.sv"
    path.write_text(TWO_INSTANCES, encoding="utf-8")
    store = tmp_path / "store.sqlite"
    analyze([path], jobs=1, rule_selection=RuleSelection(enabled_codes=frozenset({"CLOCK_SIGNAL_NAMING"})), store_path=store)

    findings = [d for d in _run(path, store_path=store).diagnostics if d["code"] == CODE]

    assert len(findings) == 1


def test_the_findings_of_a_stored_run_equal_those_of_the_first(tmp_path: Path) -> None:
    path = tmp_path / "design.sv"
    path.write_text(TWO_INSTANCES, encoding="utf-8")
    store = tmp_path / "store.sqlite"

    first = [d for d in _run(path, store_path=store).diagnostics if d["code"] == CODE]
    second = [d for d in _run(path, store_path=store).diagnostics if d["code"] == CODE]

    assert first == second and len(first) == 1


MACRO_DESIGN = """`define COPY(dst, src) assign dst = src;
module top(input logic [7:0] a, output logic [3:0] y);
  `COPY(y, a)
endmodule
"""


def test_a_finding_in_a_macro_body_sits_at_the_use_and_names_the_macro_body(tmp_path: Path) -> None:
    path = tmp_path / "design.sv"
    path.write_text(MACRO_DESIGN, encoding="utf-8")
    findings = [d for d in _run(path, use_cache=False).diagnostics if d["code"] == CODE]

    assert len(findings) == 1
    assert findings[0]["line"] == 3
    expansion = findings[0]["expansion"]
    assert expansion["macro"] == "COPY"
    assert expansion["line"] == 1


def test_a_stored_finding_in_a_macro_body_keeps_its_expansion(tmp_path: Path) -> None:
    path = tmp_path / "design.sv"
    path.write_text(MACRO_DESIGN, encoding="utf-8")
    store = tmp_path / "store.sqlite"
    first = [d for d in _run(path, store_path=store).diagnostics if d["code"] == CODE]
    again = [d for d in _run(path, store_path=store).diagnostics if d["code"] == CODE]

    assert again == first
    assert "expansion" in again[0]
