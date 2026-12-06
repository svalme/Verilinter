"""A rule profile is an enum that reads and writes as the names `--profile` and the configuration have always accepted."""
from __future__ import annotations

import pytest

from src.pkg.config import config_from_cli, load_config
from src.pkg.diagnostics import metadata_by_code
from src.pkg.pipeline_plan import build_rule_selection
from src.pkg.rules.profiles import available_rule_profiles, parse_rule_profile, rule_selection_for_profile
from src.pkg.rules.register_rules import module_rule_runner, rule_runner, symbol_rule_runner
from src.pkg.rules.rule_selection import allows_rule
from src.pkg.vocabulary.findings.profile import RuleProfile
from src.pkg.vocabulary.findings.rule_selection import RuleSelection

CLI_DEFAULTS = dict(rules=None, categories=None, defines=None, fmt=None, jobs=None, severity=None, baseline=None, store=None, no_cache=False)


def _all_rules():
    return [rule for runner in (rule_runner, symbol_rule_runner, module_rule_runner) for rule in runner._rules]


def test_the_members_are_the_names_the_command_line_accepts() -> None:
    assert [str(p) for p in available_rule_profiles()] == ["all", "rtl_strict", "sv_rtl_subset", "legacy_verilog"]


def test_every_rule_lists_profile_members_and_none_lists_all() -> None:
    for rule in _all_rules():
        assert all(type(profile) is RuleProfile for profile in rule.default_profiles), rule.code
        assert RuleProfile.ALL not in rule.default_profiles, rule.code


def test_choosing_all_keeps_every_rule_and_a_named_profile_filters() -> None:
    assert rule_selection_for_profile("all") == RuleSelection()
    selection = rule_selection_for_profile("legacy_verilog")
    kept = [rule for rule in _all_rules() if allows_rule(selection, rule)]
    assert 0 < len(kept) < len(_all_rules())
    assert all(RuleProfile.LEGACY_VERILOG in rule.default_profiles or not rule.default_profiles for rule in kept)


def test_an_unknown_profile_name_is_an_error_that_lists_the_valid_ones() -> None:
    with pytest.raises(ValueError, match=r"unknown rule profile 'rtl_stict'; available profiles: all, rtl_strict"):
        parse_rule_profile("rtl_stict")


def test_the_command_line_parses_a_profile_name_into_a_member() -> None:
    config = config_from_cli(profile="sv_rtl_subset", **CLI_DEFAULTS)

    assert config.profile is RuleProfile.SV_RTL_SUBSET
    assert config.to_rule_selection().enabled_profiles == frozenset({RuleProfile.SV_RTL_SUBSET})


def test_the_choice_all_gives_no_rule_selection() -> None:
    assert config_from_cli(profile="all", **CLI_DEFAULTS).to_rule_selection() is None


def test_the_configuration_file_parses_the_profile(tmp_path) -> None:
    path = tmp_path / "verilinter.toml"
    path.write_text('profile = "rtl_strict"\n', encoding="utf-8")

    assert load_config(path).profile is RuleProfile.RTL_STRICT


def test_the_engine_rejects_an_unknown_profile_and_treats_all_as_open() -> None:
    with pytest.raises(ValueError, match="unknown rule profile"):
        build_rule_selection(None, "nope")
    assert build_rule_selection(None, "all") is None
    assert build_rule_selection(None, RuleProfile.RTL_STRICT).enabled_profiles == frozenset({RuleProfile.RTL_STRICT})


def test_every_builtin_finding_and_rule_metadata_still_loads() -> None:
    assert metadata_by_code()
