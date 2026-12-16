from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .elaboration.limit_diagnostics import ELABORATION_LIMIT_CODE
from .elaboration.not_elaborated_diagnostics import MODULE_NOT_ELABORATED_CODE
from .rules.register_rules import module_rule_runner, rule_runner, symbol_rule_runner
from .vocabulary.findings.category import RuleCategory
from .vocabulary.findings.confidence import Confidence
from .vocabulary.findings.severity import Severity

Diagnostic = dict[str, Any]


@dataclass(frozen=True)
class RuleMetadata:
    code: str
    category: RuleCategory
    default_severity: Severity
    message: str
    confidence: Confidence = Confidence.UNREVIEWED


def metadata_by_code() -> dict[str, RuleMetadata]:
    metadata: dict[str, RuleMetadata] = {
        "PARSER_ERROR": RuleMetadata(
            code="PARSER_ERROR",
            category=RuleCategory.SYNTAX_AND_STRUCTURE,
            default_severity=Severity.ERROR,
            message="Syntax error or parser failure reported by the parser.",
            confidence=Confidence.DEFINITE,
        ),
        ELABORATION_LIMIT_CODE: RuleMetadata(
            code=ELABORATION_LIMIT_CODE,
            category=RuleCategory.SYNTAX_AND_STRUCTURE,
            default_severity=Severity.WARNING,
            message="A module has more distinct parameter assignments than the width walk covers.",
            confidence=Confidence.DEFINITE,
        ),
        MODULE_NOT_ELABORATED_CODE: RuleMetadata(
            code=MODULE_NOT_ELABORATED_CODE,
            category=RuleCategory.ANALYSIS_LIMITS,
            default_severity=Severity.WARNING,
            message="A module has no elaborated instance, so the rules that judge each instance did not check it.",
            confidence=Confidence.ANALYSIS_LIMIT,
        ),
    }

    for runner in (rule_runner, symbol_rule_runner, module_rule_runner):
        for rule in runner._rules:
            metadata[rule.code] = RuleMetadata(
                code=rule.code,
                category=rule.category,
                default_severity=getattr(rule, "severity", Severity.WARNING),
                message=rule.message,
                confidence=getattr(rule, "confidence", Confidence.UNREVIEWED),
            )

    return metadata


def enrich_diagnostics(
    diagnostics: list[Diagnostic],
    severity_overrides: dict[str, Severity] | None = None,
) -> list[Diagnostic]:
    severity_overrides = severity_overrides or {}
    metadata = metadata_by_code()
    enriched: list[Diagnostic] = []

    for diagnostic in diagnostics:
        copy = dict(diagnostic)
        rule_metadata = metadata.get(copy["code"])
        if rule_metadata is not None:
            copy.setdefault("category", rule_metadata.category)
            copy.setdefault("confidence", rule_metadata.confidence)
            copy.setdefault(
                "severity",
                severity_overrides.get(rule_metadata.code, rule_metadata.default_severity),
            )
        else:
            copy.setdefault("category", RuleCategory.UNCATEGORIZED)
            copy.setdefault("confidence", Confidence.UNREVIEWED)
            copy.setdefault("severity", severity_overrides.get(copy["code"], Severity.WARNING))
        copy["severity"] = Severity(copy["severity"])  # a finding read back from the cache holds the text
        copy["confidence"] = Confidence(copy["confidence"])
        copy["category"] = RuleCategory(copy["category"])
        enriched.append(copy)

    return enriched


def sort_diagnostics(diagnostics: list[Diagnostic]) -> list[Diagnostic]:
    return sorted(
        diagnostics,
        key=lambda diagnostic: (
            str(diagnostic.get("file", "")),
            int(diagnostic.get("line", 0)),
            int(diagnostic.get("col", 0)),
            str(diagnostic.get("code", "")),
            str(diagnostic.get("message", "")),
        ),
    )


def diagnostic_signature(diagnostic: Diagnostic) -> dict[str, Any]:
    return {
        "code": diagnostic.get("code"),
        "file": diagnostic.get("file"),
        "line": diagnostic.get("line"),
        "col": diagnostic.get("col"),
        "message": diagnostic.get("message"),
    }


def write_baseline(path: Path, diagnostics: list[Diagnostic]) -> None:
    payload = {
        "version": 1,
        "diagnostics": [diagnostic_signature(diagnostic) for diagnostic in sort_diagnostics(diagnostics)],
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def load_baseline(path: Path) -> set[tuple[Any, ...]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    items = raw.get("diagnostics", [])
    return {
        (
            item.get("code"),
            item.get("file"),
            item.get("line"),
            item.get("col"),
            item.get("message"),
        )
        for item in items
    }


def filter_by_baseline(diagnostics: list[Diagnostic], baseline_path: Path | None) -> list[Diagnostic]:
    if baseline_path is None or not baseline_path.exists():
        return diagnostics

    baseline = load_baseline(baseline_path)
    return [
        diagnostic
        for diagnostic in diagnostics
        if (
            diagnostic.get("code"),
            diagnostic.get("file"),
            diagnostic.get("line"),
            diagnostic.get("col"),
            diagnostic.get("message"),
        )
        not in baseline
    ]
