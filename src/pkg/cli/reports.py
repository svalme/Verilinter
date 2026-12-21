"""The reports a run can print instead of its diagnostics.

A report is one value that describes itself: its name and help text (the parser reads them), how it renders an analysis, what
the analysis must record for it, and the line a normal run writes when the report has something to show. Adding a report is one
`Report` in `build_reports` and a section of `docs/CLI.md`; nothing else in the command line names it.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from ..elaboration.limits.analysis_limits import AnalysisLimits
from .limits_text import limits_note, render_limits_report
from ..pipeline.engine import AnalysisResult
from ..output import render_connection_report
from ..vocabulary.runs.analysis_need import AnalysisNeed


@dataclass(frozen=True)
class Report:
    """One report. `render` writes it from an analysis. `needs` are the records the analysis builds for it that no enabled rule
    asks for. `note` is the line a normal run writes (after its summary) when the report has something to show, or None."""

    name: str
    help: str
    render: Callable[[AnalysisResult], str]
    needs: frozenset[AnalysisNeed] = frozenset()
    note: Callable[[AnalysisResult], str] | None = None


def _limits_of(analysis: AnalysisResult) -> AnalysisLimits:
    return getattr(analysis, "limits", None) or AnalysisLimits()


def build_reports() -> tuple[Report, ...]:
    """Every report the command line offers, in the order its help lists them."""
    return (
        Report(
            name="connections",
            help="the module connections: instances, port wiring and unconnected ports",
            render=lambda analysis: render_connection_report(analysis.symbol_table),
        ),
        Report(
            name="limits",
            help="what the analysis did not check: modules with no elaborated instance, modules at a parameter or generate-loop limit, places no instance holds",
            render=lambda analysis: render_limits_report(_limits_of(analysis)),
            needs=frozenset({AnalysisNeed.ANALYSIS_LIMITS}),
            note=lambda analysis: limits_note(_limits_of(analysis)),
        ),
    )


def report_named(reports: Sequence[Report], name: str | None) -> Report | None:
    """The report called `name`, or None when no report was asked for."""
    return next((report for report in reports if report.name == name), None)
