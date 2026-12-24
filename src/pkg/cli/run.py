"""The command line, as steps: read the arguments, run the analysis, write the output and notes, answer with an exit code.

`main` takes the `analyze` function as an argument: the entry module hands in its own, so a caller that replaces it there (a test)
changes what the command runs.
"""
from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from ..config import LintConfig, OutputFormat
from ..diagnostics import write_baseline
from ..pipeline.engine import AnalysisResult, collect_paths
from ..output import format_summary, render_diagnostics
from ..version import tool_version
from ..vocabulary.findings.parser_error import PARSER_ERROR_CODE
from ..vocabulary.findings.severity import Severity
from .config_args import resolve_config
from .notes import Notes, truncation_notes
from .arguments import build_lint_parser, build_store_parser
from .reports import Report, build_reports, report_named
from .store_commands import run_legacy_store_maintenance, run_store_subcommand

Analyze = Callable[..., AnalysisResult]


def main(argv: Sequence[str] | None, analyze: Analyze) -> int:
    raw_args = list(sys.argv[1:] if argv is None else argv)

    if raw_args and raw_args[0] == "store":
        return run_store_subcommand(build_store_parser().parse_args(raw_args[1:]))
    if raw_args and raw_args[0] == "lint":
        raw_args = raw_args[1:]

    reports = build_reports()
    args = build_lint_parser(reports).parse_args(raw_args)
    if args.prune_cache_days is not None or args.prune_runs_keep is not None or args.vacuum_store:
        return run_legacy_store_maintenance(args)

    try:
        config = resolve_config(args)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    paths = collect_paths(args.paths, exclude=args.exclude)
    if not paths:
        print("Error: no .v or .sv files found", file=sys.stderr)
        return 1

    report = report_named(reports, args.report)
    try:
        analysis = analyze(paths, **_analysis_options(args, config, report))
    except (ValueError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    notes = Notes(always=truncation_notes(analysis, config.verbose))
    notes.write_always(sys.stderr)

    has_parser_errors = any(d.get("code") == PARSER_ERROR_CODE for d in analysis.diagnostics)
    if args.write_baseline:
        if has_parser_errors:
            print("Error: cannot write baseline when files have parse errors", file=sys.stderr)
            return 1
        write_baseline(Path(args.write_baseline).resolve(), analysis.diagnostics)
        return 0

    _write_output(_render(analysis, config, report), config)
    if report is None:
        notes.normal_run.extend(_normal_run_notes(analysis, config, reports, len(paths)))
        notes.write_normal_run(sys.stderr)
    return _exit_code(analysis, config, has_parser_errors)


def _analysis_options(args: Any, config: LintConfig, report: Report | None) -> dict[str, Any]:
    """The keyword arguments of the analysis: what the configuration sets, and what the report needs."""
    options: dict[str, Any] = {"jobs": config.jobs, "fmt": config.fmt, "report_kind": args.report}
    if config.to_rule_selection() is not None:
        options["rule_selection"] = config.to_rule_selection()
    if config.severity_overrides:
        options["severity_overrides"] = config.severity_overrides
    if config.baseline_path is not None:
        options["baseline_path"] = config.baseline_path
    if config.store_path is not None:
        options["store_path"] = config.store_path
        options["use_cache"] = config.use_cache
    if args.include_dir:
        options["include_dirs"] = args.include_dir
    if config.defines:
        options["defines"] = config.defines
    if report is not None and report.needs:
        options["needs"] = report.needs
    return options


def _render(analysis: AnalysisResult, config: LintConfig, report: Report | None) -> str:
    return render_diagnostics(analysis.diagnostics, config.fmt) if report is None else report.render(analysis)


def _write_output(rendered: str, config: LintConfig) -> None:
    if config.output_path:
        config.output_path.parent.mkdir(parents=True, exist_ok=True)
        config.output_path.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)


def _normal_run_notes(analysis: AnalysisResult, config: LintConfig, reports: Sequence[Report], file_count: int) -> list[str]:
    """The run summary (text output only), then the note of each report that has something to show."""
    lines = []
    if config.fmt is OutputFormat.TEXT:
        lines.append(
            format_summary(analysis.diagnostics, file_count, tool_version(), suppressed=getattr(analysis, "suppressed_by_baseline", 0))
        )
    lines.extend(report.note(analysis) for report in reports if report.note is not None)
    return lines


def _exit_code(analysis: AnalysisResult, config: LintConfig, has_parser_errors: bool) -> int:
    if config.exit_zero:
        return 0
    has_errors = has_parser_errors or any(d.get("severity") == Severity.ERROR for d in analysis.diagnostics)
    has_warnings = has_errors or any(d.get("severity") == Severity.WARNING for d in analysis.diagnostics)
    if config.fail_on_warning and has_warnings:
        return 1
    if config.fail_on_error and has_errors:
        return 1
    return 1 if has_parser_errors else 0
