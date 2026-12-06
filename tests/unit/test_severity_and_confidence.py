"""Severity and confidence are enums that read and write as the text findings, configuration and the store have held."""
from __future__ import annotations

import json

import pytest

from src.pkg.config import load_config
from src.pkg.diagnostics import enrich_diagnostics, metadata_by_code
from src.pkg.vocabulary.findings.confidence import Confidence
from src.pkg.vocabulary.findings.severity import Severity


def test_the_members_are_the_stored_text() -> None:
    assert [str(s) for s in Severity] == ["error", "warning", "info"]
    assert [str(c) for c in Confidence] == ["definite", "heuristic", "analysis_limit", "unreviewed"]
    assert json.dumps({"severity": Severity.ERROR, "confidence": Confidence.HEURISTIC}) == '{"severity": "error", "confidence": "heuristic"}'


def test_an_enriched_finding_holds_members_even_when_it_arrives_as_text() -> None:
    [finding] = enrich_diagnostics([{"code": "PARSER_ERROR", "severity": "error", "confidence": "definite"}])

    assert finding["severity"] is Severity.ERROR and finding["confidence"] is Confidence.DEFINITE


def test_a_finding_with_an_unknown_severity_is_rejected() -> None:
    with pytest.raises(ValueError):
        enrich_diagnostics([{"code": "PARSER_ERROR", "severity": "fatal"}])


def test_every_rule_has_a_confidence_member_and_a_severity_member() -> None:
    for code, metadata in metadata_by_code().items():
        assert isinstance(metadata.confidence, Confidence), code
        assert isinstance(metadata.default_severity, Severity), code


def test_a_severity_override_is_read_in_any_case(tmp_path) -> None:
    path = tmp_path / "verilinter.toml"
    path.write_text('[severity]\nSELF_COMPARISON = "ERROR"\nNO_UNUSED_PARAMETER = "info"\n', encoding="utf-8")

    config = load_config(path)

    assert config.severity_overrides == {"SELF_COMPARISON": Severity.ERROR, "NO_UNUSED_PARAMETER": Severity.INFO}
    assert all(isinstance(level, Severity) for level in config.severity_overrides.values())


def test_an_unknown_severity_override_is_rejected_and_the_message_lists_the_valid_ones(tmp_path) -> None:
    path = tmp_path / "verilinter.toml"
    path.write_text('[severity]\nSELF_COMPARISON = "loud"\n', encoding="utf-8")

    with pytest.raises(ValueError, match="expected one of: error, info, warning"):
        load_config(path)
