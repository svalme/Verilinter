"""A rule category is an enum that reads and writes as the text findings, configuration and the store have held."""
from __future__ import annotations

import pytest

from src.pkg.config import config_from_cli, load_config
from src.pkg.diagnostics import enrich_diagnostics, metadata_by_code
from src.pkg.vocabulary.findings.category import RuleCategory

CLI_DEFAULTS = dict(profile=None, rules=None, defines=None, fmt=None, jobs=None, severity=None, baseline=None, store=None, no_cache=False)


def test_every_rule_and_every_builtin_finding_has_a_category_member() -> None:
    assert all(type(item.category) is RuleCategory for item in metadata_by_code().values())


def test_a_finding_that_arrives_as_text_holds_a_member_after_enrichment() -> None:
    finding = {"code": "NOT_A_RULE", "line": 1, "col": 1, "message": "m", "category": "rtl_style"}

    assert enrich_diagnostics([finding])[0]["category"] is RuleCategory.RTL_STYLE


def test_a_finding_with_an_unknown_category_is_rejected() -> None:
    with pytest.raises(ValueError):
        enrich_diagnostics([{"code": "NOT_A_RULE", "line": 1, "col": 1, "message": "m", "category": "rtl_stile"}])


def test_a_finding_of_an_unregistered_code_is_uncategorized() -> None:
    finding = {"code": "NOT_A_RULE", "line": 1, "col": 1, "message": "m"}

    assert enrich_diagnostics([finding])[0]["category"] is RuleCategory.UNCATEGORIZED


def test_the_command_line_parses_category_names_into_members() -> None:
    config = config_from_cli(categories=["rtl_correctness"], **CLI_DEFAULTS)

    assert config.categories == (RuleCategory.RTL_CORRECTNESS,)
    assert config.to_rule_selection().enabled_categories == frozenset({RuleCategory.RTL_CORRECTNESS})


def test_an_unknown_category_on_the_command_line_is_an_error_that_lists_the_valid_ones() -> None:
    with pytest.raises(ValueError, match=r"unknown rule category 'rtl_stile' in --category; available categories: .*rtl_style"):
        config_from_cli(categories=["rtl_stile"], **CLI_DEFAULTS)


def test_an_unknown_category_in_the_configuration_file_is_an_error(tmp_path) -> None:
    path = tmp_path / "verilinter.toml"
    path.write_text('categories = ["nope"]\n', encoding="utf-8")

    with pytest.raises(ValueError, match="unknown rule category 'nope' in config field 'categories'"):
        load_config(path)


def test_a_known_category_in_the_configuration_file_is_a_member(tmp_path) -> None:
    path = tmp_path / "verilinter.toml"
    path.write_text('categories = ["module_style"]\n', encoding="utf-8")

    assert load_config(path).categories == (RuleCategory.MODULE_STYLE,)
