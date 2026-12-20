"""A rule marked `opt_in` runs only when a selection names its code."""
from __future__ import annotations

import tempfile
from pathlib import Path

from src.pkg.diagnostics import opt_in_codes
from src.pkg.pipeline.engine import analyze
from src.pkg.rules.base_diagnostic import BaseDiagnostic
from src.pkg.rules.rule_selection import allows_rule
from src.pkg.vocabulary.findings.category import RuleCategory
from src.pkg.vocabulary.findings.profile import RuleProfile
from src.pkg.vocabulary.findings.rule_selection import RuleSelection
from tests.support.assignment_width_helpers import _diagnostics as _named

COUNTER = """
module top(input wire clk, output reg [3:0] c);
  always @(posedge clk) c <= c + 1;
endmodule
"""


class _Rule(BaseDiagnostic):
    code = "SOME_RULE"
    category = RuleCategory.RTL_CORRECTNESS
    default_profiles = (RuleProfile.RTL_STRICT,)


class _OptIn(_Rule):
    code = "SOME_OPT_IN_RULE"
    opt_in = True


def test_the_two_wrap_rules_are_opt_in_and_no_other_rule_is() -> None:
    assert opt_in_codes() == {"ARITHMETIC_OVERFLOW_CARRY", "ARITHMETIC_UNDERFLOW_BORROW"}


def test_no_selection_enables_a_rule_that_is_not_opt_in_and_no_opt_in_rule() -> None:
    assert allows_rule(None, _Rule()) is True
    assert allows_rule(None, _OptIn()) is False


def test_only_a_selection_that_names_the_code_enables_an_opt_in_rule() -> None:
    rule = _OptIn()
    assert allows_rule(RuleSelection(enabled_codes=frozenset({rule.code})), rule) is True
    assert allows_rule(RuleSelection(enabled_codes=frozenset({"OTHER"})), rule) is False
    assert allows_rule(RuleSelection(enabled_profiles=frozenset({RuleProfile.RTL_STRICT})), rule) is False
    assert allows_rule(RuleSelection(enabled_categories=frozenset({RuleCategory.RTL_CORRECTNESS})), rule) is False


def test_naming_a_rule_that_is_not_opt_in_still_works() -> None:
    rule = _Rule()
    assert allows_rule(RuleSelection(enabled_codes=frozenset({rule.code})), rule) is True
    assert allows_rule(RuleSelection(enabled_codes=frozenset({"OTHER"})), rule) is False


def test_a_default_run_does_not_report_the_counter_and_a_named_run_does() -> None:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "case.sv"
        path.write_bytes(COUNTER.encode("utf-8"))
        default = analyze([path], jobs=1, use_cache=False)
        profile = analyze([path], jobs=1, use_cache=False, rule_profile="rtl_strict")
    assert not [d for d in default.diagnostics + profile.diagnostics if d["code"].startswith("ARITHMETIC_OVERFLOW")]
    assert len(_named(COUNTER, "ARITHMETIC_OVERFLOW_CARRY")) == 1
