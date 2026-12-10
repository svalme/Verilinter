from __future__ import annotations

import json
from typing import Any

from .config import OutputFormat
from .diagnostics import Diagnostic, metadata_by_code
from .rules.connection_analysis import (
    duplicate_named_port_names,
    has_ordered_parameter_overrides,
    has_ordered_port_connections,
    has_wildcard_port_connections,
    unknown_named_port_names,
    unread_instance_output_details,
    unconnected_port_names,
    width_mismatch_details,
    width_unknown_details,
)
from .resolvers.module_resolver import ModuleResolver
from .vocabulary.symbols.binding_style import POSITIONAL_STYLES, BindingStyle, InstanceConnectionStyle
from .semantic.symbol_table import SymbolTable
from .vocabulary.findings.severity import Severity


_INLINE_COMBINATIONS = 3  # the combinations of parameter values a finding names before it says how many more
_INLINE_INSTANCES = 3  # the instance paths named for one combination


def _instances_text(instances: list[dict[str, Any]]) -> str:
    """The instances a finding applies to, as `N=8 in top.u1, top.u2; N=4 in top.u3; and 2 more`. An empty
    parameter set is written as the instances alone."""
    parts: list[str] = []
    for entry in instances[:_INLINE_COMBINATIONS]:
        parameters = ", ".join(f"{name}={value}" for name, value in entry["parameters"].items())
        paths = entry["instances"]
        shown = ", ".join(paths[:_INLINE_INSTANCES])
        if len(paths) > _INLINE_INSTANCES:
            shown += f" and {len(paths) - _INLINE_INSTANCES} more"
        parts.append(f"{parameters} in {shown}" if parameters else f"in {shown}")
    if len(instances) > _INLINE_COMBINATIONS:
        parts.append(f"and {len(instances) - _INLINE_COMBINATIONS} more")
    return "; ".join(parts)


def format_text(diagnostics: list[Diagnostic]) -> str:
    if not diagnostics:
        return "No issues found.\n"

    lines: list[str] = []
    for diagnostic in diagnostics:
        file_prefix = f"{diagnostic['file']}:" if diagnostic.get("file") else ""
        severity = diagnostic.get("severity", "warning").upper()
        text = (
            f"{file_prefix}{diagnostic['line']}:{diagnostic['col']} - "
            f"[{diagnostic['code']}] [{severity}] {diagnostic['message']}"
        )
        if diagnostic.get("instances"):
            text += f" ({_instances_text(diagnostic['instances'])})"
        expansion = diagnostic.get("expansion")
        if expansion:
            text += (
                f" (in the expansion of macro `{expansion['macro']}`, "
                f"body at {expansion['file']}:{expansion['line']}:{expansion['col']})"
            )
        lines.append(text)
    return "\n".join(lines) + "\n"


def format_summary(
    diagnostics: list[Diagnostic],
    file_count: int,
    version: str,
    suppressed: int = 0,
) -> str:
    """One-line run summary: tool version, finding counts by severity, files, suppressed, parse failures."""
    parse_failures = len({d.get("file") for d in diagnostics if d.get("code") == "PARSER_ERROR"})
    files_noun = "file" if file_count == 1 else "files"
    parts = [f"Verilinter {version}:"]
    if diagnostics:
        counts = {level: sum(1 for d in diagnostics if d.get("severity") == level) for level in Severity}
        files_with_findings = len({d.get("file") for d in diagnostics if d.get("file")})
        noun = "finding" if len(diagnostics) == 1 else "findings"
        by_severity = ", ".join(f"{counts[level]} {level}" for level in Severity)
        parts.append(f"{len(diagnostics)} {noun} in {files_with_findings} of {file_count} {files_noun} ({by_severity})")
    else:
        parts.append(f"no findings in {file_count} {files_noun}")
    summary = " ".join(parts)
    if suppressed:
        summary += f"; {suppressed} suppressed by baseline"
    if parse_failures:
        summary += f"; {parse_failures} {'file' if parse_failures == 1 else 'files'} failed to parse"
    return summary + ".\n"


def format_json(diagnostics: list[Diagnostic]) -> str:
    return json.dumps(diagnostics, indent=2) + "\n"


def _sarif_level(severity: str) -> str:
    return {
        Severity.ERROR: "error",
        Severity.WARNING: "warning",
        Severity.INFO: "note",
    }.get(severity, "warning")


def format_sarif(diagnostics: list[Diagnostic]) -> str:
    metadata = metadata_by_code()
    rules = [
        {
            "id": code,
            "name": code,
            "shortDescription": {"text": item.message},
            "properties": {
                "category": item.category,
                "defaultSeverity": item.default_severity,
                "confidence": item.confidence,
            },
        }
        for code, item in sorted(metadata.items())
    ]

    results: list[dict[str, Any]] = []
    for diagnostic in diagnostics:
        result = {
            "ruleId": diagnostic["code"],
            "level": _sarif_level(str(diagnostic.get("severity", "warning"))),
            "message": {"text": diagnostic["message"]},
            "properties": {
                "category": diagnostic.get("category"),
                "severity": diagnostic.get("severity"),
                "confidence": diagnostic.get("confidence"),
                **({"instances": diagnostic["instances"]} if diagnostic.get("instances") else {}),
            },
        }
        if diagnostic.get("file"):
            result["locations"] = [
                {
                    "physicalLocation": {
                        "artifactLocation": {"uri": str(diagnostic["file"])},
                        "region": {
                            "startLine": int(diagnostic.get("line", 0)),
                            "startColumn": int(diagnostic.get("col", 0)),
                        },
                    }
                }
            ]
        expansion = diagnostic.get("expansion")
        if expansion:
            result["relatedLocations"] = [
                {
                    "id": 1,
                    "message": {"text": f"body of macro `{expansion['macro']}`"},
                    "physicalLocation": {
                        "artifactLocation": {"uri": str(expansion["file"])},
                        "region": {"startLine": int(expansion["line"]), "startColumn": int(expansion["col"])},
                    },
                }
            ]
        results.append(result)

    payload = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "Verilinter",
                        "informationUri": "https://github.com/",
                        "rules": rules,
                    }
                },
                "results": results,
            }
        ],
    }
    return json.dumps(payload, indent=2) + "\n"


def render_diagnostics(diagnostics: list[Diagnostic], fmt: OutputFormat | str) -> str:
    try:
        output_format = OutputFormat(fmt)
    except ValueError:
        raise ValueError(f"unknown output format '{fmt}'") from None
    if output_format is OutputFormat.TEXT:
        return format_text(diagnostics)
    if output_format is OutputFormat.JSON:
        return format_json(diagnostics)
    return format_sarif(diagnostics)


def render_connection_report(symbol_table: SymbolTable) -> str:
    lines: list[str] = []
    lines.append("Module Connection Summary")

    modules = ModuleResolver(symbol_table)

    if not symbol_table.instantiations:
        lines.append("No instantiations found.")
        return "\n".join(lines) + "\n"

    for inst in sorted(
        symbol_table.instantiations,
        key=lambda item: (
            str(item.get("parent_module") or ""),
            str(item.get("child_module") or ""),
            str(item.get("instance_name") or ""),
        ),
    ):
        parent = str(inst.get("parent_module") or "<unknown>")
        child = str(inst.get("child_module") or "<unknown>")
        instance_name = str(inst.get("instance_name") or "<unnamed>")
        style = InstanceConnectionStyle(inst.get("connection_style") or InstanceConnectionStyle.EMPTY)
        lines.append(f"{parent} -> {child} ({instance_name}) [{style}]")

        child_port_list = modules.port_symbols(child) or []
        named_ports = {conn.get("port_name"): conn for conn in inst.get("connections", []) if conn.get("kind") == BindingStyle.NAMED}
        ordered_connections = [conn for conn in inst.get("connections", []) if conn.get("kind") in POSITIONAL_STYLES]
        wildcard_present = has_wildcard_port_connections(inst)

        if wildcard_present:
            lines.append("  <wildcard port binding: explicit per-port mapping not expanded>")
        elif style is InstanceConnectionStyle.NAMED:
            for port in child_port_list:
                conn = named_ports.get(port.name)
                if conn is None:
                    lines.append(f"  {port.name}: <unconnected>")
                    continue
                lines.append(f"  {port.name}: {conn.get('expr_text') or '<open>'}")
        elif style in {InstanceConnectionStyle.ORDERED, InstanceConnectionStyle.MIXED}:
            for index, port in enumerate(child_port_list):
                conn = ordered_connections[index] if index < len(ordered_connections) else None
                if conn is None or conn.get("kind") == BindingStyle.EMPTY:
                    lines.append(f"  {port.name}: <unconnected>")
                    continue
                lines.append(f"  {port.name}: {conn.get('expr_text') or '<open>'}")

        issues: list[str] = []
        if wildcard_present:
            issues.append("uses wildcard port connections")
        if style is InstanceConnectionStyle.MIXED:
            issues.append("mixes named and ordered connections")
        if has_ordered_port_connections(inst):
            issues.append("uses ordered port connections")
        if has_ordered_parameter_overrides(inst):
            issues.append("uses ordered parameter overrides")
        for name in duplicate_named_port_names(inst):
            issues.append(f"duplicate named port {name}")
        for name in unknown_named_port_names(symbol_table, inst):
            issues.append(f"unknown child port {name}")
        for name in unconnected_port_names(symbol_table, inst):
            issues.append(f"unconnected port {name}")
        for port_name, port_width, expr_text, expr_width in width_mismatch_details(symbol_table, inst):
            issues.append(f"width mismatch on {port_name}: port {port_width}, expr {expr_width} ({expr_text})")
        for port_name, port_width, expr_text, expr_width in width_unknown_details(symbol_table, inst):
            issues.append(
                f"cannot infer width on {port_name}: "
                f"port {port_width if port_width is not None else 'unknown'}, "
                f"expr {expr_width if expr_width is not None else 'unknown'} ({expr_text})"
            )
        for port_name, signal_name in unread_instance_output_details(symbol_table, inst):
            issues.append(f"output {port_name} appears unread via {signal_name}")

        if issues:
            lines.append(f"  issues: {', '.join(issues)}")

    return "\n".join(lines) + "\n"
