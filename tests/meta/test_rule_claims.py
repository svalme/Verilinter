import json
from pathlib import Path

import pytest

from src.pkg.rules.register_rules import module_rule_runner, rule_runner, symbol_rule_runner
from src.pkg.vocabulary.findings.claim import Claim

pytestmark = pytest.mark.meta

MECHANISMS = {"omission"}
UNCLAIMED_FILE = Path(__file__).parent / "unclaimed_rules.txt"
SCRIPT_CLAIMS_FILE = Path(__file__).resolve().parents[3] / "Docs" / "External_RTL_Runs" / "scripts" / "rule_claims.json"


def _all_rules() -> dict[str, object]:
    return {r.code: r for runner in (rule_runner, symbol_rule_runner, module_rule_runner) for r in runner._rules}


def _unclaimed_codes() -> set[str]:
    return {line.strip() for line in UNCLAIMED_FILE.read_text(encoding="utf-8").splitlines() if line.strip()}


def test_claim_is_a_member_and_mechanism_holds_only_defined_values() -> None:
    for code, rule in _all_rules().items():
        assert rule.claim is None or isinstance(rule.claim, Claim), f"{code}: claim {rule.claim!r} is not a Claim member"
        assert rule.mechanism is None or rule.mechanism in MECHANISMS, f"{code}: mechanism {rule.mechanism!r}"


def test_a_rule_without_a_claim_is_on_the_unclaimed_list_and_the_list_only_shrinks() -> None:
    rules = _all_rules()
    unclaimed = _unclaimed_codes()
    without_claim = {code for code, rule in rules.items() if rule.claim is None}

    assert without_claim <= unclaimed, f"new rules need a claim: {sorted(without_claim - unclaimed)}"
    assert not (unclaimed - without_claim), (
        f"remove from unclaimed_rules.txt, they have a claim or no longer exist: {sorted(unclaimed - without_claim)}"
    )


def test_the_claims_table_used_by_the_run_scripts_agrees_with_the_rules() -> None:
    if not SCRIPT_CLAIMS_FILE.is_file():
        pytest.skip("the run-scripts workspace is not checked out beside the package")
    rules = _all_rules()
    table = json.loads(SCRIPT_CLAIMS_FILE.read_text(encoding="utf-8"))
    for code, claim in table.items():
        assert code in rules, f"{code} is in the claims table but is not a registered rule"
        assert rules[code].claim == claim, f"{code}: table {claim!r}, rule {rules[code].claim!r}"
    for code, rule in rules.items():
        if rule.claim is not None:
            assert table.get(code) == rule.claim, f"{code} has claim {rule.claim!r} but the claims table has none"
