"""A rule reports at the severity its claim implies: a convention is `info`, any other claim is `warning`, and an override wins."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.pkg.diagnostics import default_severity_of, metadata_by_code
from src.pkg.rules.register_rules import module_rule_runner, rule_runner, symbol_rule_runner
from src.pkg.vocabulary.findings.claim import Claim
from src.pkg.vocabulary.findings.severity import Severity
from src.run_lint import main

CONVENTION_RULE = "SYSTEM_TASK_NAME_COLLISION"  # a signal named like a system task is a naming convention
RISK_RULE = "NO_SELF_ASSIGNMENT"
DEFECT_RULE = "REDECLARED_VARIABLE"

CONVENTION_SOURCE = "module top; logic write; endmodule\n"
RISK_SOURCE = "module top(input logic clk); logic a; always_ff @(posedge clk) a <= a; endmodule\n"
DEFECT_SOURCE = "module top; logic a; logic a; endmodule\n"


def _severities(tmp_path: Path, capsys: pytest.CaptureFixture[str], source: str, rule: str, *extra: str) -> list[str]:
    path = tmp_path / "a.sv"
    path.write_text(source, encoding="utf-8")
    main(["--format", "json", "--rule", rule, *extra, str(path)])
    findings = json.loads(capsys.readouterr().out)
    return [finding["severity"] for finding in findings if finding["code"] == rule]


def test_the_claims_of_the_three_probe_rules_are_the_ones_the_tests_rely_on() -> None:
    claims = {rule.code: rule.claim for runner in (rule_runner, symbol_rule_runner, module_rule_runner) for rule in runner._rules}

    assert (claims[CONVENTION_RULE], claims[RISK_RULE], claims[DEFECT_RULE]) == (Claim.CONVENTION, Claim.RISK, Claim.DEFECT)


def test_every_registered_rule_without_its_own_severity_follows_its_claim() -> None:
    for runner in (rule_runner, symbol_rule_runner, module_rule_runner):
        for rule in runner._rules:
            expected = Severity.INFO if rule.claim is Claim.CONVENTION else Severity.WARNING
            if getattr(rule, "severity", None) is None:
                assert metadata_by_code()[rule.code].default_severity is expected, rule.code
                assert default_severity_of(rule) is expected, rule.code
    assert metadata_by_code()["PARSER_ERROR"].default_severity is Severity.ERROR


def test_a_convention_finding_is_reported_as_info(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _severities(tmp_path, capsys, CONVENTION_SOURCE, CONVENTION_RULE) == ["info"]


@pytest.mark.parametrize("fmt", ["text", "json", "sarif"])
def test_each_output_format_shows_the_convention_info_severity(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    fmt: str,
) -> None:
    path = tmp_path / "a.sv"
    path.write_text(CONVENTION_SOURCE, encoding="utf-8")

    assert main(["--format", fmt, "--rule", CONVENTION_RULE, str(path)]) == 0
    output = capsys.readouterr().out

    if fmt == "text":
        assert f"[{CONVENTION_RULE}] [INFO]" in output
    elif fmt == "json":
        [finding] = json.loads(output)
        assert finding["severity"] == "info"
    else:
        payload = json.loads(output)
        run = payload["runs"][0]
        rule = next(rule for rule in run["tool"]["driver"]["rules"] if rule["id"] == CONVENTION_RULE)
        [finding] = [item for item in run["results"] if item["ruleId"] == CONVENTION_RULE]
        assert rule["properties"]["defaultSeverity"] == "info"
        assert finding["level"] == "note"


def test_a_risk_finding_and_a_defect_finding_are_reported_as_warning(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _severities(tmp_path, capsys, RISK_SOURCE, RISK_RULE) == ["warning"]
    assert _severities(tmp_path, capsys, DEFECT_SOURCE, DEFECT_RULE) == ["warning"]


def test_an_override_replaces_the_default_in_both_directions(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _severities(tmp_path, capsys, CONVENTION_SOURCE, CONVENTION_RULE, "--severity", f"{CONVENTION_RULE}=error") == ["error"]
    assert _severities(tmp_path, capsys, RISK_SOURCE, RISK_RULE, "--severity", f"{RISK_RULE}=info") == ["info"]


def test_fail_on_warning_ignores_a_convention_finding_until_it_is_raised_to_warning(tmp_path: Path) -> None:
    path = tmp_path / "a.sv"
    path.write_text(CONVENTION_SOURCE, encoding="utf-8")

    assert main(["--fail-on-warning", "--rule", CONVENTION_RULE, str(path)]) == 0
    assert main(["--fail-on-warning", "--rule", CONVENTION_RULE, "--severity", f"{CONVENTION_RULE}=warning", str(path)]) == 1
