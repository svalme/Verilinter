import re
from pathlib import Path

import pytest

from src.pkg.rules.register_rules import module_rule_runner, rule_runner, symbol_rule_runner

pytestmark = pytest.mark.meta

RULES_DOC = Path(__file__).resolve().parents[2] / "docs" / "RULES.md"
ROW = re.compile(r"^\| [^|]+ \| ((?:`[A-Z0-9_]+`(?: / )?)+) \| ([^|]+) \|")


def _claims_by_code() -> dict[str, str | None]:
    return {r.code: r.claim for runner in (rule_runner, symbol_rule_runner, module_rule_runner) for r in runner._rules}


def _documented_claims() -> dict[str, list[str]]:
    documented: dict[str, list[str]] = {}
    in_rule_table = False
    for line in RULES_DOC.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            in_rule_table = False
        elif line.startswith("| Rule | Code | Claim |"):
            in_rule_table = True
        elif in_rule_table and (match := ROW.match(line)):
            for code in re.findall(r"`([A-Z0-9_]+)`", match.group(1)):
                documented.setdefault(code, []).append(match.group(2).strip())
    return documented


def test_every_rule_row_in_the_catalog_shows_the_claim_the_rule_declares() -> None:
    claims = _claims_by_code()
    for code, cells in _documented_claims().items():
        if code == "RULE_CODE":
            continue
        assert code in claims, f"{code} is in RULES.md but is not a registered rule"
        expected = "none yet" if claims[code] is None else f"`{claims[code]}`"
        assert cells == [expected], f"{code}: RULES.md shows {cells}, the rule declares {expected}"


def test_every_registered_rule_has_a_row_in_the_catalog() -> None:
    missing = sorted(set(_claims_by_code()) - set(_documented_claims()))
    assert not missing, f"rules without a RULES.md row: {missing}"


def test_every_table_separator_row_has_as_many_cells_as_its_header() -> None:
    lines = RULES_DOC.read_text(encoding="utf-8").splitlines()
    for number, line in enumerate(lines[1:], start=2):
        if line.startswith("|---"):
            assert line.count("|") == lines[number - 2].count("|"), f"RULES.md line {number}: separator and header differ"
