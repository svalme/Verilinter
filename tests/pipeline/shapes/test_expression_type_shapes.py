"""How expression type resolution grows with the number of width/comparison rules enabled and with elaborated widths.

Several walk rules inspect the same assignment right-hand side, left-hand side or comparison operands:
- `ASSIGNMENT_WIDTH_MISMATCH`, `ASSIGNMENT_SIGNEDNESS_MISMATCH` and `ARITHMETIC_RESULT_TRUNCATION` on assignments;
- `COMPARISON_WIDTH_MISMATCH`, `COMPARISON_SIGNEDNESS_MISMATCH` and `COMPARISON_ALWAYS_CONSTANT` on comparisons.

Memoizing `ExpressionTypeResolver.type_of` (and `classify_operand`) in the module cache ensures that enabling additional
sibling rules on the same node does not recompute the expression's type, and checking slang's elaborated width record
before invoking the estimator ensures self-determined elaborated expressions do not pay estimator work that is discarded.
"""
from __future__ import annotations

from pathlib import Path

from src.pkg.engine import analyze
from src.pkg.vocabulary.findings.rule_selection import RuleSelection
from tests.support.pass_counting import count_calls

ASSIGNMENT_DESIGN = """
module top(
  input logic [7:0] a,
  input logic [7:0] b,
  output logic [7:0] y0,
  output logic [7:0] y1,
  output logic [7:0] y2,
  output logic [7:0] y3
);
  assign y0 = a;
  assign y1 = b;
  assign y2 = {a[3:0], b[3:0]};
  assign y3 = a[7:0];
endmodule
"""

COMPARISON_DESIGN = """
module top(
  input logic [7:0] a,
  input logic [7:0] b,
  output logic eq0,
  output logic lt0,
  output logic gt0
);
  assign eq0 = (a == b);
  assign lt0 = (a < b);
  assign gt0 = (a > 8'd10);
endmodule
"""


def _counts(root: Path, source: str, codes: frozenset[str], names: list[str]) -> dict[str, int]:
    root.mkdir(parents=True, exist_ok=True)
    path = root / "design.sv"
    path.write_bytes(source.encode("utf-8"))
    selection = RuleSelection(enabled_codes=codes)
    return count_calls(lambda: analyze([path], rule_selection=selection, jobs=1, use_cache=False), names)


def test_enabling_sibling_assignment_rules_does_not_recompute_rhs_or_lhs_types(tmp_path: Path) -> None:
    names = ["width_source_resolver.py:resolve"]
    one_rule = _counts(
        tmp_path / "one",
        ASSIGNMENT_DESIGN,
        frozenset({"ASSIGNMENT_WIDTH_MISMATCH"}),
        names,
    )
    two_rules = _counts(
        tmp_path / "two",
        ASSIGNMENT_DESIGN,
        frozenset({"ASSIGNMENT_WIDTH_MISMATCH", "ASSIGNMENT_SIGNEDNESS_MISMATCH"}),
        names,
    )

    assert two_rules[names[0]] == one_rule[names[0]], (one_rule, two_rules)


def test_enabling_sibling_comparison_rules_does_not_recompute_operand_types(tmp_path: Path) -> None:
    names = ["width_source_resolver.py:resolve"]
    one_rule = _counts(
        tmp_path / "one",
        COMPARISON_DESIGN,
        frozenset({"COMPARISON_WIDTH_MISMATCH"}),
        names,
    )
    three_rules = _counts(
        tmp_path / "three",
        COMPARISON_DESIGN,
        frozenset({"COMPARISON_WIDTH_MISMATCH", "COMPARISON_SIGNEDNESS_MISMATCH", "COMPARISON_ALWAYS_CONSTANT"}),
        names,
    )

    assert three_rules[names[0]] == one_rule[names[0]], (one_rule, three_rules)


def test_self_determined_elaborated_expressions_do_not_call_estimator(tmp_path: Path) -> None:
    names = ["width_estimators.py:simple_expression_width_and_signed"]
    counts = _counts(
        tmp_path / "elab",
        ASSIGNMENT_DESIGN,
        frozenset({"ASSIGNMENT_WIDTH_MISMATCH", "ASSIGNMENT_SIGNEDNESS_MISMATCH"}),
        names,
    )

    assert counts[names[0]] == 0, counts
